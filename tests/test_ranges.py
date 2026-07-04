import unittest

from pokereq.ranges import RangeError, parse_range, range_matrix, combo_cell


class TestRangeParsing(unittest.TestCase):
    def n(self, text):
        return len(parse_range(text))

    def test_combo_counts(self):
        self.assertEqual(self.n("AA"), 6)
        self.assertEqual(self.n("AKs"), 4)
        self.assertEqual(self.n("AKo"), 12)
        self.assertEqual(self.n("AK"), 16)
        self.assertEqual(self.n("QQ+"), 18)          # QQ KK AA
        self.assertEqual(self.n("TT-77"), 24)        # 4 pairs
        self.assertEqual(self.n("77-TT"), 24)        # either order
        self.assertEqual(self.n("A2s+"), 48)         # 12 suited aces
        self.assertEqual(self.n("KTo+"), 36)         # KTo KJo KQo
        self.assertEqual(self.n("QJ+"), 16)          # QJ only (J climbs to Q-1)
        self.assertEqual(self.n("T7s-T3s"), 20)      # 5 suited tens
        self.assertEqual(self.n("AhKd"), 1)
        self.assertEqual(self.n("random"), 1326)

    def test_overlap_dedup(self):
        # AK includes AKs; union must not double-count.
        self.assertEqual(self.n("AKs, AK"), 16)
        self.assertEqual(self.n("QQ+, KK+, AA"), 18)

    def test_comma_and_space_separated(self):
        self.assertEqual(self.n("AA,KK QQ , JJ"), 24)

    def test_case_insensitive(self):
        self.assertEqual(self.n("aks"), 4)
        self.assertEqual(self.n("ahkd"), 1)

    def test_normalizes_reversed_ranks(self):
        self.assertEqual(sorted(parse_range("KAs")), sorted(parse_range("AKs")))

    def test_both_flavor_dash(self):
        self.assertEqual(self.n("AQ-AT"), 48)  # AQ AJ AT, 16 each

    def test_errors(self):
        for bad in ["", "  ", "ZZ", "AKx", "T7s-93s", "AhAh", "A"]:
            with self.assertRaises((RangeError, ValueError), msg=bad):
                parse_range(bad)

    def test_matrix_weights(self):
        m = range_matrix(parse_range("AA, AKs, AhKd"))
        self.assertEqual(m["AA"], 1.0)
        self.assertEqual(m["AKs"], 1.0)
        self.assertAlmostEqual(m["AKo"], 1 / 12)

    def test_combo_cell(self):
        combos = parse_range("AhKd")
        self.assertEqual(combo_cell(combos[0]), "AKo")
        combos = parse_range("AhKh")
        self.assertEqual(combo_cell(combos[0]), "AKs")


if __name__ == "__main__":
    unittest.main()
