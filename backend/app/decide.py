"""Static mode: Fable makes its own decisions as a player.

The app works out when a decision waits for Fable (`decision`). Fable then gets the
rules, board and cards (a cached prefix), the full state, the recent log, this turn's
table talk, its notes and the decision, and answers with one tool call: speech, actions
and notes. Actions are events for Fable's player and go through the same reducer and
checker as human inputs; a rejected action list gets up to two retries.
"""

import logging
from typing import Any, cast

from anthropic.types import MessageParam, ToolParam
from pydantic import ValidationError

from .config import settings
from .fable import HISTORY, Effort, _board, _cards, _log_line
from .game.checker import InvariantViolation
from .game.content import SQUARES
from .game.events import (
    EVENT_ADAPTER,
    BidPlaced,
    BuyDeclined,
    EventBase,
    FableReplied,
    GameEvent,
    HousesBuilt,
    HousesSold,
    JailCardUsed,
    JailFinePaid,
    PlayerBankrupt,
    PropertyBought,
    PropertyMortgaged,
    PropertyUnmortgaged,
    TradeAccepted,
    TradeDeclined,
    TradeProposed,
    TurnEnded,
)
from .game.reducer import IllegalEvent, apply
from .game.state import GameState, PlayerState, TradeSide
from .game_store import BanterLine, LogEntry
from .haiku import APP_FIELDS, Usage, client

logger = logging.getLogger(__name__)

TOOL = 'decide'
MAX_ROUNDS = 3  # first try plus two retries when the reducer rejects an action
TALK = 30  # banter lines from this turn and the last

ACTIONS: list[type[EventBase]] = [
    PropertyBought,
    BuyDeclined,
    BidPlaced,
    HousesBuilt,
    HousesSold,
    PropertyMortgaged,
    PropertyUnmortgaged,
    TradeProposed,
    TradeAccepted,
    TradeDeclined,
    JailFinePaid,
    JailCardUsed,
    PlayerBankrupt,
    TurnEnded,
]
SET_BY_APP = APP_FIELDS | {'player', 'price'}


def action_schema(model: type[EventBase]) -> tuple[dict[str, Any], dict[str, Any]]:
    """An action is the event without the fields the app fills in. Returns its $defs."""
    schema = model.model_json_schema()
    properties = {k: v for k, v in schema['properties'].items() if k not in SET_BY_APP}
    required = [k for k in schema.get('required', []) if k not in SET_BY_APP]
    action = {
        'type': 'object',
        'description': (model.__doc__ or '').strip(),
        'properties': {
            'type': {'const': model.model_fields['type'].default},
            **properties,
        },
        'required': ['type', *required],
    }
    return action, schema.get('$defs', {})


_schemas = [action_schema(model) for model in ACTIONS]
TOOLS: list[ToolParam] = [
    {
        'name': TOOL,
        'description': 'Say something to the table and make your moves.',
        'input_schema': {
            'type': 'object',
            'properties': {
                'speech': {
                    'type': 'string',
                    'description': 'What you say aloud: short, German, in character.',
                },
                'actions': {
                    'type': 'array',
                    'items': {'anyOf': [action for action, _ in _schemas]},
                    'description': 'Your moves, in order. Empty to pass.',
                },
                'notes': {
                    'type': ['string', 'null'],
                    'description': 'Replaces your private notes. Null keeps them.',
                },
            },
            'required': ['speech', 'actions'],
            '$defs': {k: v for _, defs in _schemas for k, v in defs.items()},
        },
    }
]

SYSTEM_PROMPT = f"""\
You are Fable, a player in a Monopoly game with friends at a physical table. You play \
to win. The app keeps the books and checks the rules; you make your own decisions and \
talk to the table. A human moves your piece and rolls your dice; you never roll.

You are called whenever a decision waits for you. Answer by calling {TOOL} once: \
`speech` is read aloud, `actions` are applied in order through the rules engine, and \
`notes` lets you keep plans between calls, since you remember nothing else. Decide \
only for yourself.

Rules (German classic edition, euro amounts; house rules are in the state):
- Landing on an unowned property: buy it at list price or decline. If auctions are on, \
a declined property is auctioned; anyone, including the decliner, may bid; the highest \
bid wins. In an auction, bid more than the current highest bid or pass.
- Rent: streets double when the owner has the whole colour group unbuilt. Mortgaged \
properties earn no rent.
- Building: only on a whole colour group with nothing in it mortgaged, evenly (no \
street more than one step ahead of the others in its group), from the bank's stock. \
The 5th step is a hotel. Buildings sell back for half the building cost.
- Mortgage: get the mortgage value; the group must have no buildings. Paying it off \
costs the value plus 10 %.
- Jail: pay the fine before rolling, use a Get Out of Jail Free card, or try to roll \
doubles. After the last failed try you pay the fine and move.
- Debt: negative cash must be raised (sell buildings, mortgage) before your turn ends; \
if you can't, declare bankruptcy to whoever you owe (creditor null for the bank).
- Trades: offer one with trade_proposed (one open offer at a time; a new one replaces \
it). Offers to you are accepted with trade_accepted or declined with trade_declined.

Board (rent lists base rent, then 1-4 houses and the hotel; stations by number owned; \
utilities as dice multipliers):
{_board()}

Cards:
{_cards()}
"""


