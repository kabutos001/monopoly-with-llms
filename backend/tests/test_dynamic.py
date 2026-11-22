"""Dynamic mode: Agent's updates are applied as given, the checker only audits.

No network calls: Agent's tool input is fed in directly.
"""

from __future__ import annotations

import json
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.agent import TOOLS, context, to_event
from app.game.events import StateUpdated
from app.game.reducer import IllegalEvent, apply
from app.game_store import GameStore, store
from app.routers.game import invariant_problems


@pytest.fixture(autouse=True)
def dynamic_game(client: TestClient) -> Iterator[None]:
    client.post('/api/game/reset', json={'debug': True})
    assert client.post('/api/game/mode', json={'mode': 'dynamic'}).status_code == 201
    yield
    client.post('/api/game/reset')


BOB_UPDATE = {
    'say': 'Bob würfelt drei und kauft die Seestraße.',
    'steps': [
        {'text': 'Bob würfelt 1 und 2', 'kind': 'inferred'},
        {'text': 'Bob kauft die Seestraße', 'kind': 'said'},
    ],
    'changes': [
        {'target': 'bob', 'field': 'position', 'value': 11},
        {'target': 'bob', 'field': 'cash', 'value': 1260},
        {'target': 'square:11', 'field': 'owner', 'value': 'bob'},
        {'target': 'game', 'field': 'phase', 'value': 'post-move'},
        {'target': 'game', 'field': 'lastRoll', 'value': [1, 2]},
    ],
    'awaitsAnswer': False,
    'notes': 'Bob sammelt Pink.',
}


def state():  # type: ignore[no-untyped-def]
    assert store.state is not None
    return store.state


def test_update_applies_as_given_and_replays() -> None:
    event = to_event('Bob hat drei und kauft', BOB_UPDATE, state())
    [entry] = store.append([event])
    after = state()
    bob = after.players[1]
    assert (bob.position, bob.cash) == (11, 1260)
    assert after.properties[11].owner == 'bob' and after.phase == 'post-move'
    assert after.last_roll == (1, 2) and after.agent_notes == 'Bob sammelt Pink.'
    assert after.bank.balance == -sum(p.cash for p in after.players)
    assert {'target': 'bob', 'field': 'cash', 'before': 1400, 'after': 1260} in [
        c.model_dump() for c in entry.changes
    ]
    assert GameStore(store.saves_dir).state == after  # replay from disk


def test_wrong_numbers_are_trusted_but_audited() -> None:
    update = {
        'say': 'Hotel!',
        'changes': [{'target': 'square:3', 'field': 'houses', 'value': 5}],
    }
    store.append([to_event('Alice baut ein Hotel', update, state())])
    assert state().properties[3].houses == 5  # applied, although it breaks the rules
    assert 'Hotel stock' in str(invariant_problems(state()))


def test_shape_errors_are_rejected() -> None:
    bad = [
        {'target': 'carol', 'field': 'cash', 'value': 1},
        {'target': 'bob', 'field': 'name', 'value': 'Robert'},
        {'target': 'game', 'field': 'phase', 'value': 'moving'},
        {'target': 'bob', 'field': 'cash', 'value': 'lots'},
        {'target': 'square:13', 'field': 'houses', 'value': 1},
    ]
    for change in bad:
        with pytest.raises(IllegalEvent):
            to_event('x', {'say': '', 'changes': [change]}, state())


def test_square_returns_to_bank() -> None:
    update = {
        'say': 'Alice gibt die Turmstraße zurück.',
        'changes': [{'target': 'square:3', 'field': 'owner', 'value': None}],
    }
    store.append([to_event('x', update, state())])
    assert 3 not in state().properties


def test_modes_keep_their_own_inputs(client: TestClient) -> None:
    roll = {'type': 'dice_rolled', 'source': 'human', 'player': 'bob', 'dice': [1, 2]}
    assert client.post('/api/game/events', json=[roll]).status_code == 409
    assert client.post('/api/game/proposals', json={'text': 'x'}).status_code == 409
    client.post('/api/game/mode', json={'mode': 'static'})
    with pytest.raises(IllegalEvent):
        apply(state(), StateUpdated(source='agent', transcript='x'))


def test_switch_to_static_audits_the_books(client: TestClient) -> None:
    update = {'say': '', 'changes': [{'target': 'bob', 'field': 'cash', 'value': 9}]}
    store.append([to_event('x', update, state())])
    assert client.post('/api/game/mode', json={'mode': 'static'}).status_code == 201

    client.post('/api/game/mode', json={'mode': 'dynamic'})
    hotel = {
        'say': '',
        'changes': [{'target': 'square:3', 'field': 'houses', 'value': 5}],
    }
    store.append([to_event('x', hotel, state())])
    response = client.post('/api/game/mode', json={'mode': 'static'})
    assert response.status_code == 409 and 'Hotel stock' in response.json()['message']
    assert state().mode == 'dynamic'


def test_undo_and_metrics(client: TestClient) -> None:
    store.append([to_event('Bob hat drei und kauft', BOB_UPDATE, state())])
    assert client.post('/api/game/undo').status_code == 200
    assert 11 not in state().properties
    [metric] = client.get('/api/game/metrics').json()['data']
    assert metric['kind'] == 'undo' and metric['transcript'] == 'Bob hat drei und kauft'


def test_prompt_parts() -> None:
    json.dumps(TOOLS[0].schema)
    store.append([to_event('Bob hat drei und kauft', BOB_UPDATE, state())])
    text = context('Agent hat acht', state(), store.entries, store.banter)
    assert '«Bob hat drei und kauft» → Bob würfelt 1 und 2; Bob kauft' in text
    assert text.endswith('Phrase: «Agent hat acht»')


async def test_openai_retries_a_bad_update(monkeypatch: pytest.MonkeyPatch) -> None:
    from openai.types.responses import Response

    from app import llm
    from app.agent import update
    from app.config import settings

    bad = {'say': '', 'changes': [{'target': 'bob', 'field': 'name', 'value': 'X'}]}
    replies = [bad, BOB_UPDATE]
    sent: list[dict] = []

    async def create(**kwargs):  # type: ignore[no-untyped-def]
        sent.append(kwargs)
        call = {
            'type': 'function_call',
            'call_id': f'call_{len(sent)}',
            'name': 'update_game',
            'arguments': json.dumps(replies.pop(0)),
        }
        return Response.construct(
            id=f'resp_{len(sent)}',
            model='gpt-test',
            status='completed',
            output=[call],
            usage={
                'input_tokens': 100,
                'output_tokens': 10,
                'total_tokens': 110,
                'input_tokens_details': {'cached_tokens': 60},
                'output_tokens_details': {'reasoning_tokens': 0},
            },
        )

    class Fake:
        class responses:  # noqa: N801
            pass

    Fake.responses.create = staticmethod(create)  # type: ignore[attr-defined]
    monkeypatch.setattr(llm, 'openai_client', lambda: Fake)
    monkeypatch.setattr(settings, 'agent_model', 'openai:gpt-test')

    event, usage = await update('Bob kauft', state(), [], [])
    assert event.summary == BOB_UPDATE['say']
    assert (usage.attempts, usage.input_tokens, usage.cache_read_tokens) == (2, 80, 120)
    assert sent[0]['model'] == 'gpt-test'
    [retry] = sent[1]['input']
    assert sent[1]['previous_response_id'] == 'resp_1'
    assert retry['type'] == 'function_call_output' and retry['call_id'] == 'call_1'
