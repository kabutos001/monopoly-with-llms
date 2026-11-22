"""Game core: content loads, the reducer does the maths, the checker vetoes nonsense."""

from __future__ import annotations

import pytest

from app.game.checker import InvariantViolation
from app.game.content import CARDS, SQUARES
from app.game.events import (
    EVENT_ADAPTER,
    BuyDeclined,
    CardDrawn,
    DiceRolled,
    GameStarted,
    HousesBuilt,
    NewPlayer,
    PlayerBankrupt,
    PropertyBought,
    PropertyMortgaged,
    TradeCompleted,
    TradeSide,
    TurnEnded,
)
from app.game.reducer import IllegalEvent, apply, apply_with_changes, replay
from app.game.state import GameState, PropertyState

START = GameStarted(
    source='human',
    players=[
        NewPlayer(id='alice', name='Alice'),
        NewPlayer(id='bob', name='Bob'),
        NewPlayer(id='agent', name='Agent', is_agent=True),
    ],
)


def started() -> GameState:
    state = apply(None, START)
    return state


def run(state: GameState, *events) -> GameState:  # type: ignore[no-untyped-def]
    for event in events:
        state = apply(state, event)
    return state


def cash(state: GameState) -> dict[str, int]:
    return {p.id: p.cash for p in state.players}


def test_content_loads() -> None:
    kinds = [s.kind for s in SQUARES]
    assert kinds.count('street') == 22
    assert kinds.count('station') == 4
    assert kinds.count('utility') == 2
    assert SQUARES[39].name == 'Schlossallee' and SQUARES[39].price == 400
    assert all(len(s.rent) == 6 for s in SQUARES if s.kind == 'street')
    assert all(
        c.effect.square is not None
        for c in CARDS.values()
        if c.effect.kind == 'move_to'
    )


def test_buy_then_rent_with_changes() -> None:
    state = run(
        started(),
        DiceRolled(source='parser', player='alice', dice=(1, 2)),  # → Turmstraße
        PropertyBought(source='parser', player='alice', square=3),
        TurnEnded(source='human', player='alice'),
    )
    assert cash(state)['alice'] == 1440
    assert state.current_player == 'bob' and state.turn == 2

    state, changes = apply_with_changes(
        state, DiceRolled(source='parser', player='bob', dice=(2, 1))
    )
    assert cash(state) == {'alice': 1444, 'bob': 1496, 'agent': 1500}
    assert [(c.target, c.field, c.before, c.after) for c in changes] == [
        ('alice', 'cash', 1440, 1444),
        ('bob', 'cash', 1500, 1496),
        ('bob', 'position', 0, 3),
    ]


def test_go_salary_tax_and_card() -> None:
    state = started()
    state.players[0].position = 38
    state = run(state, DiceRolled(source='parser', player='alice', dice=(1, 3)))  # → 2
    assert cash(state)['alice'] == 1700  # passed Los
    state.players[0].position = 7  # Ereignisfeld
    state = run(state, CardDrawn(source='parser', player='alice', card='ch-back-3'))
    assert (
        state.players[0].position == 4 and cash(state)['alice'] == 1500
    )  # Einkommensteuer


def test_three_doubles_send_to_jail() -> None:
    state = run(
        started(),
        DiceRolled(source='parser', player='alice', dice=(2, 2)),  # → Einkommensteuer
        DiceRolled(
            source='parser', player='alice', dice=(3, 3)
        ),  # → Gefängnis, visiting
        DiceRolled(source='parser', player='alice', dice=(1, 1)),  # third doubles
    )
    alice = state.players[0]
    assert alice.in_jail and alice.position == 10 and state.phase == 'post-move'


def test_declined_buy_becomes_auction() -> None:
    state = run(
        started(),
        DiceRolled(source='parser', player='alice', dice=(1, 2)),
        BuyDeclined(source='parser', square=3),
        PropertyBought(source='parser', player='bob', square=3, price=40),
    )
    assert state.properties[3].owner == 'bob' and cash(state)['bob'] == 1460


