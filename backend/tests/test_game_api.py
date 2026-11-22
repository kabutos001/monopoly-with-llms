"""Game API, disk persistence and parser tool glue. No network calls.

Runs against a temporary saves folder (see conftest): each test starts the debug game.
"""

from __future__ import annotations

import json
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.game.reducer import replay
from app.game_store import GameStore, store
from app.llm_parser import (
    APP_FIELDS,
    NOT_CHECKED,
    OK,
    REJECT_TOOL,
    TOOLS,
    next_expected,
    to_proposal,
)
from app.routers.voice import speaker_lines


@pytest.fixture(autouse=True)
def debug_game(client: TestClient) -> Iterator[None]:
    client.post('/api/game/reset', json={'debug': True})
    yield
    client.post('/api/game/reset')


def bob_rolls(a: int, b: int) -> dict:
    return {'type': 'dice_rolled', 'source': 'human', 'player': 'bob', 'dice': [a, b]}


def test_seed_game_is_waiting_for_bob(client: TestClient) -> None:
    data = client.get('/api/game').json()['data']
    assert data['state']['currentPlayer'] == 'bob'
    assert data['state']['turn'] == 5
    assert data['log'][0]['event']['type'] == 'game_started'


def test_apply_persist_and_undo(client: TestClient) -> None:
    # 8 → 12 Elektrizitätswerk: 4 × 4 rent to Alice
    response = client.post('/api/game/events', json=[bob_rolls(1, 3)])
    assert response.status_code == 201
    changes = response.json()['data']['entries'][0]['changes']
    assert {'target': 'bob', 'field': 'cash', 'before': 1400, 'after': 1384} in changes

    reloaded = GameStore(store.saves_dir)
    assert reloaded.state == store.state

    assert client.post('/api/game/undo').status_code == 200
    assert GameStore(store.saves_dir).state is not None
    assert GameStore(store.saves_dir).state.players[1].cash == 1400  # type: ignore[union-attr]


def test_illegal_batch_is_409_and_applies_nothing(client: TestClient) -> None:
    count = len(store.entries)
    response = client.post(
        '/api/game/events',
        json=[bob_rolls(1, 3), {**bob_rolls(1, 3), 'player': 'alice'}],
    )
    assert response.status_code == 409
    assert "not Alice's turn" in response.json()['message']
    assert (
        len(store.entries) == count and len(GameStore(store.saves_dir).entries) == count
    )
    assert store.state is not None and store.state.phase == 'pre-roll'


def test_tools_hide_app_fields() -> None:
    names = [tool.name for tool in TOOLS]
    assert len(names) == len(set(names)) and REJECT_TOOL in names
    for tool in TOOLS:
        assert not APP_FIELDS & set(tool.schema['properties'])
        json.dumps(tool.schema)  # must be serialisable for the API


def test_tool_calls_become_checked_proposal() -> None:
    state = store.state
    assert state is not None
    roll = {'player': 'bob', 'dice': [2, 2], 'readback': 'Bob: Pasch, 4'}
    ok, results, retry = to_proposal([('dice_rolled', roll)], state)
    assert ok.problem is None and results == [OK] and not retry
    assert ok.events[0].summary == 'Bob: Pasch, 4' and ok.events[0].source == 'parser'
    # 8 → 12 Elektrizitätswerk, Alice's only utility: 4 × 4 rent
    assert any(c.target == 'alice' and c.after == 1306 for c in ok.changes)

    # Bob rolled, so Alice can't roll yet: the reason goes back for a retry.
    calls = [
        ('dice_rolled', {'player': 'alice', 'dice': [1, 2]}),
        ('turn_ended', {'player': 'alice'}),
    ]
    wrong_turn, results, retry = to_proposal(calls, state)
    assert "not Alice's turn" in str(wrong_turn.problem) and retry
    assert results[1] == NOT_CHECKED and not wrong_turn.events

    bad_dice, _, retry = to_proposal(
        [('dice_rolled', {'player': 'bob', 'dice': [7, 1]})], state
    )
    assert not bad_dice.events and 'dice' in str(bad_dice.problem) and retry

    rejected, _, retry = to_proposal(
        [(REJECT_TOOL, {'reason': 'Pasch oder nicht?'})], state
    )
    assert rejected.problem == 'Pasch oder nicht?' and not retry


def test_one_phrase_many_events_and_implied_turn_end(client: TestClient) -> None:
    # Bob: 8 → 11 Seestraße, buys it; then Agent rolls, which ends Bob's turn.
    state = store.state
    assert state is not None
    calls = [
        ('dice_rolled', {'player': 'bob', 'dice': [1, 2], 'readback': 'Bob 3.'}),
        ('property_bought', {'player': 'bob', 'square': 11, 'readback': 'Kauft.'}),
        ('dice_rolled', {'player': 'agent', 'dice': [1, 3], 'readback': 'Agent 4.'}),
    ]
    proposal, results, _ = to_proposal(calls, state)
    assert proposal.problem is None and results == [OK] * 3
    types = [(e.type, e.source) for e in proposal.events]
    assert types == [
        ('dice_rolled', 'parser'),
        ('property_bought', 'parser'),
        ('turn_ended', 'app'),
        ('dice_rolled', 'parser'),
    ]
    assert proposal.readback == 'Bob 3. Kauft. Zug von Bob endet. Agent 4.'

    events = [e.model_dump(mode='json') for e in proposal.events]
    response = client.post('/api/game/events', json=events)
    assert response.status_code == 201
    assert response.json()['data']['state']['currentPlayer'] == 'agent'


