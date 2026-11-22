"""Rebuilds the game state from the event log.

The reducer does the arithmetic (movement, rent, GO salary, building stock) and rejects
events that contradict the state with `IllegalEvent`. After every event the checker
verifies the invariants, so a reducer bug can't silently corrupt the state.
"""

from collections.abc import Iterable

from pydantic import ValidationError
from pydantic.alias_generators import to_camel, to_snake

from .checker import check_invariants
from .content import CARD_DECK, CARDS, GROUPS, JAIL, SQUARES, Card, Square
from .events import (
    AgentReplied,
    BidPlaced,
    BuyDeclined,
    CardDrawn,
    DiceRolled,
    GameEvent,
    GameStarted,
    HousesBuilt,
    HousesSold,
    JailCardUsed,
    JailFinePaid,
    ModeSwitched,
    Payment,
    PlayerBankrupt,
    PropertyBought,
    PropertyMortgaged,
    PropertyUnmortgaged,
    StateUpdated,
    TradeAccepted,
    TradeCompleted,
    TradeDeclined,
    TradeProposed,
    TurnEnded,
)
from .state import (
    BankState,
    EventChange,
    GameState,
    Pending,
    PlayerState,
    PropertyState,
    TradeOffer,
    TradeSide,
)

BANK = 'bank'
POT = 'pot'
GAME = 'game'
BUYABLE = ('street', 'station', 'utility')
# What Agent may set in dynamic mode, per target. bank.balance stays app-computed.
SETTABLE = {
    'player': (
        'cash',
        'position',
        'in_jail',
        'jail_turns',
        'jail_cards',
        'bankrupt',
        'paid_to_bank',
        'paid_to_pot',
    ),
    'square': ('owner', 'houses', 'mortgaged'),
    BANK: ('houses', 'hotels', 'free_parking_pot'),
    GAME: ('current_player', 'turn', 'phase', 'doubles_count', 'last_roll', 'pending'),
}
# Events allowed in dynamic mode; everything else is static-only.
DYNAMIC_EVENTS = (StateUpdated, ModeSwitched)


class IllegalEvent(ValueError):
    """The event contradicts the current state."""


def require(condition: bool, message: str) -> None:
    """Reject the event unless `condition` holds."""
    if not condition:
        raise IllegalEvent(message)


# --- lookups ---------------------------------------------------------------


def get_player(state: GameState, player_id: str) -> PlayerState:
    """An active (not bankrupt) player."""
    for player in state.players:
        if player.id == player_id:
            require(not player.bankrupt, f'{player.name} is bankrupt')
            return player
    raise IllegalEvent(f'Unknown player {player_id!r}')


def current_player(state: GameState, player_id: str) -> PlayerState:
    """The player whose turn it is, after checking it's `player_id`."""
    player = get_player(state, player_id)
    require(state.current_player == player.id, f"It's not {player.name}'s turn")
    return player


def owned_property(state: GameState, player: PlayerState, square: int) -> PropertyState:
    """A property `player` owns."""
    prop = state.properties.get(square)
    require(
        prop is not None and prop.owner == player.id,
        f"{player.name} doesn't own {SQUARES[square].name}",
    )
    assert prop is not None
    return prop


# --- money and movement ----------------------------------------------------


def transfer(
    state: GameState, payer: str, payee: str, amount: int, expense: bool = True
) -> None:
    """Move money between players, the bank and the Free Parking pot.

    Players may go negative here (rent, tax, cards): that's a debt they must clear
    before ending their turn. Voluntary spending checks affordability separately.
    An `expense` from a player to the bank or pot adds to the player's running totals.
    """
    if expense and payer not in (BANK, POT) and amount > 0:
        player = get_player(state, payer)
        if payee == BANK:
            player.paid_to_bank += amount
        elif payee == POT:
            player.paid_to_pot += amount
    for party, delta in ((payer, -amount), (payee, amount)):
        if party == BANK:
            state.bank.balance += delta
        elif party == POT:
            state.bank.free_parking_pot += delta
        else:
            get_player(state, party).cash += delta


def spend(state: GameState, player: PlayerState, payee: str, amount: int) -> None:
    """A voluntary payment, which the player must be able to afford."""
    require(player.cash >= amount, f"{player.name} can't afford {amount} €")
    transfer(state, player.id, payee, amount)


def fee_payee(state: GameState) -> str:
    """Taxes and fines go to the Free Parking pot if that house rule is on."""
    return POT if state.rules.free_parking_pot else BANK


