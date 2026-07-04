"""Range-vs-range equity: exact enumeration and Monte Carlo simulation.

Exact enumeration weights every valid (combo assignment, board runout) pair
equally, which is the standard definition of range-vs-range equity. When the
state space is too large, we fall back to Monte Carlo with a reported 95%
confidence interval so you always know how much to trust a number.
"""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass, field
from itertools import combinations

from .evaluator import evaluate7
from .ranges import parse_range

# Enumerate exactly when (matchups x runouts) stays under this budget.
# Tuned so exact mode answers in a couple of seconds in pure Python.
DEFAULT_ENUM_BUDGET = 250_000

_MAX_REJECTION_TRIES = 30


@dataclass
class PlayerResult:
    range_text: str
    combos: int
    equity: float = 0.0
    win: float = 0.0
    tie: float = 0.0
    ci95: float | None = None  # half-width of 95% CI on equity (MC only)

    def to_dict(self) -> dict:
        return {
            "range": self.range_text,
            "combos": self.combos,
            "equity": round(self.equity, 6),
            "win": round(self.win, 6),
            "tie": round(self.tie, 6),
            "ci95": None if self.ci95 is None else round(self.ci95, 6),
        }


@dataclass
class EquityResult:
    players: list[PlayerResult]
    mode: str  # "enumeration" | "monte_carlo"
    samples: int  # boards enumerated or trials run
    elapsed: float
    board: list[int] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "players": [p.to_dict() for p in self.players],
            "mode": self.mode,
            "samples": self.samples,
            "elapsed": round(self.elapsed, 4),
        }


class EquityError(ValueError):
    pass


def _filtered_combos(range_text: str, blocked_mask: int):
    combos = parse_range(range_text)
    out = []
    for hi, lo in combos:
        if not (blocked_mask >> hi) & 1 and not (blocked_mask >> lo) & 1:
            out.append((hi, lo))
    return out


def _count_matchups(player_combos: list[list[tuple[int, int]]], limit: int) -> int:
    """Count collision-free joint combo assignments, bailing out at `limit`."""
    n = len(player_combos)
    total = 0

    def rec(i: int, used: int) -> None:
        nonlocal total
        if total > limit:
            return
        if i == n:
            total += 1
            return
        for hi, lo in player_combos[i]:
            m = (1 << hi) | (1 << lo)
            if used & m:
                continue
            rec(i + 1, used | m)

    rec(0, 0)
    return total


def calculate_equity(
    range_texts: list[str],
    board: list[int] | None = None,
    dead: list[int] | None = None,
    mode: str = "auto",
    trials: int = 100_000,
    seed: int | None = None,
    enum_budget: int = DEFAULT_ENUM_BUDGET,
) -> EquityResult:
    board = list(board or [])
    dead = list(dead or [])

    if not 2 <= len(range_texts) <= 6:
        raise EquityError("Need between 2 and 6 players")
    if len(board) > 5:
        raise EquityError("Board cannot exceed 5 cards")
    fixed = board + dead
    if len(set(fixed)) != len(fixed):
        raise EquityError("Board/dead cards overlap")

    blocked = 0
    for c in fixed:
        blocked |= 1 << c

    player_combos = []
    for i, text in enumerate(range_texts):
        combos = _filtered_combos(text, blocked)
        if not combos:
            raise EquityError(
                f"Player {i + 1} range has no combos left after "
                f"removing board/dead cards"
            )
        player_combos.append(combos)

    # Order players by range size for cheaper collision handling, remember
    # the permutation so results come back in input order.
    order = sorted(range(len(player_combos)), key=lambda i: len(player_combos[i]))
    ordered_combos = [player_combos[i] for i in order]

    to_deal = 5 - len(board)
    known_count = len(fixed) + 2 * len(range_texts)
    remaining = 52 - known_count
    runouts = math.comb(remaining, to_deal)

    if mode not in ("auto", "enum", "mc"):
        raise EquityError(f"Unknown mode {mode!r}")

    use_enum = False
    if mode == "enum":
        use_enum = True
    elif mode == "auto":
        matchups = _count_matchups(ordered_combos, enum_budget)
        use_enum = matchups * runouts <= enum_budget

    start = time.perf_counter()
    if use_enum:
        eq, win, tie, samples = _enumerate(ordered_combos, board, blocked)
        result_mode = "enumeration"
        ci = [None] * len(range_texts)
    else:
        eq, win, tie, ci, samples = _monte_carlo(
            ordered_combos, board, blocked, trials, seed
        )
        result_mode = "monte_carlo"
    elapsed = time.perf_counter() - start

    players = [PlayerResult("", 0) for _ in range_texts]
    for pos, original in enumerate(order):
        players[original] = PlayerResult(
            range_text=range_texts[original],
            combos=len(player_combos[original]),
            equity=eq[pos],
            win=win[pos],
            tie=tie[pos],
            ci95=ci[pos],
        )
    return EquityResult(players=players, mode=result_mode, samples=samples,
                        elapsed=elapsed, board=board)


