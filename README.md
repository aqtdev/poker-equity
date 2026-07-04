# PokerEQ — Range-vs-Range Equity Calculator

A Texas Hold'em equity calculator built as a **study tool**: build ranges on
a 13×13 matrix (or type PokerStove-style syntax), set a board, and get exact
or Monte Carlo equity for 2–6 players — with a confidence interval whenever
the answer is an estimate, so you always know how much to trust the number.

Pure-Python engine (no compiled dependencies), Flask JSON API, single-file
React frontend, SQLite result cache.

> **Use it away from the table.** Real-time assistance during a hand violates
> the terms of service of essentially every regulated poker site. This tool
> is for post-session review and building equity intuition.

---

## Quick start

```bash
pip install -r requirements.txt   # just Flask
python run.py                     # http://127.0.0.1:5000
```

The frontend loads React and fonts from CDNs, so the browser needs internet
on first page load. The API itself is fully offline.

Run the tests and benchmark:

```bash
python -m unittest discover tests
python scripts/benchmark.py
```

Typical numbers on a modest machine: **~350k hand evaluations/sec**,
100k Monte Carlo trials in ~1.4s, exact enumeration of a two-player
postflop spot in milliseconds.

---

## Using the engine directly

```python
from pokereq import calculate_equity
from pokereq.cards import cards_from_str

r = calculate_equity(
    ["QQ+, AKs, AKo", "A2s+, KTo+"],
    board=cards_from_str("2h 7h 9s"),
    mode="auto",          # auto | enum | mc
    trials=100_000,       # used in mc mode
)
for p in r.players:
    print(f"{p.range_text}: {p.equity:.1%}  (win {p.win:.1%}, tie {p.tie:.1%})")
print(r.mode, r.samples, f"{r.elapsed:.2f}s")
```

### Range syntax

| Token      | Meaning                                   | Combos |
|------------|-------------------------------------------|--------|
| `AA`       | pocket pair                               | 6      |
| `QQ+`      | QQ, KK, AA                                | 18     |
| `TT-77`    | pair run (either order)                   | 24     |
| `AKs`      | suited                                    | 4      |
| `AKo`      | offsuit                                   | 12     |
| `AK`       | both                                      | 16     |
| `A2s+`     | A2s through AKs                           | 48     |
| `KTo+`     | KTo, KJo, KQo                             | 36     |
| `T7s-T3s`  | suited run, fixed high card               | 20     |
| `AhKd`     | one exact combo                           | 1      |
| `random`   | any two cards                             | 1326   |

Tokens are comma- or space-separated, case-insensitive, and unions
deduplicate (`AKs, AK` = 16 combos, not 20).

---

## API

| Route                    | Method | Body / returns |
|--------------------------|--------|----------------|
| `/`                      | GET    | the React app |
| `/api/equity`            | POST   | `{players: [range...], board: "2h7h9s", dead: "", mode, trials}` → per-player equity/win/tie (+95% CI for MC), mode, samples, elapsed, cached flag |
| `/api/range/expand`      | POST   | `{range: str}` → combo count + 13×13 cell weights (drives the grid) |
| `/api/cache`             | GET    | cache entry count |

---

## How it works

**Evaluator** (`pokereq/evaluator.py`). Single-pass rank histogram +
per-suit bitmasks, classified directly into an ordered 24-bit score
(`category << 20 | packed kickers`), so comparing hands is integer
comparison. Straights come from a precomputed 8192-entry mask table.
O(1) per hand, no lookup-table build step, no dependencies.

**Ranges** (`pokereq/ranges.py`). PokerStove-style grammar expanded to
canonical `(hi_card, lo_card)` combo tuples; also maps combos onto the
13×13 grid with fractional cell weights (an `AhKd` combo lights 1/12 of
the `AKo` cell).

**Equity** (`pokereq/equity.py`). Two modes with an automatic switch:

- **Exact enumeration** — iterates every collision-free combo assignment ×
  every board runout, weighting each equally (the standard definition of
  range-vs-range equity). Chosen automatically when the state space fits a
  budget (default 250k showdowns).
- **Monte Carlo** — samples combos per trial with rejection on card
  collisions (players ordered by ascending range size; a filtered-list
  fallback handles pathological overlap), deals the remaining board, splits
  pots among tied winners. Reports a 95% confidence interval computed from
  the per-trial equity-share variance.

**Cache** (`pokereq/cache.py`). SQLite keyed on a SHA-256 of the
*normalized* query — expanded combo lists, sorted board/dead, mode, trials —
so `"QQ+,AKs"` and `"AKs, KK-QQ, AA"` hit the same row.

---

## Project layout

```
pokereq/
  cards.py       card encoding (rank<<2|suit ints), parsing, masks
  evaluator.py   7-card evaluator
  ranges.py      range grammar + 13x13 grid helpers
  equity.py      enumeration + Monte Carlo engine
  cache.py       SQLite result cache
  api.py         Flask app factory
frontend/
  index.html     React single-page app (CDN React, no build step)
tests/           34 tests, incl. known-value spots (AA vs KK ≈ 81.9%, ...)
scripts/
  benchmark.py   evaluator + engine throughput
run.py           dev server entry point
```

## Ideas for extension

- Weighted ranges (`AKs@50`) — the grid already renders fractional cells.
- A preflop 169×169 matchup table precomputed into the cache.
- Per-street equity graphs when a board is entered card by card.
- Swap the evaluator for `eval7`/OMPEval bindings if you outgrow pure Python.