def test_building_rules_are_enforced() -> None:
    state = started()
    state.properties[1] = PropertyState(owner='alice')
    with pytest.raises(InvariantViolation, match='whole group'):
        apply(state, HousesBuilt(source='parser', player='alice', squares=[1]))

    state.properties[3] = PropertyState(owner='alice')
    with pytest.raises(InvariantViolation, match='Uneven'):
        apply(state, HousesBuilt(source='parser', player='alice', squares=[1, 1]))

    state = apply(state, HousesBuilt(source='parser', player='alice', squares=[1, 3]))
    assert state.bank.houses == 30 and cash(state)['alice'] == 1400
    with pytest.raises(InvariantViolation, match='mortgaged'):
        apply(state, PropertyMortgaged(source='parser', player='alice', square=3))


def test_illegal_events_are_rejected() -> None:
    state = started()
    with pytest.raises(IllegalEvent, match="not Bob's turn"):
        apply(state, DiceRolled(source='parser', player='bob', dice=(1, 2)))
    with pytest.raises(IllegalEvent, match='still has to roll'):
        apply(state, TurnEnded(source='human', player='alice'))
    with pytest.raises(IllegalEvent, match='not up for sale'):
        apply(state, PropertyBought(source='agent', player='alice', square=39))


def test_bankruptcy_hands_assets_to_creditor() -> None:
    state = started()
    state.properties[37] = PropertyState(owner='bob')
    state.properties[39] = PropertyState(owner='bob')
    state.properties[1] = PropertyState(owner='alice')
    state.players[0].cash = 60  # Alice is poor; the bank holds the rest
    state.bank.balance += 1440
    state.players[0].position = 35

    state = run(state, DiceRolled(source='parser', player='alice', dice=(1, 3)))  # → 39
    assert cash(state)['alice'] == -40  # 2 × 50 rent for the full dark-blue group
    with pytest.raises(IllegalEvent, match='in debt'):
        apply(state, TurnEnded(source='human', player='alice'))

    state = run(state, PlayerBankrupt(source='human', player='alice', creditor='bob'))
    alice, bob = state.players[0], state.players[1]
    assert alice.bankrupt and alice.cash == 0
    assert bob.cash == 1560  # gains exactly Alice's former 60 €
    assert state.properties[1].owner == 'bob'
    assert state.current_player == 'bob'


def test_running_totals_and_places() -> None:
    state = run(
        started(),
        DiceRolled(source='parser', player='alice', dice=(1, 2)),  # → 3 Turmstraße
        PropertyBought(source='parser', player='alice', square=3),
        TurnEnded(source='human', player='alice'),
        DiceRolled(source='parser', player='bob', dice=(1, 3)),  # → 4 tax, 200 €
    )
    alice, bob = state.players[0], state.players[1]
    assert (alice.paid_to_bank, bob.paid_to_bank) == (60, 200)
    assert bob.paid_to_pot == 0

    state = run(state, PlayerBankrupt(source='human', player='bob'))
    assert [p.place for p in state.players] == [None, 3, None]
    assert state.players[1].paid_to_bank == 200  # leftover cash is no expense
    state = run(state, PlayerBankrupt(source='human', player='agent'))
    assert [p.place for p in state.players] == [1, 3, 2]


def test_trade_and_replay_round_trip() -> None:
    events = [
        START,
        DiceRolled(source='parser', player='alice', dice=(1, 2)),
        PropertyBought(source='parser', player='alice', square=3),
        TradeCompleted(
            source='human',
            player_a='alice',
            player_b='bob',
            a_gives=TradeSide(squares=[3]),
            b_gives=TradeSide(cash=120),
        ),
    ]
    log = [EVENT_ADAPTER.dump_json(e) for e in events]
    assert b'"playerA":"alice"' in log[3]  # camelCase on disk
    state = replay(EVENT_ADAPTER.validate_json(line) for line in log)
    assert state is not None
    assert state.properties[3].owner == 'bob'
    assert cash(state) == {'alice': 1560, 'bob': 1380, 'agent': 1500}
