"""Game API: read the state, turn phrases into game changes, apply, undo, switch mode.

Static mode: the parser proposes events, the table confirms, the reducer applies them.
Dynamic mode: Agent reads each phrase and its update is applied straight away.
In static mode Agent plays too: `agentDecision` says when a decision waits for it.
"""

import asyncio
import time
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, UploadFile, status
from pydantic import Field, StringConstraints, model_validator

from .. import agent, decide
from ..config import settings
from ..game.base import CamelModel
from ..game.checker import InvariantViolation, check_invariants
from ..game.events import GameEvent, ModeSwitched
from ..game.reducer import IllegalEvent
from ..game.state import GameState, HouseRules, Mode
from ..game_store import (
    DEFAULT_PLAYERS,
    debug_events,
    new_game_events,
    player_id,
    store,
)
from ..llm import ModelError
from ..llm_parser import propose
from .voice import speaker_lines, transcribe

router = APIRouter(prefix='/api/game', tags=['game'])

# One phrase at a time: each update must see the state the previous one left.
agent_lock = asyncio.Lock()


class ResetRequest(CamelModel):
    """New game options. Players in turn order; `agent` names the AI player."""

    players: (
        list[
            Annotated[
                str,
                StringConstraints(strip_whitespace=True, min_length=1, max_length=30),
            ]
        ]
        | None
    ) = Field(default=None, min_length=2, max_length=8)
    agent: str | None = None  # default: the player called Agent
    rules: HouseRules | None = None  # default: the official rules
    debug: bool = False  # start the seeded debug game instead

    @model_validator(mode='after')
    def names_fit(self) -> 'ResetRequest':
        """Player ids come from names, so names must differ in letters and digits."""
        names = self.players or []
        ids = [player_id(name, index) for index, name in enumerate(names, start=1)]
        if len(set(ids)) != len(ids):
            raise ValueError('Player names must differ')
        lowered = [name.lower() for name in names]
        if self.agent and self.agent.strip().lower() not in lowered:
            raise ValueError(f'{self.agent} is not one of the players')
        return self


class PhraseRequest(CamelModel):
    """A phrase spoken (or typed) while the button was held."""

    text: str = Field(min_length=1, max_length=2000)


class UndoRequest(CamelModel):
    """Rewind to before this event (default: the last one)."""

    event_id: int | None = None


class ModeRequest(CamelModel):
    """Which mode to switch to."""

    mode: Mode


def current_state() -> GameState:
    """The live state (the store always holds one)."""
    assert store.state is not None
    return store.state


def snapshot() -> dict:
    """Game id, state, log, banter and the agent's waiting decision, JSON-ready."""
    return {
        'gameId': store.game_id,
        'state': current_state().model_dump(mode='json'),
        'agentDecision': decide.decision(current_state(), store.entries),
        'log': [entry.model_dump(mode='json') for entry in store.entries],
        'banter': [line.model_dump(mode='json') for line in store.banter],
    }


def rejected(error: Exception) -> HTTPException:
    """409 for events that contradict the game state."""
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={'error': 'Illegal event', 'message': str(error)},
    )


