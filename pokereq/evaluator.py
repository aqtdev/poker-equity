"""Fast pure-Python 7-card hand evaluator.

evaluate7(cards) returns an integer score; a higher score is a better hand.
Scores are comparable across all hands, so equity code only needs max().

Score layout (24 bits):
    category << 20 | kickers

    category: 8 straight flush, 7 quads, 6 full house, 5 flush,
              4 straight, 3 trips, 2 two pair, 1 pair, 0 high card

    kickers: up to five 4-bit rank nibbles packed high-to-low, so ties
             break exactly the way poker rules break them.

Design notes
------------
Instead of iterating all 21 five-card subsets (the naive approach), we build
a rank histogram and per-suit rank bitmasks in a single pass, then classify
directly. That keeps evaluation O(1) with tiny constants and no lookup-table
build step, which is the right trade-off for a dependency-free Python core.
"""

from __future__ import annotations

STRAIGHT_FLUSH = 8
QUADS = 7
FULL_HOUSE = 6
FLUSH = 5
STRAIGHT = 4
TRIPS = 3
TWO_PAIR = 2
PAIR = 1
HIGH_CARD = 0

CATEGORY_NAMES = {
    8: "Straight flush",
    7: "Four of a kind",
    6: "Full house",
    5: "Flush",
    4: "Straight",
    3: "Three of a kind",
    2: "Two pair",
    1: "One pair",
    0: "High card",
}

# Precompute straight lookup for every 13-bit rank mask: value is the high
# rank of the best straight in the mask, or -1. 8192 entries, built once.
_WHEEL = (1 << 12) | 0b1111  # A,5,4,3,2


def _best_straight_high(mask: int) -> int:
    # Ace-high down to six-high.
    run = 0b11111 << 8  # T J Q K A
    for high in range(12, 3, -1):
        if mask & run == run:
            return high
        run >>= 1
    if mask & _WHEEL == _WHEEL:
        return 3  # five-high straight ("wheel")
    return -1


STRAIGHT_TABLE = tuple(_best_straight_high(m) for m in range(1 << 13))


def _top5_kickers(mask: int) -> int:
    """Pack the top five set ranks of a 13-bit mask into 4-bit nibbles."""
    out = 0
    found = 0
    for r in range(12, -1, -1):
        if mask & (1 << r):
            out = (out << 4) | r
            found += 1
            if found == 5:
                return out
    return out


def evaluate7(cards) -> int:
    """Score a 7-card hand (any iterable of 7 card ints)."""
    rank_count = [0] * 13
    suit_count = [0, 0, 0, 0]
    suit_mask = [0, 0, 0, 0]
    rank_mask = 0

    for c in cards:
        r = c >> 2
        s = c & 3
        rank_count[r] += 1
        suit_count[s] += 1
        suit_mask[s] |= 1 << r
        rank_mask |= 1 << r

    # --- Flush / straight flush -------------------------------------------
    for s in range(4):
        if suit_count[s] >= 5:
            fmask = suit_mask[s]
            sf = STRAIGHT_TABLE[fmask]
            if sf >= 0:
                return (STRAIGHT_FLUSH << 20) | sf
            return (FLUSH << 20) | _top5_kickers(fmask)

    # --- Multiplicity classes ---------------------------------------------
    trips: list[int] = []
    pairs: list[int] = []
    quad = -1
    for r in range(12, -1, -1):
        n = rank_count[r]
        if n == 4:
            quad = r
        elif n == 3:
            trips.append(r)
        elif n == 2:
            pairs.append(r)

    if quad >= 0:
        kicker_mask = rank_mask & ~(1 << quad)
        kicker = kicker_mask.bit_length() - 1
        return (QUADS << 20) | (quad << 4) | kicker

    if trips:
        t = trips[0]
        # Second trips counts as the pair of a full house.
        if len(trips) > 1:
            return (FULL_HOUSE << 20) | (t << 4) | trips[1]
        if pairs:
            return (FULL_HOUSE << 20) | (t << 4) | pairs[0]

    st = STRAIGHT_TABLE[rank_mask]
    if st >= 0:
        return (STRAIGHT << 20) | st

    if trips:
        t = trips[0]
        km = rank_mask & ~(1 << t)
        k1 = km.bit_length() - 1
        km &= ~(1 << k1)
        k2 = km.bit_length() - 1
        return (TRIPS << 20) | (t << 8) | (k1 << 4) | k2

    if len(pairs) >= 2:
        p1, p2 = pairs[0], pairs[1]
        km = rank_mask & ~(1 << p1) & ~(1 << p2)
        kicker = km.bit_length() - 1
        return (TWO_PAIR << 20) | (p1 << 8) | (p2 << 4) | kicker

    if pairs:
        p = pairs[0]
        km = rank_mask & ~(1 << p)
        k1 = km.bit_length() - 1
        km &= ~(1 << k1)
        k2 = km.bit_length() - 1
        km &= ~(1 << k2)
        k3 = km.bit_length() - 1
        return (PAIR << 20) | (p << 12) | (k1 << 8) | (k2 << 4) | k3

    return (HIGH_CARD << 20) | _top5_kickers(rank_mask)


def hand_category(score: int) -> str:
    return CATEGORY_NAMES[score >> 20]
