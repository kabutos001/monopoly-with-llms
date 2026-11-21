"""Static game content (board and card decks), loaded and validated once at import."""

import json
from pathlib import Path
from typing import Literal

from pydantic import Field

from .base import CamelModel

DATA_DIR = Path(__file__).parent / 'data'

ColorGroup = Literal[
    'brown',
    'light-blue',
    'pink',
    'orange',
    'red',
    'yellow',
    'green',
    'dark-blue',
    'station',
    'utility',
]
SquareKind = Literal[
    'go',
    'street',
    'station',
    'utility',
    'tax',
    'chance',
    'community',
    'jail',
    'free_parking',
    'go_to_jail',
]
Deck = Literal['chance', 'community']


class Square(CamelModel):
    """One of the 40 board squares."""

    index: int = Field(ge=0, le=39)
    name: str
    kind: SquareKind
    group: ColorGroup | None = None
    price: int | None = None
    rent: list[int] = []
    house_cost: int | None = None
    mortgage: int | None = None
    amount: int | None = None  # tax


class CardEffect(CamelModel):
    """What a card does. Unused fields stay at their defaults."""

    kind: Literal[
        'money',
        'move_to',
        'move_by',
        'go_to_jail',
        'jail_card',
        'each_player',
        'repairs',
    ]
    amount: int = (
        0  # money: + collect / - pay; each_player: + collect from each / - pay each
    )
    square: int | None = None
    steps: int = 0
    per_house: int = 0
    per_hotel: int = 0


class Card(CamelModel):
    """A Chance (Ereignisfeld) or Community Chest (Gemeinschaftsfeld) card."""

    id: str
    text: str
    effect: CardEffect


class Board(CamelModel):
    """The board data file."""

    edition: str
    squares: list[Square] = Field(min_length=40, max_length=40)


class Decks(CamelModel):
    """The card decks data file."""

    chance: list[Card]
    community: list[Card]


def _load(name: str) -> object:
    return json.loads((DATA_DIR / name).read_text(encoding='utf-8'))


BOARD = Board.model_validate(_load('board_de.json'))
SQUARES = BOARD.squares
DECKS = Decks.model_validate(_load('cards_de.json'))
CARDS: dict[str, Card] = {card.id: card for card in DECKS.chance + DECKS.community}
CARD_DECK: dict[str, Deck] = {
    **{card.id: 'chance' for card in DECKS.chance},
    **{card.id: 'community' for card in DECKS.community},
}

assert [square.index for square in SQUARES] == list(range(40)), 'squares out of order'

GROUPS: dict[str, list[int]] = {}
for _square in SQUARES:
    if _square.group:
        GROUPS.setdefault(_square.group, []).append(_square.index)

JAIL = 10
