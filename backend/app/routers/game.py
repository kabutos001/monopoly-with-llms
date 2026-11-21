"""Game API: read the state, turn phrases into game changes, apply, undo, switch mode.

Static mode: Haiku proposes events, the table confirms, the reducer applies them.
Dynamic mode: Fable reads each phrase and its update is applied straight away.
"""

import asyncio
import time
from datetime import UTC, datetime

import anthropic
from fastapi import APIRouter, File, HTTPException, UploadFile, status
from pydantic import Field

from .. import fable
from ..config import settings
from ..game.base import CamelModel
from ..game.checker import InvariantViolation, check_invariants
from ..game.events import GameEvent, ModeSwitched
from ..game.reducer import IllegalEvent
from ..game.state import GameState, Mode
from ..game_store import store
from ..haiku import MODEL, propose
from .voice import speaker_lines, transcribe

router = APIRouter(prefix='/api/game', tags=['game'])

# One phrase at a time: each update must see the state the previous one left.
fable_lock = asyncio.Lock()


class ResetRequest(CamelModel):
    """New game options. Players in turn order; the one called Fable is the AI."""

    players: list[str] | None = Field(default=None, min_length=2, max_length=8)
    debug: bool = False  # start the seeded debug game instead


class PhraseRequest(CamelModel):
    """A phrase spoken (or typed) while the button was held."""

    text: str = Field(min_length=1, max_length=500)


class ModeRequest(CamelModel):
    """Which mode to switch to."""

    mode: Mode


def current_state() -> GameState:
    """The live state (the store always holds one)."""
    assert store.state is not None
    return store.state


def snapshot() -> dict:
    """State, full log and banter, as JSON-ready dicts."""
    return {
        'state': current_state().model_dump(mode='json'),
        'log': [entry.model_dump(mode='json') for entry in store.entries],
        'banter': [line.model_dump(mode='json') for line in store.banter],
    }


def rejected(error: Exception) -> HTTPException:
    """409 for events that contradict the game state."""
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={'error': 'Illegal event', 'message': str(error)},
    )


def model_failed(error: anthropic.AnthropicError) -> HTTPException:
    """502 for failed Claude calls."""
    return HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail={
            'error': 'Claude call failed',
            'message': f'{type(error).__name__}: {error}',
        },
    )


def require_mode(mode: Mode) -> None:
    """409 unless the game is in `mode`."""
    if current_state().mode != mode:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                'error': 'Wrong mode',
                'message': f'The game is not in {mode} mode',
            },
        )


def invariant_problems(state: GameState) -> str | None:
    """The checker's verdict, not enforced: the silent audit in dynamic mode."""
    try:
        check_invariants(state)
    except InvariantViolation as error:
        return str(error)
    return None


def elapsed_ms(start: float) -> int:
    """Milliseconds since `start` (a perf_counter reading)."""
    return round((time.perf_counter() - start) * 1000)


@router.get('')
def get_game() -> dict:
    """Get the current state and the event log."""
    return {'data': snapshot()}


@router.post('/proposals')
async def create_proposal(payload: PhraseRequest) -> dict:
    """Static mode: Haiku proposes events for a phrase. Applies nothing."""
    require_mode('static')
    start = time.perf_counter()
    try:
        proposal, usage = await propose(payload.text, current_state())
    except anthropic.AnthropicError as error:
        raise model_failed(error) from error
    store.add_metric(
        {
            'kind': 'phrase',
            'mode': 'static',
            'model': MODEL,
            'transcript': payload.text,
            'latencyMs': elapsed_ms(start),
            **usage.model_dump(),
            'outcome': 'problem' if proposal.problem else 'proposed',
            'problem': proposal.problem,
            'events': [event.type for event in proposal.events],
            'inferred': sum(event.source == 'app' for event in proposal.events),
        }
    )
    return {'data': proposal.model_dump(mode='json')}


