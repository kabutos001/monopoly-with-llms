"""Event types. The append-only log of these events is the source of truth."""

from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import Field, JsonValue, TypeAdapter

from .base import CamelModel
from .state import HouseRules, Mode, TradeSide

Die = Annotated[int, Field(ge=1, le=6)]
SquareIndex = Annotated[int, Field(ge=0, le=39)]
Money = Annotated[int, Field(ge=0)]


class EventBase(CamelModel):
    """Fields every event has."""

    id: int = 0  # assigned when appended to the log
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    source: Literal['human', 'parser', 'agent', 'app']  # app: inferred by the app
    summary: str = ''  # the readback sentence the table confirmed


class NewPlayer(CamelModel):
    """A player at game start, in turn order."""

    id: str
    name: str
    is_agent: bool = False


class GameStarted(EventBase):
    """First event of every log. Players in turn order."""

    type: Literal['game_started'] = 'game_started'
    players: list[NewPlayer] = Field(min_length=2)
    rules: HouseRules = HouseRules()


class DiceRolled(EventBase):
    """The current player rolled. Moves, GO salary, rent, tax and jail are computed."""

    type: Literal['dice_rolled'] = 'dice_rolled'
    player: str
    dice: tuple[Die, Die]


class CardDrawn(EventBase):
    """A player drew a card and its effect applies."""

    type: Literal['card_drawn'] = 'card_drawn'
    player: str
    card: str


class PropertyBought(EventBase):
    """Bought at list price after landing, or at `price` when won in an auction."""

    type: Literal['property_bought'] = 'property_bought'
    player: str
    square: SquareIndex
    price: Money | None = None


class BuyDeclined(EventBase):
    """Nobody buys at list price; starts an auction if auctions are on, else ends it."""

    type: Literal['buy_declined'] = 'buy_declined'
    square: SquareIndex


class HousesBuilt(EventBase):
    """One building step per listed square (may repeat). The 5th step is a hotel."""

    type: Literal['houses_built'] = 'houses_built'
    player: str
    squares: list[SquareIndex] = Field(min_length=1)


class HousesSold(EventBase):
    """One building step sold back to the bank at half price per listed square."""

    type: Literal['houses_sold'] = 'houses_sold'
    player: str
    squares: list[SquareIndex] = Field(min_length=1)


class PropertyMortgaged(EventBase):
    """A property is mortgaged."""

    type: Literal['property_mortgaged'] = 'property_mortgaged'
    player: str
    square: SquareIndex


class PropertyUnmortgaged(EventBase):
    """A mortgage is paid off with 10 % interest."""

    type: Literal['property_unmortgaged'] = 'property_unmortgaged'
    player: str
    square: SquareIndex


class BidPlaced(EventBase):
    """A bid in the running auction. It must beat the highest bid so far."""

    type: Literal['bid_placed'] = 'bid_placed'
    player: str
    amount: Money


class TradeCompleted(EventBase):
    """A trade between two humans, confirmed by both. Trades with Agent use offers."""

    type: Literal['trade_completed'] = 'trade_completed'
    player_a: str
    player_b: str
    a_gives: TradeSide
    b_gives: TradeSide


class TradeProposed(EventBase):
    """`player` offers `partner` a trade. Open until accepted, declined or replaced."""

    type: Literal['trade_proposed'] = 'trade_proposed'
    player: str
    partner: str
    gives: TradeSide
    gets: TradeSide


class TradeAccepted(EventBase):
    """The partner accepts the open trade offer, and the trade happens."""

    type: Literal['trade_accepted'] = 'trade_accepted'
    player: str


class TradeDeclined(EventBase):
    """The partner declines the open trade offer, or its maker withdraws it."""

    type: Literal['trade_declined'] = 'trade_declined'
    player: str


class JailFinePaid(EventBase):
    """A jailed player pays the fine and is free."""

    type: Literal['jail_fine_paid'] = 'jail_fine_paid'
    player: str


class JailCardUsed(EventBase):
    """A jailed player uses a Get Out of Jail Free card."""

    type: Literal['jail_card_used'] = 'jail_card_used'
    player: str


class Payment(EventBase):
    """Manual transfer for anything not modelled. Party: player id, 'bank' or 'pot'."""

    type: Literal['payment'] = 'payment'
    payer: str
    payee: str
    amount: Money
    reason: str


class PlayerBankrupt(EventBase):
    """A player is out. Assets go to the creditor, or back to the bank if None."""

    type: Literal['player_bankrupt'] = 'player_bankrupt'
    player: str
    creditor: str | None = None


class TurnEnded(EventBase):
    """The current player ends the turn."""

    type: Literal['turn_ended'] = 'turn_ended'
    player: str


class Step(CamelModel):
    """One thing that happened, as Agent worked it out."""

    text: str
    kind: Literal['said', 'inferred']


class StateChange(CamelModel):
    """Set one state field. Target: player id, 'bank', 'game' or 'square:<index>'."""

    target: str
    field: str
    value: JsonValue = None


class StateUpdated(EventBase):
    """Dynamic mode: Agent's reading of one phrase, applied as is. Summary: speech."""

    type: Literal['state_updated'] = 'state_updated'
    transcript: str
    steps: list[Step] = []
    changes: list[StateChange] = []
    awaits_answer: bool = False  # the summary ends with a question for the table
    notes: str | None = None  # replaces Agent's notes when set


class ModeSwitched(EventBase):
    """Switch static/dynamic mode. Switching to static, the checker audits the state."""

    type: Literal['mode_switched'] = 'mode_switched'
    mode: Mode


class AgentReplied(EventBase):
    """Agent answered a decision, after its actions. Summary: what it said."""

    type: Literal['agent_replied'] = 'agent_replied'
    notes: str | None = None  # replaces Agent's notes when set


GameEvent = Annotated[
    GameStarted
    | DiceRolled
    | CardDrawn
    | PropertyBought
    | BuyDeclined
    | HousesBuilt
    | HousesSold
    | PropertyMortgaged
    | PropertyUnmortgaged
    | BidPlaced
    | TradeCompleted
    | TradeProposed
    | TradeAccepted
    | TradeDeclined
    | JailFinePaid
    | JailCardUsed
    | Payment
    | PlayerBankrupt
    | TurnEnded
    | AgentReplied
    | StateUpdated
    | ModeSwitched,
    Field(discriminator='type'),
]

EVENT_ADAPTER: TypeAdapter[GameEvent] = TypeAdapter(GameEvent)
