"""Line coverage of the pipeline code, with the standard-library `trace` module (no extra packages needed).

usage: python tools/coverage_report.py [OUT_MD]

1. runs the unit tests in-process under trace;
2. runs the pipeline scripts in-process under trace on a small synthetic area
   (make_synthetic -> features -> train llp/dominant -> dsmart -> evaluate), exactly as tests/test_pipeline.py does;
3. writes a Markdown table (default docs/coverage.md) with executed / executable lines per file.
CI computes the same with pytest-cov (.github/workflows/tests.yml).
"""
import io, os, runpy, sys, tempfile, trace, unittest, contextlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; SCRIPTS = ROOT / "scripts"
sys.path[:0] = [str(SCRIPTS), str(ROOT / "tests")]
os.environ.update(FORCE_CPU="1", SKIP_PIPELINE_TEST="1")
FILES = ["legend.py", "get_ssurgo.py", "conus_common.py", "features.py", "train.py", "dsmart.py", "evaluate.py"]
tracer = trace.Trace(count=True, trace=False, ignoredirs=[sys.prefix, sys.exec_prefix])

def run_script(path, *args):
    old = sys.argv; sys.argv = [str(path), *map(str, args)]
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            tracer.runfunc(runpy.run_path, str(path), run_name="__main__")
    finally:
        sys.argv = old

# 1. unit tests
# test discovery imports the modules, so it runs under the tracer too (module-level definitions count as executed)
tracer.runfunc(lambda: unittest.TextTestRunner(stream=io.StringIO()).run(unittest.defaultTestLoader.discover(str(ROOT / "tests"))))
# 2. pipeline on a synthetic area
with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp) / "aoi"; os.chdir(ROOT)
    run_script(ROOT / "examples/synthetic/make_synthetic.py", d, "--size", "300")
    run_script(SCRIPTS / "features.py", d)
    for m in ("llp", "dominant"):
        run_script(SCRIPTS / "train.py", d, m, d / "runs" / m, "--iters", "20", "--tile", "128", "--batch", "4",
                   "--block_km", "0.8", "--pct", "mu_group_pct_v3.csv")
    run_script(SCRIPTS / "dsmart.py", d, d / "runs/dsmart", "--block_km", "0.8", "--pct", "mu_group_pct_v3.csv",
               "--n_real", "3", "--px_per_sample", "50")
    run_script(SCRIPTS / "evaluate.py", d, d / "runs/llp", d / "runs/dominant", d / "runs/dsmart")

# 3. report
counts = tracer.results().counts
rows, tot_e, tot_x = [], 0, 0
for f in FILES:
    path = str(SCRIPTS / f)
    exe = set(trace._find_executable_linenos(path))
    hit = {ln for (fn, ln), c in counts.items() if fn == path and c > 0} & exe
    rows.append((f, len(hit), len(exe))); tot_e += len(hit); tot_x += len(exe)
out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs/coverage.md"
lines = ["# Test coverage", "", "Line coverage measured by `tools/coverage_report.py` (standard-library `trace`): unit tests plus the",
         "end-to-end pipeline on a synthetic area. Scripts that need network access or the full CONUS data",
         "(SDA queries, 3DEP and gNATSGO downloads, CONUS tiling and training) are not exercised here.", "",
         "| File | Lines run | Executable lines | Coverage |", "|---|---:|---:|---:|"]
lines += [f"| `scripts/{f}` | {h} | {x} | {100 * h / x:.0f}% |" for f, h, x in rows]
lines += [f"| **Total** | **{tot_e}** | **{tot_x}** | **{100 * tot_e / tot_x:.0f}%** |", ""]
out.write_text("\n".join(lines)); print("\n".join(lines))