def test_implied_turn_end_respects_the_rules() -> None:
    state = store.state
    assert state is not None
    agent_rolls = ('dice_rolled', {'player': 'agent', 'dice': [1, 3]})
    # Bob lands on unowned Seestraße: the buy decision blocks his turn from ending.
    pending, _, _ = to_proposal(
        [('dice_rolled', {'player': 'bob', 'dice': [1, 2]}), agent_rolls], state
    )
    assert "Bob's turn can't end yet" in str(pending.problem)
    assert 'pending buy' in str(pending.problem)
    # Bob rolls a double: he must roll again.
    double, _, _ = to_proposal(
        [('dice_rolled', {'player': 'bob', 'dice': [2, 2]}), agent_rolls], state
    )
    assert 'still has to roll' in str(double.problem)


def test_next_expected() -> None:
    state = store.state
    assert state is not None
    assert next_expected(state) == 'Bob rolls'
    proposal, _, _ = to_proposal(
        [('dice_rolled', {'player': 'bob', 'dice': [1, 2]})], state
    )
    after = replay([e.event for e in store.entries] + proposal.events)
    assert after is not None
    assert next_expected(after) == 'Bob buys Seestraße or declines'


def test_reset_with_setup(client: TestClient) -> None:
    body = {
        'players': [' Anna ', 'Robo', 'Ben'],
        'agent': 'robo',
        'rules': {'startingCash': 2000, 'freeParkingPot': True},
    }
    state = client.post('/api/game/reset', json=body).json()['data']['state']
    assert [p['name'] for p in state['players']] == ['Anna', 'Robo', 'Ben']
    assert [p['isAgent'] for p in state['players']] == [False, True, False]
    assert state['players'][0]['cash'] == 2000 and state['rules']['freeParkingPot']


@pytest.mark.parametrize(
    'body',
    [
        {'players': ['Anna', 'anna!']},
        {'players': ['Anna', 'Ben'], 'agent': 'Robo'},
        {'players': ['Anna', ' ']},
        {'players': ['Anna', 'Ben'], 'rules': {'startingCash': -1}},
    ],
)
def test_reset_rejects_bad_setup(client: TestClient, body: dict) -> None:
    before = store.state
    assert client.post('/api/game/reset', json=body).status_code == 400
    assert store.state == before  # nothing archived or replaced


def test_reset_with_players(client: TestClient) -> None:
    body = {'players': ['Julius', 'Anna', 'Agent']}
    state = client.post('/api/game/reset', json=body).json()['data']['state']
    assert [p['id'] for p in state['players']] == ['julius', 'anna', 'agent']
    assert state['players'][2]['isAgent'] and state['currentPlayer'] == 'julius'


def test_speaker_lines_group_diarized_words() -> None:
    words = [
        {'text': 'Ja', 'type': 'word', 'speaker_id': 'speaker_0'},
        {'text': ' ', 'type': 'spacing', 'speaker_id': 'speaker_0'},
        {'text': 'klar', 'type': 'word', 'speaker_id': 'speaker_0'},
        {'text': '(lacht)', 'type': 'audio_event', 'speaker_id': 'speaker_1'},
        {'text': ' ', 'type': 'spacing', 'speaker_id': 'speaker_1'},
        {'text': 'Nie!', 'type': 'word', 'speaker_id': 'speaker_1'},
    ]
    assert speaker_lines(words) == [('Sprecher 1', 'Ja klar'), ('Sprecher 2', 'Nie!')]


async def test_anthropic_loop_answers_every_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Two parallel calls, the first rejected: both get a result, then the retry."""
    from anthropic.types import Message

    from app import llm
    from app.llm_parser import propose

    rounds = [
        [
            ('dice_rolled', {'player': 'alice', 'dice': [1, 2], 'readback': 'A'}),
            ('turn_ended', {'player': 'alice', 'readback': 'B'}),
        ],
        [('dice_rolled', {'player': 'bob', 'dice': [2, 2], 'readback': 'Bob 4'})],
    ]
    sent: list[dict] = []

    async def create(**kwargs):  # type: ignore[no-untyped-def]
        sent.append(kwargs)
        content = [
            {'type': 'tool_use', 'id': f't{len(sent)}{i}', 'name': name, 'input': data}
            for i, (name, data) in enumerate(rounds.pop(0))
        ]
        return Message.construct(
            id='m',
            model='claude-test',
            role='assistant',
            type='message',
            stop_reason='tool_use',
            content=content,
            usage={'input_tokens': 10, 'output_tokens': 5},
        )

    class Fake:
        class messages:  # noqa: N801
            pass

    Fake.messages.create = staticmethod(create)  # type: ignore[attr-defined]
    monkeypatch.setattr(llm, 'anthropic_client', lambda: Fake)

    assert store.state is not None
    proposal, usage = await propose('Bob hat Pasch vier', store.state)
    assert proposal.problem is None and proposal.readback == 'Bob 4'
    assert (
        usage.attempts == 2 and not sent[0]['tool_choice']['disable_parallel_tool_use']
    )
    results = sent[1]['messages'][-1]['content']
    assert [r['tool_use_id'] for r in results] == ['t10', 't11']
    assert results[0]['is_error'] and results[1]['content'] == NOT_CHECKED
