"""Static mode: Haiku turns a spoken game input into proposed events, applying none.

Each event type is offered as a tool whose schema comes from the event's Pydantic model,
so the reducer and the model share one definition. The app, not Haiku, then checks the
proposal by applying it to a copy of the state, fills in a turn end a roll implies, and
gives Haiku one retry with the reasons when the reducer rejects a call.
"""

import logging
from functools import cache
from typing import Any

from anthropic import AsyncAnthropic
from anthropic.types import Message, MessageParam, ToolParam, ToolResultBlockParam
from pydantic import ValidationError

from .game.base import CamelModel
from .game.checker import InvariantViolation
from .game.content import CARD_DECK, CARDS, SQUARES
from .game.events import (
    EVENT_ADAPTER,
    BidPlaced,
    BuyDeclined,
    CardDrawn,
    DiceRolled,
    EventBase,
    GameEvent,
    HousesBuilt,
    HousesSold,
    JailCardUsed,
    JailFinePaid,
    Payment,
    PlayerBankrupt,
    PropertyBought,
    PropertyMortgaged,
    PropertyUnmortgaged,
    TradeAccepted,
    TradeCompleted,
    TradeDeclined,
    TradeProposed,
    TurnEnded,
)
from .game.reducer import IllegalEvent, apply_with_changes, next_turn
from .game.state import EventChange, GameState

logger = logging.getLogger(__name__)

MODEL = 'claude-haiku-5-5'
REJECT_TOOL = 'reject_input'
MAX_ROUNDS = 2  # first try plus one retry with the reducer's reasons
OK = 'ok'
NOT_CHECKED = 'Not checked: an earlier call failed.'

ToolCall = tuple[str, dict[str, Any]]

PROPOSABLE: list[type[EventBase]] = [
    DiceRolled,
    CardDrawn,
    PropertyBought,
    BuyDeclined,
    BidPlaced,
    HousesBuilt,
    HousesSold,
    PropertyMortgaged,
    PropertyUnmortgaged,
    TradeCompleted,
    TradeProposed,
    TradeAccepted,
    TradeDeclined,
    JailFinePaid,
    JailCardUsed,
    Payment,
    PlayerBankrupt,
    TurnEnded,
]
# Filled in by the app, never by the model.
APP_FIELDS = {'id', 'timestamp', 'source', 'summary', 'type'}

READBACK = {
    'type': 'string',
    'description': (
        'One short, natural sentence confirming what you understood, in the language '
        'of the transcript, using German square names, e.g. "Alice würfelt eine 7." '
        'No amounts the speaker did not say.'
    ),
}


class Proposal(CamelModel):
    """Haiku's reading of a phrase, checked against the state. Not applied yet."""

    events: list[GameEvent] = []
    readback: str = ''
    changes: list[EventChange] = []
    problem: str | None = None  # set when the phrase can't become valid events


class Usage(CamelModel):
    """Calls and tokens spent on one phrase, for the metrics log."""

    attempts: int = 0
    input_tokens: int = 0
    cache_read_tokens: int = 0
    output_tokens: int = 0

    def add(self, response: Message) -> None:
        """Count one API response."""
        usage = response.usage
        self.attempts += 1
        self.input_tokens += usage.input_tokens + (
            usage.cache_creation_input_tokens or 0
        )
        self.cache_read_tokens += usage.cache_read_input_tokens or 0
        self.output_tokens += usage.output_tokens
        logger.info(
            'Claude %s %s: in=%s cache_read=%s cache_write=%s out=%s',
            response.model,
            response.stop_reason,
            usage.input_tokens,
            usage.cache_read_input_tokens,
            usage.cache_creation_input_tokens,
            usage.output_tokens,
        )


def event_tool(model: type[EventBase]) -> ToolParam:
    """A tool whose input is the event's own fields plus a readback sentence."""
    schema = model.model_json_schema()
    properties = {k: v for k, v in schema['properties'].items() if k not in APP_FIELDS}
    required = [k for k in schema.get('required', []) if k not in APP_FIELDS]
    input_schema: dict[str, Any] = {
        'type': 'object',
        'properties': {**properties, 'readback': READBACK},
        'required': [*required, 'readback'],
    }
    if '$defs' in schema:
        input_schema['$defs'] = schema['$defs']
    return {
        'name': model.model_fields['type'].default,
        'description': (model.__doc__ or '').strip(),
        'input_schema': input_schema,
    }