def advance_to(state: GameState, player: PlayerState, target: int) -> None:
    """Move forward to `target`; passing or landing on Los pays the GO salary."""
    if target < player.position:
        double = target == 0 and state.rules.double_salary_on_go
        transfer(state, BANK, player.id, state.rules.go_salary * (2 if double else 1))
    player.position = target


def send_to_jail(state: GameState, player: PlayerState) -> None:
    """Straight to jail, no GO salary. Ends the player's rolling for this turn."""
    player.position = JAIL
    player.in_jail = True
    player.jail_turns = 0
    state.doubles_count = 0
    if state.current_player == player.id:
        state.phase = 'post-move'


def rent(state: GameState, square: Square, dice_total: int) -> int:
    """Rent due on an owned, unmortgaged square."""
    prop = state.properties[square.index]
    assert square.group is not None
    group = GROUPS[square.group]
    owned = sum(
        1 for i in group if (p := state.properties.get(i)) and p.owner == prop.owner
    )
    if square.kind == 'station':
        return square.rent[owned - 1]
    if square.kind == 'utility':
        return dice_total * square.rent[owned - 1]
    if prop.houses:
        return square.rent[prop.houses]
    return square.rent[0] * (2 if owned == len(group) else 1)


def land(state: GameState, player: PlayerState) -> None:
    """Apply the effect of the square the player is on."""
    square = SQUARES[player.position]
    if square.kind in BUYABLE:
        prop = state.properties.get(square.index)
        if prop is None:
            state.pending = Pending(kind='buy', square=square.index, player=player.id)
        elif prop.owner != player.id and not prop.mortgaged:
            dice_total = sum(state.last_roll) if state.last_roll else 0
            transfer(state, player.id, prop.owner, rent(state, square, dice_total))
    elif square.kind == 'tax':
        transfer(state, player.id, fee_payee(state), square.amount or 0)
    elif square.kind == 'go_to_jail':
        send_to_jail(state, player)
    elif square.kind == 'free_parking' and state.rules.free_parking_pot:
        transfer(state, POT, player.id, state.bank.free_parking_pot)


def apply_card(state: GameState, player: PlayerState, card: Card) -> None:
    """Apply a card's effect."""
    effect = card.effect
    others = [p for p in state.players if p.id != player.id and not p.bankrupt]
    match effect.kind:
        case 'money':
            if effect.amount >= 0:
                transfer(state, BANK, player.id, effect.amount)
            else:
                transfer(state, player.id, fee_payee(state), -effect.amount)
        case 'move_to':
            assert effect.square is not None
            advance_to(state, player, effect.square)
            land(state, player)
        case 'move_by':
            player.position = (player.position + effect.steps) % 40
            land(state, player)
        case 'go_to_jail':
            send_to_jail(state, player)
        case 'jail_card':
            player.jail_cards += 1
        case 'each_player':
            for other in others:
                transfer(state, other.id, player.id, effect.amount)
        case 'repairs':
            mine = [p for p in state.properties.values() if p.owner == player.id]
            houses = sum(p.houses for p in mine if p.houses < 5)
            hotels = sum(1 for p in mine if p.houses == 5)
            cost = houses * effect.per_house + hotels * effect.per_hotel
            transfer(state, player.id, fee_payee(state), cost)


def assign_places(state: GameState) -> None:
    """Players out get the place they finished in; the last one standing gets 1st.

    Players out in the same event share a place.
    """
    active = [p for p in state.players if not p.bankrupt]
    for player in state.players:
        if player.bankrupt:
            player.place = player.place or len(active) + 1
        else:
            player.place = 1 if len(active) == 1 else None


def next_turn(state: GameState) -> None:
    """Hand the turn to the next player who isn't bankrupt."""
    ids = [p.id for p in state.players]
    index = ids.index(state.current_player)
    for step in range(1, len(ids) + 1):
        candidate = state.players[(index + step) % len(ids)]
        if not candidate.bankrupt:
            state.current_player = candidate.id
            break
    state.turn += 1
    state.phase = 'pre-roll'
    state.doubles_count = 0
    state.last_roll = None


# --- event handlers --------------------------------------------------------


