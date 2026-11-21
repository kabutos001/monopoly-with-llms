"""Fable decides in static mode: when it is asked, how its actions apply."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.decide import TOOLS, decision, to_events
from app.game.events import (
    BidPlaced,
    BuyDeclined,
    DiceRolled,
    PropertyBought,
    TradeAccepted,
    TradeProposed,
    TradeSide,
    TurnEnded,
)
from app.game.reducer import IllegalEvent, apply
from app.game_store import LogEntry, store

from .test_game import START, cash, run, started


@pytest.fixture(autouse=True)
def debug_game(client: TestClient) -> Iterator[None]:
    client.post('/api/game/reset', json={'debug': True})
    yield
    client.post('/api/game/reset')


def entries(*events) -> list[LogEntry]:  # type: ignore[no-untyped-def]
    return [LogEntry(event=e, turn=1, changes=[]) for e in (START, *events)]


def test_auction_bids_and_close() -> None:
    state = run(
        started(),
        DiceRolled(source='human', player='alice', dice=(1, 2)),
        BuyDeclined(source='human', square=3),
        BidPlaced(source='human', player='bob', amount=40),
    )
    with pytest.raises(IllegalEvent, match='beat 40'):
        apply(state, BidPlaced(source='fable', player='fable', amount=40))
    state = apply(state, BidPlaced(source='fable', player='fable', amount=45))
    with pytest.raises(IllegalEvent, match='went to Fable'):
        apply(state, PropertyBought(source='human', player='bob', square=3, price=40))
    with pytest.raises(IllegalEvent, match='highest bidder'):
        apply(state, BuyDeclined(source='human', square=3))
    state = apply(state, PropertyBought(source='human', player='fable', square=3))
    assert state.properties[3].owner == 'fable' and cash(state)['fable'] == 1455


def test_trade_offer_needs_fable_itself() -> None:
    state = run(
        started(),
        DiceRolled(source='human', player='alice', dice=(1, 2)),
        PropertyBought(source='human', player='alice', square=3),
    )
    offer = TradeProposed(
        source='haiku',
        player='alice',
        partner='fable',
        gives=TradeSide(squares=[3]),
        gets=TradeSide(cash=100),
    )
    state = apply(state, offer)
    assert decision(state, entries(offer)) is not None
    with pytest.raises(IllegalEvent, match='Only Fable'):
        apply(state, TradeAccepted(source='haiku', player='fable'))
    state = apply(state, TradeAccepted(source='fable', player='fable'))
    assert state.offer is None and state.properties[3].owner == 'fable'


def fable_on_chausseestrasse():  # type: ignore[no-untyped-def]
    events = [
        DiceRolled(source='human', player='alice', dice=(1, 2)),
        PropertyBought(source='human', player='alice', square=3),
        TurnEnded(source='human', player='alice'),
        DiceRolled(source='human', player='bob', dice=(2, 3)),
        PropertyBought(source='human', player='bob', square=5),
        TurnEnded(source='human', player='bob'),
        DiceRolled(source='human', player='fable', dice=(2, 4)),
    ]
    return run(started(), *events), entries(*events)


def test_fable_buys_and_the_app_ends_its_turn() -> None:
    state, log = fable_on_chausseestrasse()
    ask = decision(state, log)
    assert ask is not None and 'Chausseestraße' in ask
    reply = {'speech': 'Kaufe!', 'actions': [{'type': 'property_bought', 'square': 6}]}
    events = to_events(reply, state)
    assert [e.type for e in events] == [
        'property_bought',
        'turn_ended',
        'fable_replied',
    ]
    assert events[1].source == 'app'
    after = run(state, *events)
    assert after.properties[6].owner == 'fable' and after.current_player == 'alice'
    assert decision(after, [*log, *entries(*events)[1:]]) is None


def test_bad_action_is_rejected() -> None:
    state, _ = fable_on_chausseestrasse()
    with pytest.raises(IllegalEvent, match='Action 1'):
        to_events(
            {'speech': '', 'actions': [{'type': 'houses_built', 'squares': [6]}]}, state
        )


def test_tool_schema_has_trade_side() -> None:
    assert 'TradeSide' in TOOLS[0]['input_schema']['$defs']


def test_undo_to_event(client: TestClient) -> None:
    count = len(store.entries)
    response = client.post('/api/game/undo', json={'eventId': 5})
    assert response.status_code == 200
    assert len(response.json()['data']['removed']) == count - 4
    assert len(store.entries) == 4
    assert client.post('/api/game/undo', json={'eventId': 1}).status_code == 409
