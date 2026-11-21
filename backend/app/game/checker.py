"""Invariants that must hold after every event. Knows bookkeeping, not strategy."""

from .content import GROUPS, SQUARES
from .state import GameState


class InvariantViolation(Exception):
    """The state after an event is inconsistent; the event must not be applied."""


def check_invariants(state: GameState) -> None:
    """Raise InvariantViolation listing every broken invariant."""
    errors: list[str] = []
    players = {p.id: p for p in state.players}
    bank = state.bank

    money = sum(p.cash for p in state.players) + bank.free_parking_pot + bank.balance
    if money != 0:
        errors.append(f'Money not conserved: off by {money} €')
    if bank.free_parking_pot < 0:
        errors.append('Free Parking pot is negative')

    for player in state.players:
        if not 0 <= player.position < 40:
            errors.append(f'{player.name} is off the board at {player.position}')
        if player.jail_cards < 0:
            errors.append(f'{player.name} has negative jail cards')
        if player.bankrupt and (player.cash or player.jail_cards):
            errors.append(f'{player.name} is bankrupt but still holds assets')

    hotels = sum(1 for p in state.properties.values() if p.houses == 5)
    houses = sum(p.houses for p in state.properties.values() if p.houses < 5)
    if houses + bank.houses != state.rules.bank_houses or bank.houses < 0:
        errors.append(f'House stock off: {houses} built + {bank.houses} in bank')
    if hotels + bank.hotels != state.rules.bank_hotels or bank.hotels < 0:
        errors.append(f'Hotel stock off: {hotels} built + {bank.hotels} in bank')

    for index, prop in state.properties.items():
        square = SQUARES[index]
        if square.price is None:
            errors.append(f'{square.name} cannot be owned')
        owner = players.get(prop.owner)
        if owner is None or owner.bankrupt:
            errors.append(f'{square.name} is owned by an inactive player')
        if not 0 <= prop.houses <= 5:
            errors.append(f'{square.name} has {prop.houses} building steps')

    for group, indices in GROUPS.items():
        props = [state.properties.get(i) for i in indices]
        levels = [p.houses if p else 0 for p in props]
        if not any(levels):
            continue
        owners = {p.owner if p else None for p in props}
        if len(owners) != 1 or None in owners:
            errors.append(f'Buildings in {group} without owning the whole group')
        if any(p and p.mortgaged for p in props):
            errors.append(f'Buildings in {group} while a property is mortgaged')
        if max(levels) - min(levels) > 1:
            errors.append(f'Uneven building in {group}: {levels}')

    if errors:
        raise InvariantViolation('; '.join(errors))
