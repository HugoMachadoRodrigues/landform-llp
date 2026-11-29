"""Map-unit compositions from component tables (no double counting, v3 hierarchy) and CONUS label loading."""
import tempfile, unittest
from pathlib import Path
import numpy as np, pandas as pd
import _paths  # noqa: F401
from get_ssurgo import proportions, proportions_v3
from conus_common import Split, load_labels


def components():
    # map unit 1: 80 % till-plain flats + 20 % depressions; the depression component carries two landform records
    # (depressions on rims), which a naive join would count twice.
    return pd.DataFrame({
        "mukey":      [1, 1, 1, 2, 2],
        "cokey":      [11, 12, 12, 21, 22],
        "comppct_r":  [80, 20, 20, 60, 40],
        "geomfeatid": ["1", "1", "2", "1", "1"],
        "existsonfeat": [None, "2", None, None, None],
        "landform":   ["flats", "depressions", "rims", "flood plains", None],
        "landscape":  ["till plains", "till plains", "till plains", None, None],
    })


class TestProportions(unittest.TestCase):
    def test_each_component_counts_once(self):
        p = proportions(components(), "v2")
        self.assertEqual(p.loc[1].sum(), 100)                     # not 120: duplicated cokey rows are dropped
        self.assertEqual(p.loc[2, "UNK"], 40)                     # component without landform term

    def test_v3_uses_the_hierarchy(self):
        p = proportions_v3(components())
        self.assertEqual(p.loc[1, "GL_TILL"], 80)                 # flats inherit the till-plain landscape
        self.assertEqual(p.loc[1, "WET"], 20)                     # depressions (on rims) -> most specific record
        self.assertEqual(p.loc[1].sum(), 100)
        self.assertEqual(p.loc[2, "FLU_FP"], 60)


class TestLoadLabels(unittest.TestCase):
    def test_composition_is_normalised_over_known_groups(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "pct.csv"
            pd.DataFrame({"mukey": [5, 6], "GL_TILL": [60, 10], "WET": [20, 0], "OTHER": [0, 0], "UNK": [20, 90]}).to_csv(f, index=False)
            classes, idx, Q, W = load_labels(f, min_known=0.5)
            self.assertEqual(classes, ["GL_TILL", "WET"])         # UNK and OTHER are not modelled
            q5 = Q[idx[5]]; self.assertAlmostEqual(q5.sum(), 1.0, places=6); self.assertAlmostEqual(q5[0], 0.75, places=6)
            self.assertAlmostEqual(W[idx[5]], 0.8, places=6)      # known fraction kept as label weight
            self.assertEqual(W[idx[6]], 0.0)                      # mostly undescribed map unit -> no training weight
            self.assertTrue((Q[0] == 0).all() and W[0] == 0)      # row 0 = unknown map unit


class TestSplit(unittest.TestCase):
    def test_split_is_deterministic_and_has_the_requested_size(self):
        a, b = Split(25, 0.2, 0), Split(25, 0.2, 0)
        self.assertTrue((a.is_test == b.is_test).all())
        self.assertAlmostEqual(a.is_test.mean(), 0.2, delta=0.01)
        self.assertFalse((Split(25, 0.2, 1).is_test == a.is_test).all())

    def test_points_in_the_same_block_share_the_flag(self):
        s = Split(25, 0.2, 0)
        x0, y0 = -2.4e6 + 25_000 * 40 + 100, 0.2e6 + 25_000 * 30 + 100
        self.assertEqual(s.block(x0, y0), s.block(x0 + 24_000, y0 + 24_000))
        self.assertEqual(bool(s.test(x0, y0)), bool(s.test(x0 + 24_000, y0 + 24_000)))
        self.assertNotEqual(s.block(x0, y0), s.block(x0 + 25_000, y0))


if __name__ == "__main__":
    unittest.main()