def start_game(event: GameStarted) -> GameState:
    """Initial state: everyone gets the starting cash from the bank."""
    ids = [p.id for p in event.players]
    require(len(set(ids)) == len(ids), 'Player ids must be unique')
    require(BANK not in ids and POT not in ids, "'bank' and 'pot' are reserved ids")
    rules = event.rules
    state = GameState(
        rules=rules,
        players=[PlayerState(**p.model_dump()) for p in event.players],
        bank=BankState(houses=rules.bank_houses, hotels=rules.bank_hotels),
        current_player=ids[0],
    )
    for player_id in ids:
        transfer(state, BANK, player_id, rules.starting_cash)
    return state


def roll(state: GameState, event: DiceRolled) -> None:
    """Move the current player and apply the landing square."""
    player = current_player(state, event.player)
    require(state.phase == 'pre-roll', f'{player.name} has already rolled')
    require(state.pending is None, 'Resolve the pending buy or auction first')

    total = sum(event.dice)
    doubles = event.dice[0] == event.dice[1]
    state.last_roll = event.dice
    state.phase = 'post-move'

    if player.in_jail:
        if doubles:
            player.in_jail = False
        else:
            player.jail_turns += 1
            if player.jail_turns < state.rules.max_jail_turns:
                return
            # Last allowed attempt failed: pay the fine and move.
            transfer(state, player.id, fee_payee(state), state.rules.jail_fine)
            player.in_jail = False
        player.jail_turns = 0
        advance_to(state, player, (player.position + total) % 40)
        land(state, player)
        return  # no extra roll after leaving jail

    if doubles:
        state.doubles_count += 1
        if state.doubles_count == 3:
            send_to_jail(state, player)
            return

    advance_to(state, player, (player.position + total) % 40)
    land(state, player)
    if doubles and not player.in_jail:
        state.phase = 'pre-roll'


def draw_card(state: GameState, event: CardDrawn) -> None:
    """Apply a drawn card. The player must be on a matching square."""
    player = get_player(state, event.player)
    card = CARDS.get(event.card)
    require(card is not None, f'Unknown card {event.card!r}')
    assert card is not None
    deck = CARD_DECK[card.id]
    require(
        SQUARES[player.position].kind == deck,
        f'{player.name} is not on a {deck} square',
    )
    apply_card(state, player, card)


def buy(state: GameState, event: PropertyBought) -> None:
    """Buy after landing (list price) or after winning an auction (bid price)."""
    player = get_player(state, event.player)
    square = SQUARES[event.square]
    pending = state.pending
    require(
        pending is not None and pending.square == event.square,
        f'{square.name} is not up for sale',
    )
    assert pending is not None and square.price is not None
    if pending.kind == 'buy':
        require(
            pending.player == player.id,
            f'{square.name} is not offered to {player.name}',
        )
        require(
            event.price in (None, square.price),
            'List price purchases pay the list price',
        )
        price = square.price
    elif pending.bidder:
        require(
            player.id == pending.bidder and event.price in (None, pending.bid),
            f'The auction went to {get_player(state, pending.bidder).name} '
            f'for {pending.bid} €',
        )
        price = pending.bid
    else:
        require(event.price is not None, 'Auction purchases need the winning bid')
        assert event.price is not None
        price = event.price
    spend(state, player, BANK, price)
    state.properties[event.square] = PropertyState(owner=player.id)
    state.pending = None


def decline(state: GameState, event: BuyDeclined) -> None:
    """Skip buying at list price (auction if enabled), or close an auction unsold."""
    pending = state.pending
    require(
        pending is not None and pending.square == event.square,
        f'{SQUARES[event.square].name} is not up for sale',
    )
    assert pending is not None
    require(
        pending.bidder is None,
        f'{pending.bid} € was bid: sell to the highest bidder',
    )
    if pending.kind == 'buy' and state.rules.auctions:
        state.pending = Pending(kind='auction', square=event.square)
    else:
        state.pending = None


def place_bid(state: GameState, event: BidPlaced) -> None:
    """Raise the auction's highest bid."""
    player = get_player(state, event.player)
    pending = state.pending
    require(pending is not None and pending.kind == 'auction', 'No auction is running')
    assert pending is not None
    require(event.amount > pending.bid, f'Bids must beat {pending.bid} €')
    require(player.cash >= event.amount, f"{player.name} can't afford {event.amount} €")
    pending.bid, pending.bidder = event.amount, player.id


