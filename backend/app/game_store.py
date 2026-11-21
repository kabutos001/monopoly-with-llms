"""The active game: an append-only JSON-lines log on disk, replayed into state."""

import json
import logging
import os
import re
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .config import settings
from .game.base import CamelModel
from .game.events import (
    EVENT_ADAPTER,
    DiceRolled,
    GameEvent,
    GameStarted,
    NewPlayer,
    PropertyBought,
    TurnEnded,
)
from .game.reducer import IllegalEvent, apply_with_changes
from .game.state import EventChange, GameState

logger = logging.getLogger(__name__)


class LogEntry(CamelModel):
    """An applied event with the turn it happened in and what it changed."""

    event: GameEvent
    turn: int
    changes: list[EventChange]


class BanterLine(CamelModel):
    """Something said outside the push-to-talk button, tagged with its turn."""

    id: int
    turn: int
    speaker: str
    text: str


DEFAULT_PLAYERS = ['Alice', 'Bob', 'Fable']


def new_game_events(names: list[str]) -> list[GameEvent]:
    """A fresh game. Names in turn order; the player called Fable is the AI."""
    players = [
        NewPlayer(
            id=re.sub(r'[^a-z0-9]', '', name.lower()) or f'p{index}',
            name=name,
            is_fable=name.lower() == 'fable',
        )
        for index, name in enumerate(names, start=1)
    ]
    return [GameStarted(source='human', summary='Neues Spiel', players=players)]


def debug_events() -> list[GameEvent]:
    """A short debug game: everyone bought something, Bob is about to roll on turn 5."""

    def roll(player: str, a: int, b: int) -> DiceRolled:
        return DiceRolled(source='human', player=player, dice=(a, b))

    def buy(player: str, square: int) -> PropertyBought:
        return PropertyBought(source='human', player=player, square=square)

    def end(player: str) -> TurnEnded:
        return TurnEnded(source='human', player=player)

    return [
        *new_game_events(DEFAULT_PLAYERS),
        roll('alice', 1, 2),  # Turmstraße
        buy('alice', 3),
        end('alice'),
        roll('bob', 3, 5),  # Elisenstraße
        buy('bob', 8),
        end('bob'),
        roll('fable', 2, 3),  # Südbahnhof
        buy('fable', 5),
        end('fable'),
        roll('alice', 4, 5),  # Elektrizitätswerk
        buy('alice', 12),
        end('alice'),
    ]


class GameStore:
    """Holds one game. Every change is written to disk before it's acknowledged."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.banter_path = path.with_name('banter.jsonl')
        self.metrics_path = path.with_name('metrics.jsonl')
        self.lock = threading.Lock()
        self.state: GameState | None = None
        self.entries: list[LogEntry] = []
        self.banter: list[BanterLine] = []
        self.metrics: list[dict[str, Any]] = []
        if path.exists():
            lines = path.read_text(encoding='utf-8').splitlines()
            self._replay([EVENT_ADAPTER.validate_json(line) for line in lines if line])
        else:
            self._replay(new_game_events(DEFAULT_PLAYERS))
            self._rewrite()
        if self.banter_path.exists():
            lines = self.banter_path.read_text(encoding='utf-8').splitlines()
            self.banter = [
                BanterLine.model_validate_json(line) for line in lines if line
            ]
        if self.metrics_path.exists():
            lines = self.metrics_path.read_text(encoding='utf-8').splitlines()
            self.metrics = [json.loads(line) for line in lines if line]

    def _replay(self, events: list[GameEvent]) -> None:
        self.state, self.entries = None, []
        for index, event in enumerate(events, start=1):
            event.id = index
            self._apply(event)

    def _apply(self, event: GameEvent) -> LogEntry:
        turn = self.state.turn if self.state else 1
        self.state, changes = apply_with_changes(self.state, event)
        entry = LogEntry(event=event, turn=turn, changes=changes)
        self.entries.append(entry)
        return entry

    def _rewrite(self) -> None:
        """Atomically replace the file with the current log."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix('.tmp')
        lines = [EVENT_ADAPTER.dump_json(e.event).decode() + '\n' for e in self.entries]
        tmp.write_text(''.join(lines), encoding='utf-8')
        os.replace(tmp, self.path)

    def append(self, events: list[GameEvent]) -> list[LogEntry]:
        """Apply all events, then append them to disk; all or nothing.

        Raises IllegalEvent or InvariantViolation.
        """
        with self.lock:
            previous_state, previous_count = self.state, len(self.entries)
            try:
                for event in events:
                    event.id = len(self.entries) + 1
                    event.timestamp = datetime.now(UTC)
                    self._apply(event)
                with self.path.open('a', encoding='utf-8') as file:
                    for event in events:
                        file.write(EVENT_ADAPTER.dump_json(event).decode() + '\n')
                    file.flush()
                    os.fsync(file.fileno())
            except Exception:
                self.state = previous_state
                del self.entries[previous_count:]
                raise
            return self.entries[previous_count:]

    def undo(self) -> LogEntry:
        """Drop the last event and replay. The game start can't be undone."""
        with self.lock:
            if len(self.entries) <= 1:
                raise IllegalEvent('Nothing to undo')
            removed = self.entries[-1]
            self._replay([e.event for e in self.entries[:-1]])
            self._rewrite()
            return removed

    def add_banter(self, lines: list[tuple[str, str]]) -> list[BanterLine]:
        """Append (speaker, text) lines to the current turn's banter."""
        with self.lock:
            turn = self.state.turn if self.state else 1
            added = [
                BanterLine(
                    id=len(self.banter) + i, turn=turn, speaker=speaker, text=text
                )
                for i, (speaker, text) in enumerate(lines, start=1)
            ]
            self.banter.extend(added)
            with self.banter_path.open('a', encoding='utf-8') as file:
                file.writelines(line.model_dump_json() + '\n' for line in added)
            return added

    def add_metric(self, record: dict[str, Any]) -> None:
        """Append one measurement (phrase, undo) to the metrics log."""
        record = {'at': datetime.now(UTC).isoformat(), **record}
        with self.lock:
            self.metrics.append(record)
            with self.metrics_path.open('a', encoding='utf-8') as file:
                file.write(json.dumps(record, ensure_ascii=False) + '\n')

    def reset(self, names: list[str] | None = None, debug: bool = False) -> None:
        """Archive the current game, banter and metrics, then start a new game."""
        with self.lock:
            stamp = datetime.now(UTC).strftime(
                '%Y%m%d-%H%M%S-%f'
            )  # unique: no overwrites
            for path in (self.path, self.banter_path, self.metrics_path):
                if path.exists():
                    path.rename(path.with_name(f'{path.stem}-{stamp}.jsonl'))
            self.banter, self.metrics = [], []
            events = (
                debug_events() if debug else new_game_events(names or DEFAULT_PLAYERS)
            )
            self._replay(events)
            self._rewrite()
            logger.info('Started a new game at %s', self.path)


# ponytail: one game per server process; add game ids when we need parallel games.
store = GameStore(settings.saves_dir / 'game.jsonl')