TOOLS: list[ToolParam] = [event_tool(model) for model in PROPOSABLE] + [
    {
        'name': REJECT_TOOL,
        'description': (
            "Use when the phrase isn't a game input, is ambiguous, or names a player, "
            "square or card you can't identify."
        ),
        'input_schema': {
            'type': 'object',
            'properties': {
                'reason': {
                    'type': 'string',
                    'description': 'Short question or reason, in transcript language.',
                }
            },
            'required': ['reason'],
        },
    }
]


def _board_table() -> str:
    lines = []
    for square in SQUARES:
        details: list[str] = [square.kind]
        if square.group and square.kind == 'street':
            details.append(square.group)
        if square.price:
            details.append(f'{square.price} €')
        lines.append(f'{square.index:2} {square.name} ({", ".join(details)})')
    return '\n'.join(lines)


def _card_list() -> str:
    return '\n'.join(f'{c.id} [{CARD_DECK[c.id]}]: {c.text}' for c in CARDS.values())


SYSTEM_PROMPT = f"""\
You turn what players say at a physical Monopoly table into one structured game event.

The table plays the German classic edition with euro amounts. A player holds a button \
and says a short phrase, such as "Alice hat eine Sieben gewürfelt" or "Bob kauft die \
Straße". You get the transcript and the current game state as JSON.

Answer with one tool call per event the speaker reports, in the order they happened \
(a phrase may report several), or with {REJECT_TOOL} if you can't map it with \
confidence. If the app rejects a call, you get the reason and one chance to fix your \
calls.

How to fill in events:
- Record only what was said. The app computes movement, GO salary, rent and taxes \
itself, so a roll is just a dice_rolled event, never a separate payment.
- A roll by the next player implies the current turn ended: propose just the roll, \
the app adds the turn end itself.
- Players: use player ids from the state. Speakers use names or nicknames.
- Dice: dice_rolled needs both dice. If only the total is given: an odd total can be \
split any way; 2 is 1+1 and 12 is 6+6; for 4, 6, 8 or 10 use a double only if the \
speaker said so, a non-double split if they said it wasn't one, otherwise call \
{REJECT_TOOL} and ask whether it was a double.
- "it" or "the street" when buying means the square in state.pending.
- Auctions: each spoken bid is a bid_placed. When the auction is closed, the highest \
bidder buys with property_bought at their bid; buy_declined only if nobody bid.
- Trades between two humans are one trade_completed. A trade with Fable is an offer: \
a human's offer to Fable is trade_proposed, and a human answering Fable's open offer \
(state.offer) is trade_accepted or trade_declined. Never record Fable's own answer.
- Cards: pick the card id below whose text matches what was described.
- Buildings: one list entry per building step on a square. The 5th step is the hotel.
- Square numbers are board indices from the table below.

Board:
{_board_table()}

Cards:
{_card_list()}
"""


@cache
def client() -> AsyncAnthropic:
    """Shared API client (Haiku here, Fable in dynamic mode)."""
    return AsyncAnthropic()


def next_expected(state: GameState) -> str:
    """What the rules expect next, so Haiku can place a phrase in the turn."""
    names = {p.id: p.name for p in state.players}
    player = next(p for p in state.players if p.id == state.current_player)
    pending = state.pending
    if pending:
        square = SQUARES[pending.square].name
        if pending.kind == 'buy':
            return f'{names.get(pending.player or "")} buys {square} or declines'
        if pending.bidder:
            return (
                f'Auction of {square}, highest bid {pending.bid} € by '
                f'{names[pending.bidder]}: a higher bid, or the auction closes with '
                f'{names[pending.bidder]} buying at {pending.bid} €'
            )
        return f'Auction of {square}: a first bid, or nobody bids'
    if state.phase == 'pre-roll':
        jail = (
            ' (in jail: may first pay the fine or use a card)' if player.in_jail else ''
        )
        return f'{player.name} rolls{jail}'
    steps = []
    if state.offer:
        steps.append(
            f'{names[state.offer.partner]} may answer the trade offer from '
            f'{names[state.offer.player]}'
        )
    if player.cash < 0:
        steps.append(f'{player.name} owes {-player.cash} €: raise money or go bankrupt')
    if SQUARES[player.position].kind in ('chance', 'community'):
        steps.append(f'{player.name} draws a card, unless already done')
    after = state.model_copy(deep=True)
    next_turn(after)
    steps.append(
        f'{player.name} ends the turn, then {names[after.current_player]} rolls'
    )
    return '; '.join(steps)


