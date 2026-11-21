"""Game state. Always derived from the event log, never edited directly."""

from typing import Literal

from .base import CamelModel

Phase = Literal['pre-roll', 'post-move']
# static: the reducer computes and enforces everything. dynamic: Fable keeps the books.
Mode = Literal['static', 'dynamic']


class HouseRules(CamelModel):
    """Table rules. Defaults are the official rules."""

    starting_cash: int = 1500
    go_salary: int = 200
    double_salary_on_go: bool = False
    free_parking_pot: bool = (
        False  # taxes and fines go to a pot; landing on Frei Parken takes it
    )
    auctions: bool = True
    jail_fine: int = 50
    max_jail_turns: int = 3
    bank_houses: int = 32
    bank_hotels: int = 12


class PlayerState(CamelModel):
    """One player. Negative cash means the player is in debt and must raise money."""

    id: str
    name: str
    is_fable: bool = False
    cash: int = 0
    position: int = 0
    in_jail: bool = False
    jail_turns: int = 0
    jail_cards: int = 0
    bankrupt: bool = False


class PropertyState(CamelModel):
    """An owned square. Unowned squares have no entry."""

    owner: str
    houses: int = 0  # 0-4 houses, 5 = hotel
    mortgaged: bool = False


class BankState(CamelModel):
    """Building stock and money outside the players' hands."""

    houses: int
    hotels: int
    free_parking_pot: int = 0
    balance: int = 0  # net money received; players' cash + pot + balance is always 0


class Pending(CamelModel):
    """A decision the game is waiting on before the turn can end."""

    kind: Literal['buy', 'auction']
    square: int
    player: str | None = None  # None for auctions: anyone may bid


class GameState(CamelModel):
    """The full game state."""

    rules: HouseRules
    players: list[PlayerState]
    properties: dict[int, PropertyState] = {}
    bank: BankState
    turn: int = 1
    current_player: str
    phase: Phase = 'pre-roll'
    doubles_count: int = 0
    last_roll: tuple[int, int] | None = None
    pending: Pending | None = None
    fable_notes: str = ''
    mode: Mode = 'static'


class EventChange(CamelModel):
    """One field an event changed. Target is a player id, 'bank' or 'square:<index>'."""

    target: str
    field: str
    before: int | str | bool | None
    after: int | str | bool | None
