"""Game API, disk persistence and Haiku tool glue. No network calls.

Runs against a temporary saves folder (see conftest): each test starts the debug game.
"""

from __future__ import annotations

import json
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.game.reducer import replay
from app.game_store import GameStore, store
from app.haiku import (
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

    reloaded = GameStore(store.path)
    assert reloaded.state == store.state

    assert client.post('/api/game/undo').status_code == 200
    assert GameStore(store.path).state is not None
    assert GameStore(store.path).state.players[1].cash == 1400  # type: ignore[union-attr]


def test_illegal_batch_is_409_and_applies_nothing(client: TestClient) -> None:
    count = len(store.entries)
    response = client.post(
        '/api/game/events',
        json=[bob_rolls(1, 3), {**bob_rolls(1, 3), 'player': 'alice'}],
    )
    assert response.status_code == 409
    assert "not Alice's turn" in response.json()['message']
    assert len(store.entries) == count and len(GameStore(store.path).entries) == count
    assert store.state is not None and store.state.phase == 'pre-roll'


def test_tools_hide_app_fields() -> None:
    names = [tool['name'] for tool in TOOLS]
    assert len(names) == len(set(names)) and REJECT_TOOL in names
    for tool in TOOLS:
        schema = tool['input_schema']
        assert not APP_FIELDS & set(schema['properties'])  # type: ignore[index]
    json.dumps(TOOLS)  # must be serialisable for the API


def test_tool_calls_become_checked_proposal() -> None:
    state = store.state
    assert state is not None
    roll = {'player': 'bob', 'dice': [2, 2], 'readback': 'Bob: Pasch, 4'}
    ok, results, retry = to_proposal([('dice_rolled', roll)], state)
    assert ok.problem is None and results == [OK] and not retry
    assert ok.events[0].summary == 'Bob: Pasch, 4' and ok.events[0].source == 'haiku'
    # 8 → 12 Elektrizitätswerk, Alice's only utility: 4 × 4 rent
    assert any(c.target == 'alice' and c.after == 1306 for c in ok.changes)

    # Bob rolled, so Alice can't roll yet: the reason goes back to Haiku for a retry.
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
    # Bob: 8 → 11 Seestraße, buys it; then Fable rolls, which ends Bob's turn.
    state = store.state
    assert state is not None
    calls = [
        ('dice_rolled', {'player': 'bob', 'dice': [1, 2], 'readback': 'Bob 3.'}),
        ('property_bought', {'player': 'bob', 'square': 11, 'readback': 'Kauft.'}),
        ('dice_rolled', {'player': 'fable', 'dice': [1, 3], 'readback': 'Fable 4.'}),
    ]
    proposal, results, _ = to_proposal(calls, state)
    assert proposal.problem is None and results == [OK] * 3
    types = [(e.type, e.source) for e in proposal.events]
    assert types == [
        ('dice_rolled', 'haiku'),
        ('property_bought', 'haiku'),
        ('turn_ended', 'app'),
        ('dice_rolled', 'haiku'),
    ]
    assert proposal.readback == 'Bob 3. Kauft. Zug von Bob endet. Fable 4.'

    events = [e.model_dump(mode='json') for e in proposal.events]
    response = client.post('/api/game/events', json=events)
    assert response.status_code == 201
    assert response.json()['data']['state']['currentPlayer'] == 'fable'


def test_implied_turn_end_respects_the_rules() -> None:
    state = store.state
    assert state is not None
    fable_rolls = ('dice_rolled', {'player': 'fable', 'dice': [1, 3]})
    # Bob lands on unowned Seestraße: the buy decision blocks his turn from ending.
    pending, _, _ = to_proposal(
        [('dice_rolled', {'player': 'bob', 'dice': [1, 2]}), fable_rolls], state
    )
    assert "Bob's turn can't end yet" in str(pending.problem)
    assert 'pending buy' in str(pending.problem)
    # Bob rolls a double: he must roll again.
    double, _, _ = to_proposal(
        [('dice_rolled', {'player': 'bob', 'dice': [2, 2]}), fable_rolls], state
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
        'fable': 'robo',
        'rules': {'startingCash': 2000, 'freeParkingPot': True},
    }
    state = client.post('/api/game/reset', json=body).json()['data']['state']
    assert [p['name'] for p in state['players']] == ['Anna', 'Robo', 'Ben']
    assert [p['isFable'] for p in state['players']] == [False, True, False]
    assert state['players'][0]['cash'] == 2000 and state['rules']['freeParkingPot']


@pytest.mark.parametrize(
    'body',
    [
        {'players': ['Anna', 'anna!']},
        {'players': ['Anna', 'Ben'], 'fable': 'Robo'},
        {'players': ['Anna', ' ']},
        {'players': ['Anna', 'Ben'], 'rules': {'startingCash': -1}},
    ],
)
def test_reset_rejects_bad_setup(client: TestClient, body: dict) -> None:
    before = store.state
    assert client.post('/api/game/reset', json=body).status_code == 400
    assert store.state == before  # nothing archived or replaced


def test_reset_with_players(client: TestClient) -> None:
    body = {'players': ['Julius', 'Anna', 'Fable']}
    state = client.post('/api/game/reset', json=body).json()['data']['state']
    assert [p['id'] for p in state['players']] == ['julius', 'anna', 'fable']
    assert state['players'][2]['isFable'] and state['currentPlayer'] == 'julius'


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
