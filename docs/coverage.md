# Test coverage

Line coverage measured by `tools/coverage_report.py` (standard-library `trace`): unit tests plus the
end-to-end pipeline on a synthetic area. Scripts that need network access or the full CONUS data
(SDA queries, 3DEP and gNATSGO downloads, CONUS tiling and training) are not exercised here.

| File | Lines run | Executable lines | Coverage |
|---|---:|---:|---:|
| `scripts/legend.py` | 113 | 127 | 89% |
| `scripts/get_ssurgo.py` | 30 | 52 | 58% |
| `scripts/conus_common.py` | 23 | 31 | 74% |
| `scripts/features.py` | 59 | 60 | 98% |
| `scripts/train.py` | 118 | 129 | 91% |
| `scripts/dsmart.py` | 69 | 70 | 99% |
| `scripts/evaluate.py` | 45 | 46 | 98% |
| **Total** | **457** | **515** | **89%** |