def build(state: GameState, event: HousesBuilt) -> None:
    """Build step by step. Group ownership and even building are checker invariants."""
    player = get_player(state, event.player)
    for index in event.squares:
        square = SQUARES[index]
        prop = owned_property(state, player, index)
        require(square.kind == 'street', f'Cannot build on {square.name}')
        require(prop.houses < 5, f'{square.name} already has a hotel')
        if prop.houses == 4:
            require(state.bank.hotels > 0, 'The bank has no hotels left')
            state.bank.hotels -= 1
            state.bank.houses += 4
        else:
            require(state.bank.houses > 0, 'The bank has no houses left')
            state.bank.houses -= 1
        prop.houses += 1
        spend(state, player, BANK, square.house_cost or 0)


def sell(state: GameState, event: HousesSold) -> None:
    """Sell buildings back to the bank at half the building cost."""
    player = get_player(state, event.player)
    for index in event.squares:
        square = SQUARES[index]
        prop = owned_property(state, player, index)
        require(prop.houses > 0, f'{square.name} has no buildings')
        if prop.houses == 5:
            require(
                state.bank.houses >= 4, 'The bank lacks 4 houses to break up the hotel'
            )
            state.bank.houses -= 4
            state.bank.hotels += 1
        else:
            state.bank.houses += 1
        prop.houses -= 1
        transfer(state, BANK, player.id, (square.house_cost or 0) // 2)


def mortgage(state: GameState, event: PropertyMortgaged) -> None:
    """Mortgage a property. No buildings in the group is a checker invariant."""
    player = get_player(state, event.player)
    prop = owned_property(state, player, event.square)
    require(not prop.mortgaged, f'{SQUARES[event.square].name} is already mortgaged')
    prop.mortgaged = True
    transfer(state, BANK, player.id, SQUARES[event.square].mortgage or 0)


def unmortgage(state: GameState, event: PropertyUnmortgaged) -> None:
    """Pay off a mortgage plus 10 % interest, rounded up."""
    player = get_player(state, event.player)
    prop = owned_property(state, player, event.square)
    require(prop.mortgaged, f'{SQUARES[event.square].name} is not mortgaged')
    value = SQUARES[event.square].mortgage or 0
    spend(state, player, BANK, value + -(-value // 10))
    prop.mortgaged = False


def check_trade(
    state: GameState,
    a: PlayerState,
    b: PlayerState,
    a_gives: TradeSide,
    b_gives: TradeSide,
) -> None:
    """Both parties hold what they give."""
    require(a.id != b.id, 'A player cannot trade with themselves')
    for giver, side in ((a, a_gives), (b, b_gives)):
        require(giver.cash >= side.cash, f"{giver.name} can't afford {side.cash} €")
        require(giver.jail_cards >= side.jail_cards, f'{giver.name} lacks jail cards')
        for index in side.squares:
            owned_property(state, giver, index)


def swap(
    state: GameState,
    a: PlayerState,
    b: PlayerState,
    a_gives: TradeSide,
    b_gives: TradeSide,
) -> None:
    """Swap cash, properties and jail cards. Traded groups must have no buildings."""
    check_trade(state, a, b, a_gives, b_gives)
    # ponytail: mortgaged properties change hands without the 10 % transfer interest.
    for giver, taker, side in ((a, b, a_gives), (b, a, b_gives)):
        transfer(state, giver.id, taker.id, side.cash)
        giver.jail_cards -= side.jail_cards
        taker.jail_cards += side.jail_cards
        for index in side.squares:
            state.properties[index].owner = taker.id


def agent_decides(player: PlayerState, event: TradeProposed | TradeAccepted) -> None:
    """Agent never trades without saying so itself (design decision 10)."""
    require(
        not player.is_agent or event.source == 'agent',
        f'Only {player.name} can make or accept its trade offers',
    )


def trade(state: GameState, event: TradeCompleted) -> None:
    """A direct trade between two humans."""
    a = get_player(state, event.player_a)
    b = get_player(state, event.player_b)
    require(
        not (a.is_agent or b.is_agent),
        'Trades with Agent go through an offer and its answer',
    )
    swap(state, a, b, event.a_gives, event.b_gives)


def propose_trade(state: GameState, event: TradeProposed) -> None:
    """Open an offer, replacing any open one (a counteroffer)."""
    player = get_player(state, event.player)
    partner = get_player(state, event.partner)
    agent_decides(player, event)
    check_trade(state, player, partner, event.gives, event.gets)
    state.offer = TradeOffer(
        player=player.id, partner=partner.id, gives=event.gives, gets=event.gets
    )


def accept_trade(state: GameState, event: TradeAccepted) -> None:
    """The partner accepts: the trade happens if both still hold what they give."""
    offer = state.offer
    require(offer is not None, 'No trade offer is open')
    assert offer is not None
    player = get_player(state, event.player)
    require(player.id == offer.partner, f'The offer is not addressed to {player.name}')
    agent_decides(player, event)
    swap(state, get_player(state, offer.player), player, offer.gives, offer.gets)
    state.offer = None


def decline_trade(state: GameState, event: TradeDeclined) -> None:
    """Either side closes the open offer."""
    offer = state.offer
    require(offer is not None, 'No trade offer is open')
    assert offer is not None
    player = get_player(state, event.player)
    require(
        player.id in (offer.player, offer.partner),
        f'{player.name} is not part of the open offer',
    )
    state.offer = None


def pay_fine(state: GameState, event: JailFinePaid) -> None:
    """Pay to leave jail."""
    player = get_player(state, event.player)
    require(player.in_jail, f'{player.name} is not in jail')
    spend(state, player, fee_payee(state), state.rules.jail_fine)
    player.in_jail = False
    player.jail_turns = 0


def use_jail_card(state: GameState, event: JailCardUsed) -> None:
    """Use a Get Out of Jail Free card."""
    player = get_player(state, event.player)
    require(player.in_jail, f'{player.name} is not in jail')
    require(player.jail_cards > 0, f'{player.name} has no jail card')
    player.jail_cards -= 1
    player.in_jail = False
    player.jail_turns = 0


def pay(state: GameState, event: Payment) -> None:
    """A manual transfer. Parties must exist; anything else is the table's call."""
    for party in (event.payer, event.payee):
        if party not in (BANK, POT):
            get_player(state, party)
    transfer(state, event.payer, event.payee, event.amount)


def bankrupt(state: GameState, event: PlayerBankrupt) -> None:
    """Liquidate buildings, then hand everything to the creditor (or the bank)."""
    player = get_player(state, event.player)
    creditor = get_player(state, event.creditor) if event.creditor else None
    require(creditor is None or creditor.id != player.id, 'Cannot owe yourself')

    for index, prop in list(state.properties.items()):
        if prop.owner != player.id:
            continue
        if prop.houses == 5:
            state.bank.hotels += 1
        else:
            state.bank.houses += prop.houses
        refund = prop.houses * (SQUARES[index].house_cost or 0) // 2
        transfer(state, BANK, player.id, refund)
        prop.houses = 0
        if creditor:
            prop.owner = creditor.id
        else:
            del state.properties[index]

    # Cash may be negative: the creditor already received the full debt, so this
    # claws back the shortfall and leaves the creditor with exactly the assets.
    transfer(
        state, player.id, creditor.id if creditor else BANK, player.cash, expense=False
    )
    if creditor:
        creditor.jail_cards += player.jail_cards
    player.jail_cards = 0
    player.bankrupt = True
    assign_places(state)
    if state.pending and state.pending.player == player.id:
        state.pending = None
    if state.pending and state.pending.bidder == player.id:
        state.pending.bid, state.pending.bidder = 0, None
    if state.offer and player.id in (state.offer.player, state.offer.partner):
        state.offer = None
    if state.current_player == player.id:
        next_turn(state)


def end_turn(state: GameState, event: TurnEnded) -> None:
    """End the turn once nothing is pending and the player isn't in debt."""
    player = current_player(state, event.player)
    require(state.phase == 'post-move', f'{player.name} still has to roll')
    require(state.pending is None, 'Resolve the pending buy or auction first')
    require(player.cash >= 0, f'{player.name} is in debt: raise money or go bankrupt')
    next_turn(state)


def update_state(state: GameState, event: StateUpdated) -> GameState:
    """Dynamic mode: set what Agent says. Only the shape of the state is checked."""
    data = state.model_dump(by_alias=False)
    players = {p['id']: p for p in data['players']}
    for change in event.changes:
        target, field = change.target, to_snake(change.field)
        if target in players:
            kind, obj = 'player', players[target]
        elif target in (BANK, GAME):
            kind, obj = target, data['bank'] if target == BANK else data
        elif target.startswith('square:') and target[7:].isdigit():
            kind, index = 'square', int(target[7:])
            require(index < 40, f'No square {index}')
            props = data['properties']
            if field == 'owner' and change.value is None:
                props.pop(index, None)
                continue
            if index not in props:
                require(field == 'owner', f'Set an owner for square {index} first')
                props[index] = {'owner': change.value}
            obj = props[index]
        else:
            raise IllegalEvent(
                f"Unknown target {target!r}: use a player id, 'bank', 'game' or "
                "'square:<index>'"
            )
        require(field in SETTABLE[kind], f'{target} has no field {change.field!r}')
        obj[field] = change.value
    if event.notes is not None:
        data['agent_notes'] = event.notes
    try:
        new = GameState.model_validate(data)
    except ValidationError as error:
        first = error.errors()[0]
        location = '.'.join(str(part) for part in first['loc'])
        raise IllegalEvent(f'Invalid {location}: {first["msg"]}') from error
    pot = new.bank.free_parking_pot
    new.bank.balance = -(sum(p.cash for p in new.players) + pot)
    assign_places(new)
    return new


def switch_mode(state: GameState, event: ModeSwitched) -> None:
    """Change who keeps the books. The checker below audits a switch into static."""
    require(state.mode != event.mode, f'Already in {event.mode} mode')
    state.mode = event.mode


# --- public API ------------------------------------------------------------


def apply(state: GameState | None, event: GameEvent) -> GameState:
    """Return the state after `event`. Raises IllegalEvent or InvariantViolation."""
    if isinstance(event, GameStarted):
        require(state is None, 'The game has already started')
        new = start_game(event)
    else:
        require(state is not None, 'The log must start with game_started')
        assert state is not None
        require(
            isinstance(event, DYNAMIC_EVENTS) or state.mode == 'static',
            'Dynamic mode: game inputs go through Agent',
        )
        require(
            not isinstance(event, StateUpdated) or state.mode == 'dynamic',
            'Agent updates need dynamic mode',
        )
        new = state.model_copy(deep=True)
        match event:
            case DiceRolled():
                roll(new, event)
            case CardDrawn():
                draw_card(new, event)
            case PropertyBought():
                buy(new, event)
            case BuyDeclined():
                decline(new, event)
            case HousesBuilt():
                build(new, event)
            case HousesSold():
                sell(new, event)
            case PropertyMortgaged():
                mortgage(new, event)
            case PropertyUnmortgaged():
                unmortgage(new, event)
            case BidPlaced():
                place_bid(new, event)
            case TradeCompleted():
                trade(new, event)
            case TradeProposed():
                propose_trade(new, event)
            case TradeAccepted():
                accept_trade(new, event)
            case TradeDeclined():
                decline_trade(new, event)
            case JailFinePaid():
                pay_fine(new, event)
            case JailCardUsed():
                use_jail_card(new, event)
            case Payment():
                pay(new, event)
            case PlayerBankrupt():
                bankrupt(new, event)
            case TurnEnded():
                end_turn(new, event)
            case AgentReplied():
                if event.notes is not None:
                    new.agent_notes = event.notes
            case ModeSwitched():
                switch_mode(new, event)
            case StateUpdated():
                # Trusted by design: the checker only audits it silently (metrics).
                return update_state(new, event)
    check_invariants(new)
    return new


def replay(events: Iterable[GameEvent]) -> GameState | None:
    """Rebuild the state from the full log. Undo = drop the last event and replay."""
    state: GameState | None = None
    for event in events:
        state = apply(state, event)
    return state


def diff(before: GameState | None, after: GameState) -> list[EventChange]:
    """What changed, for the event log display. Empty for the first event."""
    if before is None:
        return []
    changes: list[EventChange] = []

    def add(target: str, field: str, old: object, new: object) -> None:
        if old != new:
            changes.append(
                EventChange(target=target, field=to_camel(field), before=old, after=new)  # type: ignore[arg-type]
            )

    player_fields = (
        'cash',
        'position',
        'in_jail',
        'jail_turns',
        'jail_cards',
        'bankrupt',
        'place',
    )
    for old_player, new_player in zip(before.players, after.players, strict=True):
        for field in player_fields:
            add(
                new_player.id,
                field,
                getattr(old_player, field),
                getattr(new_player, field),
            )
    for field in ('houses', 'hotels', 'free_parking_pot'):
        add(BANK, field, getattr(before.bank, field), getattr(after.bank, field))
    for index in sorted(before.properties.keys() | after.properties.keys()):
        old_prop, new_prop = before.properties.get(index), after.properties.get(index)
        for field in ('owner', 'houses', 'mortgaged'):
            add(
                f'square:{index}',
                field,
                getattr(old_prop, field, None),
                getattr(new_prop, field, None),
            )
    return changes


def apply_with_changes(
    state: GameState | None, event: GameEvent
) -> tuple[GameState, list[EventChange]]:
    """Apply an event and report what it changed."""
    new = apply(state, event)
    return new, diff(state, new)
