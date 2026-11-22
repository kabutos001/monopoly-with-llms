"""Game state. Always derived from the event log, never edited directly."""

from typing import Annotated, Literal

from pydantic import Field

from .base import CamelModel

Phase = Literal['pre-roll', 'post-move']
# static: the reducer computes and enforces everything. dynamic: Agent keeps the books.
Mode = Literal['static', 'dynamic']


class HouseRules(CamelModel):
    """Table rules. Defaults are the official rules."""

    starting_cash: int = Field(default=1500, ge=0, le=100_000)
    go_salary: int = Field(default=200, ge=0, le=10_000)
    double_salary_on_go: bool = False
    free_parking_pot: bool = (
        False  # taxes and fines go to a pot; landing on Frei Parken takes it
    )
    auctions: bool = True
    jail_fine: int = Field(default=50, ge=0, le=10_000)
    max_jail_turns: int = Field(default=3, ge=1, le=10)
    bank_houses: int = Field(default=32, ge=0, le=200)
    bank_hotels: int = Field(default=12, ge=0, le=100)


class PlayerState(CamelModel):
    """One player. Negative cash means the player is in debt and must raise money."""

    id: str
    name: str
    is_agent: bool = False
    cash: int = 0
    position: int = 0
    in_jail: bool = False
    jail_turns: int = 0
    jail_cards: int = 0
    bankrupt: bool = False
    place: int | None = None  # finishing place once out; 1 for the last one standing
    paid_to_bank: int = 0  # running totals of what the player paid the bank and the pot
    paid_to_pot: int = 0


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
    bid: int = 0  # auctions: highest bid so far
    bidder: str | None = None


class TradeSide(CamelModel):
    """What one party gives in a trade."""

    cash: int = Field(default=0, ge=0)
    squares: list[Annotated[int, Field(ge=0, le=39)]] = []
    jail_cards: int = Field(default=0, ge=0)


class TradeOffer(CamelModel):
    """An open offer from `player` to `partner`, waiting for the partner's answer."""

    player: str
    partner: str
    gives: TradeSide
    gets: TradeSide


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
    offer: TradeOffer | None = None
    agent_notes: str = ''
    mode: Mode = 'static'


class EventChange(CamelModel):
    """One field an event changed. Target is a player id, 'bank' or 'square:<index>'."""

    target: str
    field: str
    before: int | str | bool | None
    after: int | str | bool | None