def fable_player(state: GameState) -> PlayerState | None:
    """Fable's player, if it's still in the game."""
    return next((p for p in state.players if p.is_fable and not p.bankrupt), None)


def name(state: GameState, player_id: str | None) -> str:
    """A player's display name."""
    return next((p.name for p in state.players if p.id == player_id), str(player_id))


def describe_side(side: TradeSide) -> str:
    """'200 €, Badstraße (1), 1 jail card' or 'nothing'."""
    parts = [f'{side.cash} €'] if side.cash else []
    parts += [f'{SQUARES[i].name} ({i})' for i in side.squares]
    parts += [f'{side.jail_cards} jail card(s)'] if side.jail_cards else []
    return ', '.join(parts) or 'nothing'


def awaiting_card(player: PlayerState, entries: list[LogEntry]) -> bool:
    """On a card square, and no card drawn since the last roll."""
    if SQUARES[player.position].kind not in ('chance', 'community'):
        return False
    for entry in reversed(entries):
        if entry.event.type == 'card_drawn':
            return False
        if entry.event.type == 'dice_rolled':
            return True
    return False


def decision(state: GameState, entries: list[LogEntry]) -> str | None:
    """What Fable must decide now, or None. Fable answers each situation once."""
    fable = fable_player(state)
    if (
        fable is None
        or state.mode != 'static'
        or entries[-1].event.type == 'fable_replied'
    ):
        return None
    asks: list[str] = []
    pending, offer = state.pending, state.offer
    if fable.cash < 0:
        asks.append(
            f'You owe {-fable.cash} €: sell buildings or mortgage to raise it, or '
            'declare bankruptcy.'
        )
    if pending and pending.kind == 'buy' and pending.player == fable.id:
        square = SQUARES[pending.square]
        auction = ' and it goes to auction' if state.rules.auctions else ''
        asks.append(
            f'You landed on {square.name} ({square.index}). Buy it for '
            f'{square.price} € (property_bought) or decline (buy_declined){auction}.'
        )
    if pending and pending.kind == 'auction' and pending.bidder != fable.id:
        square = SQUARES[pending.square]
        high = (
            f'Highest bid: {pending.bid} € by {name(state, pending.bidder)}.'
            if pending.bidder
            else 'No bids yet.'
        )
        asks.append(
            f'{square.name} ({square.index}) is up for auction. {high} Bid more '
            '(bid_placed) or pass (no action).'
        )
    if offer and offer.partner == fable.id:
        asks.append(
            f'{name(state, offer.player)} offers you a trade: you get '
            f'{describe_side(offer.gives)} and give {describe_side(offer.gets)}. '
            'Accept (trade_accepted) or decline (trade_declined).'
        )
    if state.current_player == fable.id and pending is None:
        if state.phase == 'pre-roll' and fable.in_jail:
            asks.append(
                f'You are in jail, {fable.jail_turns} of {state.rules.max_jail_turns} '
                f'tries used. Pay the {state.rules.jail_fine} € fine (jail_fine_paid), '
                f'use a card (jail_card_used; you have {fable.jail_cards}) or do '
                'nothing and try for doubles.'
            )
        if state.phase == 'post-move' and not awaiting_card(fable, entries):
            asks.append(
                'Your move is done. You may build, sell, mortgage, unmortgage or offer '
                'a trade, then end your turn (turn_ended).'
            )
    return ' '.join(asks) or None


