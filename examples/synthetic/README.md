# Synthetic example

A 6 × 6 km survey area at 10 m whose true landforms are known, written in the same format as a real pilot, so that
the paper's scripts run on it unchanged and placement, not only composition, can be scored.

```bash
bash examples/synthetic/run_demo.sh demo_out 300     # or: make demo
python examples/synthetic/concept_figure.py demo_out # docs/img/llp_concept.png
```

| File | Role |
|---|---|
| `make_synthetic.py` | DEM, map-unit polygons (Voronoi cells grouped by setting), map-unit composition rounded to 5 %, hidden truth |
| `run_demo.sh` | make_synthetic → features → train (llp, dominant) → dsmart → evaluate → report |
| `report.py` | composition error and placement (AUC against the truth) on held-out mixed polygons; `docs/img/synthetic_demo.png` |
| `concept_figure.py` | one polygon, the label, both models' predictions and the bag means; `docs/img/llp_concept.png` |
| `expected_placement.csv` | reference output of `report.py` (300 iterations, CPU) |

The landscape:

| Setting | Map unit | Composition (survey) |
|---|---:|---|
| till plain with closed depressions | 9001 | 75 % GL_TILL, 25 % WET |
| meandering valley: floodplain and a terrace step | 9002 | 50 % FLU_FP, 35 % FLU_TR, 10 % GL_TILL, 5 % UPL |
| rolling hills | 9003 | 95 % UPL, 5 % FLU_TR |

Training runs on CPU with `--tile 128 --batch 8 --block_km 1.5` (4 × 4 blocks, 20 % held out). Expect about
6 minutes per network on a laptop CPU; with `FORCE_CPU=` unset a GPU or Apple MPS is used.
