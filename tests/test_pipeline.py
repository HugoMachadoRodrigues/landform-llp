"""End-to-end test: the paper's scripts on a small synthetic survey area (CPU, about 2 minutes).

make_synthetic -> features.py -> train.py (llp, dominant) -> dsmart.py -> evaluate.py
Set SKIP_PIPELINE_TEST=1 to skip it (e.g. `make test-fast`).
"""
import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
import numpy as np, pandas as pd, rasterio
from _paths import ROOT

PY = sys.executable
TRAIN = ["--iters", "20", "--tile", "128", "--batch", "4", "--block_km", "0.8", "--pct", "mu_group_pct_v3.csv"]


@unittest.skipIf(os.environ.get("SKIP_PIPELINE_TEST"), "SKIP_PIPELINE_TEST set")
class TestPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); cls.d = Path(cls.tmp.name) / "aoi"
        env = {**os.environ, "FORCE_CPU": "1"}
        def run(*args):
            r = subprocess.run([PY, "-W", "ignore", *map(str, args)], cwd=ROOT, env=env, capture_output=True, text=True)
            if r.returncode != 0: raise RuntimeError(f"{args[0]} failed:\n{r.stdout[-2000:]}\n{r.stderr[-4000:]}")
            return r.stdout
        run(ROOT / "examples/synthetic/make_synthetic.py", cls.d, "--size", "300")
        run(ROOT / "scripts/features.py", cls.d)
        for m in ("llp", "dominant"):
            run(ROOT / "scripts/train.py", cls.d, m, cls.d / "runs" / m, *TRAIN)
        run(ROOT / "scripts/dsmart.py", cls.d, cls.d / "runs/dsmart", "--block_km", "0.8", "--pct", "mu_group_pct_v3.csv",
            "--n_real", "3", "--px_per_sample", "50")
        cls.eval_out = run(ROOT / "scripts/evaluate.py", cls.d, *(cls.d / "runs" / m for m in ("llp", "dominant", "dsmart")))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_covariate_stack(self):
        with rasterio.open(self.d / "covariates.tif") as s:
            self.assertEqual(s.count, 14)
            self.assertIn("depr_depth", s.descriptions)
            self.assertTrue(np.isfinite(s.read(1)).all())

    def test_bag_raster_covers_the_polygons(self):
        with rasterio.open(self.d / "bags.tif") as s: B = s.read(1)
        bags = pd.read_csv(self.d / "bags.csv")
        self.assertGreater((B > 0).mean(), 0.99)
        self.assertTrue(set(np.unique(B[B > 0])) <= set(bags.bag))

    def test_probabilities_are_distributions(self):
        for m in ("llp", "dominant", "dsmart"):
            with rasterio.open(self.d / "runs" / m / "prob.tif") as s: P = s.read()
            meta = json.load(open(self.d / "runs" / m / "meta.json"))
            self.assertEqual(P.shape[0], len(meta["classes"]))
            self.assertTrue(np.allclose(P.sum(0)[P.sum(0) > 0], 1.0, atol=1e-3), m)

    def test_same_spatial_split_for_every_method(self):
        t = [np.load(self.d / "runs" / m / "bag_test.npy") for m in ("llp", "dominant", "dsmart")]
        self.assertTrue((t[0] == t[1]).all() and (t[0] == t[2]).all())
        self.assertTrue(t[0][1:].any() and not t[0][1:].all())     # some, not all, polygons are held out

    def test_evaluation_table(self):
        self.assertIn("tvd_hard_multi", self.eval_out)
        csvs = list(self.d.glob("runs/eval_*.csv")) + list((self.d / "runs").glob("*.csv"))
        df = pd.concat(pd.read_csv(f) for f in csvs if "tvd_hard" in open(f).readline())
        for col in ("pure_acc", "tvd_soft", "tvd_hard", "tvd_hard_multi", "constrained_acc"):
            self.assertTrue(df[col].between(0, 1).all(), col)


if __name__ == "__main__":
    unittest.main()