def context(
    ask: str, state: GameState, entries: list[LogEntry], banter: list[BanterLine]
) -> str:
    """The user message: state, recent log, table talk, notes and the decision."""
    fable = fable_player(state)
    assert fable is not None
    log = '\n'.join(_log_line(e) for e in entries[-HISTORY:])
    talk = [b for b in banter if b.turn >= state.turn - 1][-TALK:]
    lines = '\n'.join(f'{b.speaker}: {b.text}' for b in talk) or '(none)'
    return (
        f'Game state:\n{state.model_dump_json()}\n\n'
        f'Recent log, oldest first:\n{log}\n\n'
        f'Table talk this turn and last (speaker labels are unreliable):\n{lines}\n\n'
        f'You are player "{fable.id}". Your notes: {state.fable_notes or "(empty)"}\n\n'
        f'Decision: {ask}'
    )


def to_events(tool_input: Any, state: GameState) -> list[GameEvent]:
    """Turn Fable's reply into events and dry-run them. Raises on the first bad one."""
    fable = fable_player(state)
    assert fable is not None
    speech = str(tool_input.get('speech') or '')
    actions = tool_input.get('actions') or []
    if not isinstance(actions, list):
        raise IllegalEvent('actions must be a list')
    events: list[GameEvent] = []
    current = state
    own_turn = state.current_player == fable.id and state.phase == 'post-move'
    for number, action in enumerate(actions, start=1):
        payload = {**action, 'player': fable.id, 'source': 'fable'}
        try:
            event = EVENT_ADAPTER.validate_python(payload)
            if type(event) not in ACTIONS:
                raise IllegalEvent(f'{event.type} is not one of your actions')
            current = apply(current, event)
        except ValidationError as error:
            first = error.errors()[0]
            location = '.'.join(str(part) for part in first['loc'])
            raise IllegalEvent(
                f'Action {number}: invalid {location}: {first["msg"]}'
            ) from error
        except (IllegalEvent, InvariantViolation) as error:
            raise IllegalEvent(
                f'Action {number} ({action.get("type")}): {error}'
            ) from error
        events.append(event)
    # Own turn left open with nothing to wait for: the app ends it.
    if own_turn and current.current_player == fable.id and current.phase == 'post-move':
        end = TurnEnded(
            source='app', player=fable.id, summary=f'Zug von {fable.name} endet.'
        )
        try:
            current = apply(current, end)
            events.append(end)
        except (IllegalEvent, InvariantViolation):
            pass  # in debt or something pending: the turn stays open
    reply = FableReplied(source='fable', summary=speech, notes=tool_input.get('notes'))
    apply(current, reply)
    return [*events, reply]


async def decide(
    ask: str, state: GameState, entries: list[LogEntry], banter: list[BanterLine]
) -> tuple[list[GameEvent], Usage]:
    """Ask Fable to decide. Raises IllegalEvent; anthropic errors pass through."""
    usage = Usage()
    messages: list[MessageParam] = [
        {'role': 'user', 'content': context(ask, state, entries, banter)}
    ]
    problem = 'no answer'
    for _ in range(MAX_ROUNDS):
        response = await client().messages.create(
            model=settings.fable_model,
            max_tokens=16000,
            output_config={'effort': cast(Effort, settings.fable_effort)},
            system=[
                {
                    'type': 'text',
                    'text': SYSTEM_PROMPT,
                    'cache_control': {'type': 'ephemeral'},
                }
            ],
            tools=TOOLS,
            tool_choice={'type': 'auto', 'disable_parallel_tool_use': True},
            messages=messages,
        )
        usage.add(response)
        if response.stop_reason == 'refusal':
            raise IllegalEvent('Fable declined to decide')
        call = next((b for b in response.content if b.type == 'tool_use'), None)
        if call is None:
            # Words only: a pass, with the words as speech.
            text = ' '.join(b.text for b in response.content if b.type == 'text')
            return to_events({'speech': text.strip(), 'actions': []}, state), usage
        try:
            return to_events(call.input, state), usage
        except IllegalEvent as error:
            problem = str(error)
            logger.info('Fable decision rejected: %s', problem)
        messages += [
            {'role': 'assistant', 'content': response.content},
            {
                'role': 'user',
                'content': [
                    {
                        'type': 'tool_result',
                        'tool_use_id': call.id,
                        'content': f'Not applied: {problem} Call {TOOL} again with '
                        'your complete corrected decision.',
                        'is_error': True,
                    }
                ],
            },
        ]
    raise IllegalEvent(f'Fable could not make a valid decision: {problem}')