def model_failed(error: ModelError) -> HTTPException:
    """502 for failed model calls."""
    return HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail={
            'error': 'Model call failed',
            'message': str(error),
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
    """Static mode: the parser proposes events for a phrase. Applies nothing."""
    require_mode('static')
    start = time.perf_counter()
    try:
        proposal, usage = await propose(payload.text, current_state())
    except ModelError as error:
        raise model_failed(error) from error
    store.add_metric(
        {
            'kind': 'phrase',
            'mode': 'static',
            'model': settings.parser_model,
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
    """Dynamic mode: Agent reads a phrase and its update is applied right away."""
    async with agent_lock:
        require_mode('dynamic')
        start = time.perf_counter()
        metric = {
            'kind': 'phrase',
            'mode': 'dynamic',
            'model': settings.agent_model,
            'transcript': payload.text,
        }
        try:
            event, usage = await agent.update(
                payload.text, current_state(), store.entries, store.banter
            )
            [entry] = store.append([event])
        except ModelError as error:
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
                'awaitsAnswer': event.awaits_answer,
                'invariantProblems': invariant_problems(current_state()),
            }
        )
    return {
        'data': {'entry': entry.model_dump(mode='json'), **snapshot()},
        'message': 'Update applied',
    }


@router.post('/agent', status_code=status.HTTP_201_CREATED)
async def create_agent_decision() -> dict:
    """Static mode: Agent makes the decision waiting for it; its actions apply."""
    async with agent_lock:
        require_mode('static')
        ask = decide.decision(current_state(), store.entries)
        if ask is None:
            return {
                'data': {'entries': [], **snapshot()},
                'message': 'Nothing to decide',
            }
        start = time.perf_counter()
        metric = {'kind': 'decision', 'mode': 'static', 'model': settings.agent_model}
        try:
            events, usage = await decide.decide(
                ask, current_state(), store.entries, store.banter
            )
            entries = store.append(events)
        except ModelError as error:
            raise model_failed(error) from error
        except (IllegalEvent, InvariantViolation) as error:
            store.add_metric(
                {
                    **metric,
                    'transcript': ask,
                    'latencyMs': elapsed_ms(start),
                    'outcome': 'failed',
                    'problem': str(error),
                }
            )
            raise rejected(error) from error
        store.add_metric(
            {
                **metric,
                'transcript': ask,
                'latencyMs': elapsed_ms(start),
                **usage.model_dump(),
                'outcome': 'applied',
                'events': [event.type for event in events],
            }
        )
    return {
        'data': {'entries': [e.model_dump(mode='json') for e in entries], **snapshot()},
        'message': 'Agent decided',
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
    """Switch mode. Into static mode, the checker audits Agent's books first (409)."""
    label = 'Dynamischer' if payload.mode == 'dynamic' else 'Statischer'
    event = ModeSwitched(source='human', mode=payload.mode, summary=f'{label} Modus')
    try:
        store.append([event])
    except (IllegalEvent, InvariantViolation) as error:
        raise rejected(error) from error
    return {'data': snapshot(), 'message': f'Switched to {payload.mode} mode'}


@router.post('/undo')
def undo_events(payload: UndoRequest | None = None) -> dict:
    """Drop an event (default: the last) and everything after it, then replay.

    If Agent acted after it, `agentDecision` is set again and the table asks Agent anew.
    """
    try:
        removed = store.undo(payload.event_id if payload else None)
    except IllegalEvent as error:
        raise rejected(error) from error
    first = removed[0].event
    age = datetime.now(UTC) - first.timestamp
    store.add_metric(
        {
            'kind': 'undo',
            'mode': current_state().mode,
            'removed': ', '.join(entry.event.type for entry in removed),
            'transcript': getattr(first, 'transcript', None),
            'secondsAfter': round(age.total_seconds()),
        }
    )
    return {
        'data': {
            'removed': [entry.model_dump(mode='json') for entry in removed],
            **snapshot(),
        },
        'message': f'Undid {len(removed)} event(s) from #{first.id}',
    }


@router.get('/metrics')
def get_metrics() -> dict:
    """Per-phrase measurements and undos for the current game."""
    return {'data': store.metrics}


@router.post('/reset')
def reset_game(payload: ResetRequest | None = None) -> dict:
    """Start a new game (or the debug game). The current one stays in saves/."""
    options = payload or ResetRequest()
    events = (
        debug_events()
        if options.debug
        else new_game_events(
            options.players or DEFAULT_PLAYERS, options.agent, options.rules
        )
    )
    try:
        store.reset(events)
    except (IllegalEvent, InvariantViolation) as error:
        raise rejected(error) from error
    return {'data': snapshot(), 'message': 'New game started'}


@router.post('/banter', status_code=status.HTTP_201_CREATED)
async def add_banter(audio: UploadFile = File(...)) -> dict:
    """Transcribe a chunk of table talk (with speakers) into the banter log."""
    result = await transcribe(audio, diarize=True)
    added = store.add_banter(speaker_lines(result.get('words') or []))
    return {'data': {'lines': [line.model_dump(mode='json') for line in added]}}
