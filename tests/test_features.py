"""Terrain covariates on surfaces with known answers."""
import unittest
import numpy as np
import _paths  # noqa: F401
from features import disk_mean, terrain


class TestTerrain(unittest.TestCase):
    def setUp(self):
        y, x = np.mgrid[0:120, 0:120].astype("float32")
        self.res = 10.0
        self.plane = 0.1 * x * self.res                           # 10 % grade towards the east

    def test_slope_of_a_plane(self):
        t = terrain(self.plane, self.res)
        inner = (slice(10, -10), slice(10, -10))
        self.assertTrue(np.allclose(t["slope"][inner], np.degrees(np.arctan(0.1)), atol=1e-3))

    def test_curvature_and_tpi_vanish_on_a_plane(self):
        t = terrain(self.plane, self.res)
        inner = (slice(40, -40), slice(40, -40))
        for k in ("curv_prof", "curv_plan", "tpi_50m", "tpi_250m"):
            self.assertLess(np.abs(t[k][inner]).max(), 1e-3, k)

    def test_relief_is_the_window_range(self):
        t = terrain(self.plane, self.res)
        # a 250 m half-width window spans 51 px = 50 steps of 1 m elevation (0.1 grade x 10 m)
        self.assertAlmostEqual(float(t["relief_250m"][60, 60]), 50.0, places=3)

    def test_closed_depression_has_negative_tpi(self):
        y, x = np.mgrid[0:120, 0:120].astype("float32")
        z = 100 - 3 * np.exp(-((x - 60) ** 2 + (y - 60) ** 2) / 50)
        t = terrain(z, self.res)
        # the 50 m window still sits inside the 3 m deep pit; the 250 m window sees almost its full depth
        self.assertLess(t["tpi_50m"][60, 60], 0.0)
        self.assertLess(t["tpi_250m"][60, 60], -2.5)
        self.assertLess(t["tpi_250m"][60, 60], t["tpi_50m"][60, 60])

    def test_disk_mean_preserves_constants(self):
        a = np.full((50, 50), 7.0, "float32")
        self.assertTrue(np.allclose(disk_mean(a, 5), 7.0))
        self.assertTrue(np.allclose(disk_mean(a, 20), 7.0))


if __name__ == "__main__":
    unittest.main()