@router.post('/updates', status_code=status.HTTP_201_CREATED)
async def create_update(payload: PhraseRequest) -> dict:
    """Dynamic mode: Fable reads a phrase and its update is applied right away."""
    async with fable_lock:
        require_mode('dynamic')
        start = time.perf_counter()
        metric = {
            'kind': 'phrase',
            'mode': 'dynamic',
            'model': settings.fable_model,
            'transcript': payload.text,
        }
        try:
            event, usage = await fable.update(
                payload.text, current_state(), store.entries, store.banter
            )
            [entry] = store.append([event])
        except anthropic.AnthropicError as error:
            raise model_failed(error) from error
        except (IllegalEvent, InvariantViolation) as error:
            store.add_metric(
                {
                    **metric,
                    'latencyMs': elapsed_ms(start),
                    'outcome': 'failed',
                    'problem': str(error),
                }
            )
            raise rejected(error) from error
        store.add_metric(
            {
                **metric,
                'latencyMs': elapsed_ms(start),
                **usage.model_dump(),
                'outcome': 'applied',
                'said': sum(step.kind == 'said' for step in event.steps),
                'inferred': sum(step.kind == 'inferred' for step in event.steps),
                'changes': len(event.changes),
                'question': event.question,
                'invariantProblems': invariant_problems(current_state()),
            }
        )
    return {
        'data': {'entry': entry.model_dump(mode='json'), **snapshot()},
        'message': 'Update applied',
    }


@router.post('/events', status_code=status.HTTP_201_CREATED)
def create_events(events: list[GameEvent]) -> dict:
    """Apply confirmed events in order, all or none, and save them to disk."""
    try:
        entries = store.append(events)
    except (IllegalEvent, InvariantViolation) as error:
        raise rejected(error) from error
    return {
        'data': {'entries': [e.model_dump(mode='json') for e in entries], **snapshot()},
        'message': 'Events applied',
    }


@router.post('/mode', status_code=status.HTTP_201_CREATED)
def switch_mode(payload: ModeRequest) -> dict:
    """Switch mode. Into static mode, the checker audits Fable's books first (409)."""
    label = 'Dynamischer' if payload.mode == 'dynamic' else 'Statischer'
    event = ModeSwitched(source='human', mode=payload.mode, summary=f'{label} Modus')
    try:
        store.append([event])
    except (IllegalEvent, InvariantViolation) as error:
        raise rejected(error) from error
    return {'data': snapshot(), 'message': f'Switched to {payload.mode} mode'}


@router.post('/undo')
def undo_last_event() -> dict:
    """Drop the last event and replay the log."""
    try:
        removed = store.undo()
    except IllegalEvent as error:
        raise rejected(error) from error
    age = datetime.now(UTC) - removed.event.timestamp
    store.add_metric(
        {
            'kind': 'undo',
            'mode': current_state().mode,
            'removed': removed.event.type,
            'transcript': getattr(removed.event, 'transcript', None),
            'secondsAfter': round(age.total_seconds()),
        }
    )
    return {
        'data': {'removed': removed.model_dump(mode='json'), **snapshot()},
        'message': f'Undid event #{removed.event.id}',
    }


@router.get('/metrics')
def get_metrics() -> dict:
    """Per-phrase measurements and undos for the current game."""
    return {'data': store.metrics}


@router.post('/reset')
def reset_game(payload: ResetRequest | None = None) -> dict:
    """Archive the current game and start a new one (or the debug game)."""
    options = payload or ResetRequest()
    store.reset(options.players, debug=options.debug)
    return {'data': snapshot(), 'message': 'New game started'}


@router.post('/banter', status_code=status.HTTP_201_CREATED)
async def add_banter(audio: UploadFile = File(...)) -> dict:
    """Transcribe a chunk of table talk (with speakers) into the banter log."""
    result = await transcribe(audio, diarize=True)
    added = store.add_banter(speaker_lines(result.get('words') or []))
    return {'data': {'lines': [line.model_dump(mode='json') for line in added]}}
