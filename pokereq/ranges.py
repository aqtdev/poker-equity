"""PokerStove / Equilab style range parsing.

Supported syntax (comma or whitespace separated, case-insensitive):

    AA              all six combos of a pocket pair
    QQ+             QQ, KK, AA
    TT-77           pocket pair run (either order)
    AKs / AKo / AK  suited (4), offsuit (12), or both (16) combos
    A2s+            A2s through AKs (kicker climbs toward the high card)
    KTo+            KTo, KJo, KQo
    QJ+             both suited and offsuit, kicker climbing
    T7s-T3s         suited run with a fixed high card (either order)
    AQ-AT           both-flavor run with a fixed high card
    AhKd            one specific combo
    random          all 1326 combos

Combos are canonical `(hi_card, lo_card)` int tuples with hi_card > lo_card.
"""

from __future__ import annotations

from itertools import combinations

from .cards import RANK_CHARS, RANK_INDEX, card_from_str, make_card

ALL_COMBOS: tuple[tuple[int, int], ...] = tuple(
    (b, a) for a, b in combinations(range(52), 2)
)  # (hi, lo)

_SUITS = range(4)


class RangeError(ValueError):
    pass


def _pair_combos(rank: int):
    cards = [make_card(rank, s) for s in _SUITS]
    for a, b in combinations(cards, 2):
        yield (max(a, b), min(a, b))


def _suited_combos(hi: int, lo: int):
    for s in _SUITS:
        a, b = make_card(hi, s), make_card(lo, s)
        yield (max(a, b), min(a, b))


def _offsuit_combos(hi: int, lo: int):
    for s1 in _SUITS:
        for s2 in _SUITS:
            if s1 != s2:
                a, b = make_card(hi, s1), make_card(lo, s2)
                yield (max(a, b), min(a, b))


def _rank(ch: str) -> int:
    ch = ch.upper()
    if ch not in RANK_INDEX:
        raise RangeError(f"Unknown rank {ch!r}")
    return RANK_INDEX[ch]


def _expand_token(token: str) -> set[tuple[int, int]]:
    t = token.strip()
    if not t:
        return set()
    low = t.lower()
    if low in ("random", "any", "*"):
        return set(ALL_COMBOS)

    # Specific combo, e.g. AhKd
    if len(t) == 4 and t[1].lower() in "cdhs" and t[3].lower() in "cdhs":
        c1 = card_from_str(t[0:2])
        c2 = card_from_str(t[2:4])
        if c1 == c2:
            raise RangeError(f"Duplicate card in combo {token!r}")
        return {(max(c1, c2), min(c1, c2))}

    # Dash range, e.g. TT-77, T7s-T3s, AQ-AT
    if "-" in t:
        left, right = (p.strip() for p in t.split("-", 1))
        return _expand_dash(left, right, token)

    plus = t.endswith("+")
    if plus:
        t = t[:-1]

    # Pocket pair
    if len(t) == 2 and t[0].upper() == t[1].upper():
        r = _rank(t[0])
        top = 12 if plus else r
        out: set[tuple[int, int]] = set()
        for rr in range(r, top + 1):
            out.update(_pair_combos(rr))
        return out

    # Non-pair hand class
    if len(t) in (2, 3):
        r1, r2 = _rank(t[0]), _rank(t[1])
        if r1 == r2:
            raise RangeError(f"Bad token {token!r}")
        hi, lo = max(r1, r2), min(r1, r2)
        flavor = t[2].lower() if len(t) == 3 else "b"  # b = both
        if flavor not in ("s", "o", "b"):
            raise RangeError(f"Bad suffix in {token!r} (expected s/o)")
        top_lo = (hi - 1) if plus else lo
        out = set()
        for kicker in range(lo, top_lo + 1):
            if flavor in ("s", "b"):
                out.update(_suited_combos(hi, kicker))
            if flavor in ("o", "b"):
                out.update(_offsuit_combos(hi, kicker))
        return out

    raise RangeError(f"Cannot parse range token {token!r}")


def _expand_dash(left: str, right: str, token: str) -> set[tuple[int, int]]:
    # Pocket pair run: TT-77
    if (
        len(left) == 2
        and len(right) == 2
        and left[0].upper() == left[1].upper()
        and right[0].upper() == right[1].upper()
    ):
        a, b = _rank(left[0]), _rank(right[0])
        lo, hi = min(a, b), max(a, b)
        out: set[tuple[int, int]] = set()
        for r in range(lo, hi + 1):
            out.update(_pair_combos(r))
        return out

    # Non-pair run with a shared high card: T7s-T3s / AQ-AT
    def split(part: str):
        if len(part) not in (2, 3):
            raise RangeError(f"Cannot parse range token {token!r}")
        r1, r2 = _rank(part[0]), _rank(part[1])
        if r1 == r2:
            raise RangeError(f"Cannot parse range token {token!r}")
        flavor = part[2].lower() if len(part) == 3 else "b"
        if flavor not in ("s", "o", "b"):
            raise RangeError(f"Bad suffix in {token!r}")
        return max(r1, r2), min(r1, r2), flavor

    hi1, lo1, f1 = split(left)
    hi2, lo2, f2 = split(right)
    if hi1 != hi2 or f1 != f2:
        raise RangeError(
            f"Dash ranges need a shared high card and suffix: {token!r}"
        )
    out = set()
    for kicker in range(min(lo1, lo2), max(lo1, lo2) + 1):
        if f1 in ("s", "b"):
            out.update(_suited_combos(hi1, kicker))
        if f1 in ("o", "b"):
            out.update(_offsuit_combos(hi1, kicker))
    return out


def parse_range(text: str) -> list[tuple[int, int]]:
    """Parse a full range string into a sorted list of canonical combos."""
    if not text or not text.strip():
        raise RangeError("Empty range")
    combos: set[tuple[int, int]] = set()
    for token in text.replace(",", " ").split():
        combos.update(_expand_token(token))
    if not combos:
        raise RangeError(f"Range {text!r} expands to zero combos")
    return sorted(combos, reverse=True)


# ---------------------------------------------------------------------------
# 13x13 grid helpers (for the UI): map combos <-> hand-class cells like "AKs".
# ---------------------------------------------------------------------------

def combo_cell(combo: tuple[int, int]) -> str:
    hi, lo = combo
    r1, s1 = hi >> 2, hi & 3
    r2, s2 = lo >> 2, lo & 3
    if r1 == r2:
        return RANK_CHARS[r1] * 2
    a, b = max(r1, r2), min(r1, r2)
    suffix = "s" if s1 == s2 else "o"
    return RANK_CHARS[a] + RANK_CHARS[b] + suffix


def cell_size(cell: str) -> int:
    if len(cell) == 2:
        return 6
    return 4 if cell.endswith("s") else 12


def range_matrix(combos) -> dict[str, float]:
    """Fraction of each 13x13 cell covered by the combo list (0..1]."""
    counts: dict[str, int] = {}
    for c in combos:
        cell = combo_cell(c)
        counts[cell] = counts.get(cell, 0) + 1
    return {cell: n / cell_size(cell) for cell, n in counts.items()}
