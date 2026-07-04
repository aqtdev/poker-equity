import unittest

from pokereq.cards import cards_from_str
from pokereq.equity import EquityError, calculate_equity


class TestExactEnumeration(unittest.TestCase):
    def test_dominated_hand_on_flop(self):
        # AhAd vs KhKd on 2c 7d 9s: exact enumeration, KK needs a king.
        r = calculate_equity(
            ["AhAd", "KhKd"],
            board=cards_from_str("2c 7d 9s"),
            mode="enum",
        )
        self.assertEqual(r.mode, "enumeration")
        # 990 turn/river runouts
        self.assertEqual(r.samples, 990)
        self.assertGreater(r.players[0].equity, 0.90)
        self.assertAlmostEqual(
            sum(p.equity for p in r.players), 1.0, places=9
        )

    def test_flush_draw_vs_top_pair_known_spot(self):
        # Classic: flush draw + overcard vs top pair.
        r = calculate_equity(
            ["AhKh", "QcQd"],
            board=cards_from_str("2h 7h 9s"),
            mode="enum",
        )
        # 15 outs twice (9 hearts + 3 aces + 3 kings): rule-of-4 says ~54%,
        # and exact enumeration should land right there.
        self.assertAlmostEqual(r.players[0].equity, 0.5414, delta=0.002)

    def test_board_locked_tie(self):
        # Board plays for everyone: royal on board.
        r = calculate_equity(
            ["2c2d", "7s8s"],
            board=cards_from_str("Ah Kh Qh Jh Th"),
            mode="enum",
        )
        self.assertAlmostEqual(r.players[0].equity, 0.5, places=9)
        self.assertAlmostEqual(r.players[0].tie, 1.0, places=9)
        self.assertAlmostEqual(r.players[0].win, 0.0, places=9)

    def test_exact_range_vs_range_on_turn(self):
        r = calculate_equity(
            ["QQ+", "AKs"],
            board=cards_from_str("2c 7d 9s 3h"),
            mode="enum",
        )
        self.assertEqual(r.mode, "enumeration")
        # Pairs crush unimproved AK high on a blank board.
        self.assertGreater(r.players[0].equity, 0.85)


class TestMonteCarlo(unittest.TestCase):
    def _mc(self, ranges, expect, tol=0.015, trials=120_000, board=""):
        r = calculate_equity(
            ranges,
            board=cards_from_str(board),
            mode="mc",
            trials=trials,
            seed=1234,
        )
        for got, want in zip((p.equity for p in r.players), expect):
            self.assertAlmostEqual(got, want, delta=tol)
        self.assertAlmostEqual(sum(p.equity for p in r.players), 1.0, places=9)
        return r

    def test_aa_vs_kk_preflop(self):
        # Known value: AA ~81.9% vs KK preflop.
        self._mc(["AA", "KK"], [0.819, 0.181])

    def test_ako_vs_22_race(self):
        # Known value: 22 ~52-53% vs AKo.
        self._mc(["AKo", "22"], [0.473, 0.527])

    def test_aks_vs_qq(self):
        # Known value: QQ ~54% vs AKs.
        self._mc(["AKs", "QQ"], [0.46, 0.54])

    def test_three_way(self):
        # Published three-way values: roughly 66.7 / 17.7 / 15.5.
        r = self._mc(
            ["AA", "KK", "QQ"],
            [0.667, 0.177, 0.155],
            tol=0.02,
        )
        self.assertEqual(len(r.players), 3)

    def test_range_vs_random(self):
        # A strong range must beat a random hand comfortably.
        r = calculate_equity(
            ["QQ+, AKs, AKo", "random"],
            mode="mc", trials=80_000, seed=7,
        )
        # Combo-weighted average of known matchups puts this near 74.5%.
        self.assertAlmostEqual(r.players[0].equity, 0.745, delta=0.02)

    def test_ci_reported(self):
        r = calculate_equity(["AA", "KK"], mode="mc", trials=50_000, seed=1)
        self.assertIsNotNone(r.players[0].ci95)
        self.assertLess(r.players[0].ci95, 0.01)

    def test_dead_cards_shift_equity(self):
        # Removing two kings from the deck hurts KK's redraw vs AA... KK holds
        # both kings itself; instead remove AA's outs? Use flush-draw example:
        # AhKh on two-heart flop loses equity when two hearts are dead.
        base = calculate_equity(
            ["AhKh", "QcQd"], board=cards_from_str("2h 7h 9s"),
            mode="enum",
        )
        drier = calculate_equity(
            ["AhKh", "QcQd"], board=cards_from_str("2h 7h 9s"),
            dead=cards_from_str("3h 4h"), mode="enum",
        )
        self.assertLess(drier.players[0].equity, base.players[0].equity)


class TestValidation(unittest.TestCase):
    def test_player_count_bounds(self):
        with self.assertRaises(EquityError):
            calculate_equity(["AA"])
        with self.assertRaises(EquityError):
            calculate_equity(["AA"] * 7)

    def test_board_conflict_with_range(self):
        with self.assertRaises(EquityError):
            calculate_equity(
                ["AhAd", "KK"], board=cards_from_str("Ah 2c 3d")
            )

    def test_board_too_long(self):
        with self.assertRaises(EquityError):
            calculate_equity(
                ["AA", "KK"], board=cards_from_str("2c 3c 4c 5c 6c 7c")
            )


class TestAutoModeSelection(unittest.TestCase):
    def test_small_spot_auto_enumerates(self):
        r = calculate_equity(
            ["AhAd", "KhKd"], board=cards_from_str("2c 7d 9s 3h"),
        )
        self.assertEqual(r.mode, "enumeration")

    def test_huge_spot_auto_samples(self):
        r = calculate_equity(["random", "random"], trials=5_000, seed=2)
        self.assertEqual(r.mode, "monte_carlo")


if __name__ == "__main__":
    unittest.main()
