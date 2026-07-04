"""Card encoding and deck utilities.

A card is an int in [0, 51]:
    rank = card >> 2   (0 = deuce ... 12 = ace)
    suit = card & 3    (0 = clubs, 1 = diamonds, 2 = hearts, 3 = spades)

This encoding keeps rank extraction to a single shift, which matters in the
hot loop of the evaluator, and lets us track "used" cards with a 52-bit mask.
"""

from __future__ import annotations

RANK_CHARS = "23456789TJQKA"
SUIT_CHARS = "cdhs"

RANK_INDEX = {ch: i for i, ch in enumerate(RANK_CHARS)}
SUIT_INDEX = {ch: i for i, ch in enumerate(SUIT_CHARS)}

FULL_DECK = tuple(range(52))


def make_card(rank: int, suit: int) -> int:
    return (rank << 2) | suit


def card_rank(card: int) -> int:
    return card >> 2


def card_suit(card: int) -> int:
    return card & 3


def card_from_str(s: str) -> int:
    """Parse a single card like 'Ah', 'Td', '9c'."""
    if len(s) != 2:
        raise ValueError(f"Bad card: {s!r}")
    r, su = s[0].upper(), s[1].lower()
    if r not in RANK_INDEX or su not in SUIT_INDEX:
        raise ValueError(f"Bad card: {s!r}")
    return make_card(RANK_INDEX[r], SUIT_INDEX[su])


def cards_from_str(s: str) -> list[int]:
    """Parse a run of cards: 'Ah Kd 2c', 'AhKd2c', or 'Ah,Kd,2c'."""
    cleaned = s.replace(",", " ").replace("  ", " ").strip()
    if not cleaned:
        return []
    # Allow both spaced and glued formats.
    tokens: list[str] = []
    for chunk in cleaned.split():
        if len(chunk) % 2 != 0:
            raise ValueError(f"Bad card group: {chunk!r}")
        tokens.extend(chunk[i : i + 2] for i in range(0, len(chunk), 2))
    cards = [card_from_str(t) for t in tokens]
    if len(set(cards)) != len(cards):
        raise ValueError(f"Duplicate card in: {s!r}")
    return cards


def card_to_str(card: int) -> str:
    return RANK_CHARS[card >> 2] + SUIT_CHARS[card & 3]


def cards_to_str(cards) -> str:
    return " ".join(card_to_str(c) for c in cards)


def cards_mask(cards) -> int:
    m = 0
    for c in cards:
        m |= 1 << c
    return m