def dry_run(
    state: GameState, event: GameEvent
) -> tuple[GameState, list[GameEvent], list[EventChange]]:
    """Apply to a copy. A roll by another player first ends the current turn."""
    try:
        new, changes = apply_with_changes(state, event)
        return new, [event], changes
    except IllegalEvent as error:
        if not isinstance(event, DiceRolled) or event.player == state.current_player:
            raise
        current = next(p.name for p in state.players if p.id == state.current_player)
        bridge = TurnEnded(
            source='app',
            player=state.current_player,
            summary=f'Zug von {current} endet.',
        )
        try:
            middle, ended = apply_with_changes(state, bridge)
        except (IllegalEvent, InvariantViolation) as reason:
            raise IllegalEvent(
                f"{error}. {current}'s turn can't end yet: {reason}"
            ) from reason
        try:
            new, rolled = apply_with_changes(middle, event)
        except IllegalEvent:
            raise error from None
        return new, [bridge, event], ended + rolled


def to_proposal(
    calls: list[ToolCall], state: GameState
) -> tuple[Proposal, list[str], bool]:
    """Turn tool calls into one proposal by dry-running them in order.

    Returns the proposal, one result text per call (sent back to Haiku on a retry), and
    whether a retry could help: not when Haiku itself rejected the phrase.
    """
    events: list[GameEvent] = []
    readbacks: list[str] = []
    changes: list[EventChange] = []
    results: list[str] = []
    current = state

    def stop(problem: str, readback: str = '') -> Proposal:
        results.extend([NOT_CHECKED] * (len(calls) - len(results)))
        spoken = ' '.join([*readbacks, readback]).strip()
        return Proposal(
            events=events, readback=spoken, changes=changes, problem=problem
        )

    for name, tool_input in calls:
        if name == REJECT_TOOL:
            results.append(OK)
            return (
                stop(str(tool_input.get('reason') or 'Not understood')),
                results,
                False,
            )
        data = dict(tool_input)
        readback = str(data.pop('readback', ''))
        payload = {**data, 'type': name, 'source': 'haiku', 'summary': readback}
        try:
            event = EVENT_ADAPTER.validate_python(payload)
            current, applied, applied_changes = dry_run(current, event)
        except ValidationError as error:
            first = error.errors()[0]
            location = '.'.join(str(part) for part in first['loc'])
            problem = f'Invalid {location}: {first["msg"]}'
        except (IllegalEvent, InvariantViolation) as error:
            problem = str(error)
        else:
            events.extend(applied)
            readbacks.extend(e.summary for e in applied)
            changes.extend(applied_changes)
            results.append(OK)
            continue
        results.append(problem)
        return stop(problem, readback), results, True
    return (
        Proposal(events=events, readback=' '.join(readbacks), changes=changes),
        results,
        False,
    )


async def propose(transcript: str, state: GameState) -> tuple[Proposal, Usage]:
    """Ask Haiku for the events behind `transcript`. Raises anthropic errors."""
    usage = Usage()
    messages: list[MessageParam] = [
        {
            'role': 'user',
            'content': (
                f'Game state:\n{state.model_dump_json()}\n\n'
                f'Next expected by the rules: {next_expected(state)}\n\n'
                f'Transcript: «{transcript}»'
            ),
        }
    ]
    proposal = Proposal(problem='No answer')
    for _ in range(MAX_ROUNDS):
        response = await client().messages.create(
            model=MODEL,
            max_tokens=8000,
            output_config={'effort': 'low'},
            system=[
                {
                    'type': 'text',
                    'text': SYSTEM_PROMPT,
                    'cache_control': {'type': 'ephemeral'},
                }
            ],
            tools=TOOLS,
            tool_choice={'type': 'auto'},
            messages=messages,
        )
        usage.add(response)
        if response.stop_reason == 'refusal':
            return Proposal(problem='Haiku declined to parse this input'), usage
        blocks = [b for b in response.content if b.type == 'tool_use']
        if not blocks:
            text = ' '.join(b.text for b in response.content if b.type == 'text')
            problem = text.strip() or f'No event returned ({response.stop_reason})'
            return Proposal(problem=problem), usage
        calls = [(b.name, dict(b.input)) for b in blocks]
        proposal, results, retry = to_proposal(calls, state)
        if not retry:
            break
        feedback: list[ToolResultBlockParam] = [
            {
                'type': 'tool_result',
                'tool_use_id': block.id,
                'content': result,
                'is_error': result != OK,
            }
            for block, result in zip(blocks, results, strict=True)
        ]
        messages += [
            {'role': 'assistant', 'content': response.content},
            {'role': 'user', 'content': feedback},
        ]
    return proposal, usage
