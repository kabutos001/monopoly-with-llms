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
from .game.reducer import IllegalEvent, apply_with_changes, replay
from .game.state import EventChange, GameState, HouseRules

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


DEFAULT_PLAYERS = ['Alice', 'Bob', 'Agent']


def player_id(name: str, index: int) -> str:
    """A stable id from a name: lowercase letters and digits."""
    return re.sub(r'[^a-z0-9]', '', name.lower()) or f'p{index}'


def new_game_events(
    names: list[str], agent: str | None = None, rules: HouseRules | None = None
) -> list[GameEvent]:
    """A fresh game. Names in turn order; `agent` names the AI (default: "Agent")."""
    agent = (agent or 'Agent').lower()
    players = [
        NewPlayer(id=player_id(name, index), name=name, is_agent=name.lower() == agent)
        for index, name in enumerate(names, start=1)
    ]
    return [
        GameStarted(
            source='human',
            summary='Neues Spiel',
            players=players,
            rules=rules or HouseRules(),
        )
    ]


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
        roll('agent', 2, 3),  # Südbahnhof
        buy('agent', 5),
        end('agent'),
        roll('alice', 4, 5),  # Elektrizitätswerk
        buy('alice', 12),
        end('alice'),
    ]


GAME_ID_FORMAT = '%Y%m%d-%H%M%S-%f'  # the game's start time (UTC): unique, sortable


class GameStore:
    """Holds one game. Every change is written to disk before it's acknowledged.

    Each game lives in its own folder `<saves_dir>/<game id>/` with its event log,
    banter and metrics. On startup the newest game is resumed.
    """

    def __init__(self, saves_dir: Path) -> None:
        self.saves_dir = saves_dir
        self.lock = threading.Lock()
        self.state: GameState | None = None
        self.entries: list[LogEntry] = []
        self.banter: list[BanterLine] = []
        self.metrics: list[dict[str, Any]] = []
        folders = sorted(path.parent for path in saves_dir.glob('*/game.jsonl'))
        if folders:
            self._load(folders[-1])
        else:
            self._start(new_game_events(DEFAULT_PLAYERS))

    @property
    def game_id(self) -> str:
        """The current game's id, which is also its folder name."""
        return self.folder.name

    @property
    def path(self) -> Path:
        """The event log."""
        return self.folder / 'game.jsonl'

    @property
    def banter_path(self) -> Path:
        """Table talk outside the button."""
        return self.folder / 'banter.jsonl'

    @property
    def metrics_path(self) -> Path:
        """Per-phrase measurements and undos."""
        return self.folder / 'metrics.jsonl'

    def _load(self, folder: Path) -> None:
        self.folder = folder
        lines = self.path.read_text(encoding='utf-8').splitlines()
        self._replay([EVENT_ADAPTER.validate_json(line) for line in lines if line])
        if self.banter_path.exists():
            lines = self.banter_path.read_text(encoding='utf-8').splitlines()
            self.banter = [
                BanterLine.model_validate_json(line) for line in lines if line
            ]
        if self.metrics_path.exists():
            lines = self.metrics_path.read_text(encoding='utf-8').splitlines()
            self.metrics = [json.loads(line) for line in lines if line]

    def _start(self, events: list[GameEvent]) -> None:
        """Replay `events` as a new game in a folder of its own."""
        self._replay(events)
        self.folder = self.saves_dir / events[0].timestamp.strftime(GAME_ID_FORMAT)
        self.folder.mkdir(parents=True)
        self.banter, self.metrics = [], []
        self._rewrite()
        logger.info('Started game %s', self.game_id)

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

    def undo(self, event_id: int | None = None) -> list[LogEntry]:
        """Drop event `event_id` (default: the last) and all after it, then replay.

        The game start can't be undone.
        """
        with self.lock:
            keep = len(self.entries) - 1 if event_id is None else event_id - 1
            if not 1 <= keep < len(self.entries):
                raise IllegalEvent('Nothing to undo')
            removed = self.entries[keep:]
            self._replay([e.event for e in self.entries[:keep]])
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

    def reset(self, events: list[GameEvent] | None = None) -> None:
        """Start `events` as a new game. The current one stays in its folder.

        Raises IllegalEvent before touching anything if `events` don't replay.
        """
        events = events or new_game_events(DEFAULT_PLAYERS)
        replay(events)
        with self.lock:
            self._start(events)


store = GameStore(settings.saves_dir)