# ---------------------------------------------------------------------------


def _score_showdown(hole_pairs, full_board, eq, win, tie, weight=1.0):
    scores = [
        evaluate7((h[0], h[1]) + full_board) for h in hole_pairs
    ]
    best = max(scores)
    winners = [i for i, s in enumerate(scores) if s == best]
    if len(winners) == 1:
        w = winners[0]
        eq[w] += weight
        win[w] += weight
    else:
        share = weight / len(winners)
        for w in winners:
            eq[w] += share
            tie[w] += weight


def _enumerate(player_combos, board, blocked):
    n = len(player_combos)
    eq = [0.0] * n
    win = [0.0] * n
    tie = [0.0] * n
    board_t = tuple(board)
    to_deal = 5 - len(board)
    samples = 0

    assignment: list[tuple[int, int]] = [None] * n  # type: ignore

    def rec(i: int, used: int) -> None:
        nonlocal samples
        if i == n:
            deck = [c for c in range(52) if not (used >> c) & 1]
            if to_deal == 0:
                _score_showdown(assignment, board_t, eq, win, tie)
                samples += 1
            else:
                for extra in combinations(deck, to_deal):
                    _score_showdown(assignment, board_t + extra, eq, win, tie)
                    samples += 1
            return
        for combo in player_combos[i]:
            hi, lo = combo
            m = (1 << hi) | (1 << lo)
            if used & m:
                continue
            assignment[i] = combo
            rec(i + 1, used | m)

    rec(0, blocked)
    total = eq[0] + sum(eq[1:]) or 1.0
    # Normalize by number of scored showdowns (== samples).
    denom = samples or 1
    return (
        [e / denom for e in eq],
        [w / denom for w in win],
        [t / denom for t in tie],
        samples,
    )


def _monte_carlo(player_combos, board, blocked, trials, seed):
    rng = random.Random(seed)
    n = len(player_combos)
    eq = [0.0] * n
    win = [0.0] * n
    tie = [0.0] * n
    eq_sq = [0.0] * n  # for CI

    board_t = tuple(board)
    to_deal = 5 - len(board)
    choice = rng.choice
    sample = rng.sample

    holes: list[tuple[int, int]] = [None] * n  # type: ignore

    done = 0
    attempts_cap = trials * 20  # safety valve for pathological overlap
    attempts = 0
    while done < trials and attempts < attempts_cap:
        attempts += 1
        used = blocked
        ok = True
        for i in range(n):
            combos = player_combos[i]
            picked = None
            for _ in range(_MAX_REJECTION_TRIES):
                hi, lo = choice(combos)
                m = (1 << hi) | (1 << lo)
                if not used & m:
                    picked = (hi, lo)
                    used |= m
                    break
            if picked is None:
                # Rare: fall back to filtering this player's combos.
                legal = [
                    c for c in combos
                    if not used & ((1 << c[0]) | (1 << c[1]))
                ]
                if not legal:
                    ok = False
                    break
                hi, lo = choice(legal)
                used |= (1 << hi) | (1 << lo)
                picked = (hi, lo)
            holes[i] = picked
        if not ok:
            continue

        if to_deal:
            deck = [c for c in range(52) if not (used >> c) & 1]
            extra = tuple(sample(deck, to_deal))
            full_board = board_t + extra
        else:
            full_board = board_t

        scores = [evaluate7(h + full_board) for h in holes]
        best = max(scores)
        winners = [i for i, s in enumerate(scores) if s == best]
        if len(winners) == 1:
            w = winners[0]
            eq[w] += 1.0
            win[w] += 1.0
            eq_sq[w] += 1.0
        else:
            share = 1.0 / len(winners)
            for w in winners:
                eq[w] += share
                tie[w] += 1.0
                eq_sq[w] += share * share
        done += 1

    if done == 0:
        raise EquityError("Ranges conflict so heavily no deal was possible")

    ci = []
    for i in range(n):
        mean = eq[i] / done
        var = max(eq_sq[i] / done - mean * mean, 0.0)
        ci.append(1.96 * math.sqrt(var / done))
    return (
        [e / done for e in eq],
        [w / done for w in win],
        [t / done for t in tie],
        ci,
        done,
    )
