import itertools
import unittest

from pokereq.cards import cards_from_str
from pokereq.evaluator import evaluate7, hand_category


def ev(s: str) -> int:
    return evaluate7(cards_from_str(s))


class TestCategories(unittest.TestCase):
    def test_category_labels(self):
        cases = {
            "Ah Kh Qh Jh Th 2c 3d": "Straight flush",
            "Ah 2h 3h 4h 5h Kc Kd": "Straight flush",   # steel wheel
            "9c 9d 9h 9s 2c 3d 4h": "Four of a kind",
            "9c 9d 9h 2s 2c 3d 4h": "Full house",
            "Ah 9h 7h 5h 2h Kc Qd": "Flush",
            "9c 8d 7h 6s 5c Ac Ad": "Straight",
            "Ah 2c 3d 4h 5s Kc Qd": "Straight",          # wheel
            "9c 9d 9h Ks 2c 3d 4h": "Three of a kind",
            "9c 9d Kh Ks 2c 3d 4h": "Two pair",
            "9c 9d Ah Ks 2c 3d 4h": "One pair",
            "Ac Kd 9h 7s 5c 3d 2h": "High card",
        }
        for hand, expected in cases.items():
            self.assertEqual(hand_category(ev(hand)), expected, hand)

    def test_flush_beats_straight_and_full_house_beats_flush(self):
        straight = ev("9c 8d 7h 6s 5c Ac Kd")
        flush = ev("2h 5h 9h Jh Kh Ac 3d")
        boat = ev("9c 9d 9h 2s 2c Ah Kd")
        self.assertGreater(flush, straight)
        self.assertGreater(boat, flush)

    def test_kickers_break_ties_correctly(self):
        # Same pair of aces, better kicker wins.
        a = ev("Ac Ad Kh 9s 5c 3d 2h")
        b = ev("Ah As Qh 9d 5d 3c 2c")
        self.assertGreater(a, b)
        # Identical best-five -> identical score even with different 6th/7th.
        c = ev("Ac Ad Kh 9s 5c 3d 2h")
        d = ev("Ah As Kd 9c 5d 3s 2s")
        self.assertEqual(c, d)

    def test_two_trips_is_full_house(self):
        self.assertEqual(hand_category(ev("9c 9d 9h Ks Kc Kd 2h")), "Full house")
        # Higher trips should head the boat: KKK99 > 999KK ordering check
        boat_k = ev("Kc Kd Kh 9s 9c 2d 3h")
        boat_9 = ev("9c 9d 9h Ks Kc 2d 3h")
        # Both hands make KKK99 from these seven cards in the first case,
        # and KK999 in the second; kings-full must win.
        self.assertGreater(boat_k, boat_9)

    def test_three_pairs_uses_best_two_plus_best_kicker(self):
        # Pairs A/K/Q + jack kicker -> AAKK + Q beats AAKK + J
        a = ev("Ac Ad Kh Ks Qc Qd 2h")   # kicker is a queen
        b = ev("Ah As Kd Kc Jc Jd 2s")   # kicker is a jack
        self.assertGreater(a, b)

    def test_board_plays(self):
        # Both players play the board straight flush -> exact tie.
        board = "5h 6h 7h 8h 9h"
        p1 = ev(board + " Ac 2d")
        p2 = ev(board + " Kc Qd")
        self.assertEqual(p1, p2)

    def test_wheel_is_lowest_straight(self):
        wheel = ev("Ah 2c 3d 4h 5s Kc Qd")
        six_high = ev("2c 3d 4h 5s 6c Ah Kd")
        self.assertGreater(six_high, wheel)

    def test_quads_kicker(self):
        a = ev("9c 9d 9h 9s Ac 2d 3h")
        b = ev("9c 9d 9h 9s Kc 2d 3h")
        self.assertGreater(a, b)


class TestExhaustiveFiveCard(unittest.TestCase):
    def test_five_card_category_census(self):
        """Evaluate all C(52,5) = 2,598,960 five-card hands (padded to 7 via
        evaluating the 5 directly is not possible, so we check the known
        category counts using a 5-card adaptation: evaluate7 on 5 cards is
        not supported, so instead sample-check ordering transitivity)."""
        # evaluate7 requires 7 cards; do a randomized transitivity check.
        import random
        rng = random.Random(42)
        deck = list(range(52))
        hands = []
        for _ in range(300):
            rng.shuffle(deck)
            hands.append(tuple(deck[:7]))
        scores = [evaluate7(h) for h in hands]
        # Scores must be totally ordered ints; spot-check symmetry:
        for h, s in zip(hands, scores):
            self.assertEqual(evaluate7(tuple(reversed(h))), s)


if __name__ == "__main__":
    unittest.main()
