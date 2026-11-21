"""Dynamic mode: Fable keeps the books.

Fable gets the phrase, the state it wrote so far, the recent log and table talk, and
answers with what it worked out: the steps, field changes, speech and maybe a question.
The app applies the changes as given and only checks that the state keeps its shape.
"""

import json
import logging
from typing import Any, Literal, cast

from anthropic.types import MessageParam, ToolParam
from pydantic import Field, ValidationError

from .config import settings
from .game.base import CamelModel
from .game.content import CARD_DECK, CARDS, SQUARES
from .game.events import StateChange, StateUpdated, Step
from .game.reducer import IllegalEvent, apply
from .game.state import GameState
from .game_store import BanterLine, LogEntry
from .haiku import Usage, client

logger = logging.getLogger(__name__)

TOOL = 'update_game'
MAX_ROUNDS = 3  # first try plus two retries when the update doesn't fit the state
HISTORY = 10  # recent log entries Fable sees
TALK = 15  # recent banter lines Fable sees

Effort = Literal['low', 'medium', 'high', 'xhigh', 'max']


class FableReply(CamelModel):
    """Fable's answer to one phrase."""

    say: str = Field(
        description='What you say to the table: short, in the language of the phrase.'
    )
    steps: list[Step] = Field(
        default=[],
        description=(
            'Everything that happened, in order. kind "said": in the phrase; '
            '"inferred": you worked it out.'
        ),
    )
    changes: list[StateChange] = Field(
        default=[], description='Field updates that make the state match the table.'
    )
    question: str | None = Field(
        default=None, description='One short question, or null if nothing is open.'
    )
    notes: str | None = Field(
        default=None, description='Replaces your private notes. Omit to keep them.'
    )


TOOLS: list[ToolParam] = [
    {
        'name': TOOL,
        'description': 'Record your reading of the phrase and update the game state.',
        'input_schema': FableReply.model_json_schema(),
    }
]


def _board() -> str:
    return '\n'.join(
        json.dumps(s.model_dump(exclude_defaults=True), ensure_ascii=False)
        for s in SQUARES
    )


def _cards() -> str:
    return '\n'.join(f'[{CARD_DECK[c.id]}] {c.text}' for c in CARDS.values())


SYSTEM_PROMPT = f"""\
You are Fable. You play Monopoly with friends at a physical table, and you also keep \
the books: the screen next to the board shows the game state you maintain. The app \
does no arithmetic and checks no rules. What you write is the game.

Players hold a button and tell you facts in short, often incomplete phrases. Work out \
everything that must have happened for those facts to be true, including what nobody \
mentioned, and update the state to match the table. If something can't be worked out, \
apply what you're sure of and ask one short question; the answer comes with a later \
phrase. Phrases may also correct you.

You are also the player Fable. When a decision is yours, make it in your own interest \
and include it in the update.

Answer every phrase by calling {TOOL} once.

Each change sets one field. Targets and their fields:
- a player id: cash, position (board index), inJail, jailTurns, jailCards, bankrupt
- "square:<index>": owner (player id; null returns it to the bank), houses (0-4, \
5 = hotel), mortgaged
- "bank": houses, hotels (buildings left in the bank), freeParkingPot
- "game": currentPlayer, turn (counts every handover to the next player), phase \
("pre-roll" or "post-move"), doublesCount, lastRoll ([die, die] or null), pending \
({{"kind": "buy" or "auction", "square": index, "player": id or null}} or null)
bank.balance is computed by the app.

The table plays the German classic edition with euro amounts. House rules are in the \
state. Reference data:

Board:
{_board()}

Cards:
{_cards()}
"""


def _log_line(entry: LogEntry) -> str:
    event = entry.event
    if not isinstance(event, StateUpdated):
        fields = event.model_dump_json(exclude={'id', 'timestamp', 'source', 'type'})
        return f'[{event.type}] {fields}'
    steps = '; '.join(step.text for step in event.steps)
    asked = f' You asked: {event.question}' if event.question else ''
    return f'«{event.transcript}» → {steps} → you said: {event.summary}{asked}'


def context(
    transcript: str,
    state: GameState,
    entries: list[LogEntry],
    banter: list[BanterLine],
) -> str:
    """The user message: state, recent log, recent table talk and the phrase."""
    log = '\n'.join(_log_line(e) for e in entries[-HISTORY:]) or '(empty)'
    talk = '\n'.join(f'{b.speaker}: {b.text}' for b in banter[-TALK:]) or '(none)'
    return (
        f'Game state:\n{state.model_dump_json()}\n\n'
        f'Recent log, oldest first:\n{log}\n\n'
        f'Recent table talk (speaker labels are unreliable):\n{talk}\n\n'
        f'Phrase: «{transcript}»'
    )


def to_event(transcript: str, tool_input: Any, state: GameState) -> StateUpdated:
    """Validate the tool input and dry-run it.

    Raises ValidationError or IllegalEvent.
    """
    reply = FableReply.model_validate(tool_input)
    event = StateUpdated(
        source='fable',
        transcript=transcript,
        summary=reply.say,
        steps=reply.steps,
        changes=reply.changes,
        question=reply.question,
        notes=reply.notes,
    )
    apply(state, event)
    return event


async def update(
    transcript: str,
    state: GameState,
    entries: list[LogEntry],
    banter: list[BanterLine],
) -> tuple[StateUpdated, Usage]:
    """Ask Fable for the update behind `transcript`.

    Raises IllegalEvent when no valid update comes back; anthropic errors pass through.
    """
    usage = Usage()
    messages: list[MessageParam] = [
        {'role': 'user', 'content': context(transcript, state, entries, banter)}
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
            raise IllegalEvent('Fable declined this input')
        call = next((b for b in response.content if b.type == 'tool_use'), None)
        if call is None:
            # Words only, e.g. a question: log it as a reply that changes nothing.
            text = ' '.join(b.text for b in response.content if b.type == 'text')
            return StateUpdated(
                source='fable', transcript=transcript, summary=text.strip()
            ), usage
        try:
            return to_event(transcript, call.input, state), usage
        except (ValidationError, IllegalEvent) as error:
            problem = str(error)
            logger.info('Fable update rejected: %s', problem)
        messages += [
            {'role': 'assistant', 'content': response.content},
            {
                'role': 'user',
                'content': [
                    {
                        'type': 'tool_result',
                        'tool_use_id': call.id,
                        'content': f'Not applied: {problem} Call {TOOL} again with '
                        'the complete corrected update.',
                        'is_error': True,
                    }
                ],
            },
        ]
    raise IllegalEvent(f'Fable could not produce a valid update: {problem}')
