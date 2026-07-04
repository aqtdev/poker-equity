"""Benchmark the evaluator and equity engine.

Run from the project root:  python scripts/benchmark.py
"""

import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pokereq import calculate_equity, evaluate7  # noqa: E402
from pokereq.cards import cards_from_str  # noqa: E402


def bench_evaluator(n=300_000):
    rng = random.Random(0)
    deck = list(range(52))
    hands = []
    for _ in range(n):
        rng.shuffle(deck)
        hands.append(tuple(deck[:7]))
    start = time.perf_counter()
    for h in hands:
        evaluate7(h)
    dt = time.perf_counter() - start
    print(f"evaluator: {n:,} 7-card evals in {dt:.2f}s "
          f"({n / dt:,.0f} evals/sec)")


def bench_equity():
    spots = [
        ("AA vs KK preflop (MC 100k)",
         dict(range_texts=["AA", "KK"], mode="mc", trials=100_000, seed=1)),
        ("QQ+,AKs vs A2s+,KTo+ preflop (MC 100k)",
         dict(range_texts=["QQ+, AKs", "A2s+, KTo+"],
              mode="mc", trials=100_000, seed=1)),
        ("AhAd vs KhKd on 2c7d9s (exact)",
         dict(range_texts=["AhAd", "KhKd"],
              board=cards_from_str("2c 7d 9s"), mode="enum")),
        ("QQ+ vs AKs on turn (exact)",
         dict(range_texts=["QQ+", "AKs"],
              board=cards_from_str("2c 7d 9s 3h"), mode="enum")),
    ]
    for label, kwargs in spots:
        r = calculate_equity(**kwargs)
        eqs = " / ".join(f"{p.equity:.1%}" for p in r.players)
        print(f"{label}: {eqs}  [{r.mode}, {r.samples:,} samples, "
              f"{r.elapsed:.2f}s]")


if __name__ == "__main__":
    bench_evaluator()
    bench_equity()
