"""Regenerate docs/legend.md from the released data tables and the legend code.

usage: python tools/make_docs_tables.py
"""
import sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "scripts"))
from legend import EXACT, LANDSCAPE, RULES  # noqa: E402

area = pd.read_csv(ROOT / "data/legend/conus_group_area.csv", index_col="group")
cw = pd.read_csv(ROOT / "data/legend/landform_crosswalk.csv")
COLOR = {"COAST": "1f78b4", "EOL": "e6c86e", "FLU_FP": "33a02c", "FLU_TR": "66c2a5", "GL_FLU": "a6cee3", "GL_TILL": "b2df8a",
         "KARST": "c51b7d", "LAC": "6a3d9a", "MASS": "e31a1c", "MTN": "7f3b08", "PIED": "fdae61", "PLAIN": "f6e8c3",
         "TAB": "bf812d", "UPL": "d9d9d9", "VOLC": "000000", "WET": "01665e"}
CODE = {g: i + 1 for i, g in enumerate(sorted(COLOR))}        # band order of the released map = alphabetical
from PIL import Image  # noqa: E402
(ROOT / "docs/img/swatch").mkdir(parents=True, exist_ok=True)
for g, h in COLOR.items():
    Image.new("RGB", (14, 14), tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))).save(ROOT / f"docs/img/swatch/{g}.png")

L = ["# Landform legend", "",
     "Sixteen modelled groups, plus OTHER (unmatched and anthropogenic terms) and UNK (no landform term), which are not",
     "modelled. Area shares are percentages of total CONUS SSURGO component area (map-unit acres × `comppct_r`),",
     "UNK included, under the three legend versions (see [method.md](method.md#1-labels-from-soil-components-to-map-unit-composition)).",
     "`Code` is the value of the group in the released map (0 = no data or water).", "",
     "| Code | Group | Colour | Description | Terms | v1 (%) | v2 (%) | v3 (%) |", "|---:|---|---|---|---:|---:|---:|---:|"]
for g, r in area.iterrows():
    sw = f"![{g}](img/swatch/{g}.png)" if g in COLOR else ""
    L.append(f"| {CODE.get(g, '–')} | `{g}` | {sw} | {r.description} | {r.n_terms} | {r.v1:.2f} | {r.v2:.2f} | {r.v3:.2f} |")
L += ["", "## Ordered rules", "", "Exact-term overrides are checked first, then the keyword rules in this order; the first match wins.", "",
      "| # | Keyword pattern (regular expression) | Group |", "|---:|---|---|"]
for i, (pat, g) in enumerate(RULES, 1):
    L.append(f"| {i} | `{pat.replace(chr(124), chr(92) + chr(124))}` | {g or 'COAST if a coastal keyword is present, else WET'} |")
L += ["", f"<details><summary>{len(EXACT)} exact-term overrides</summary>", "", "| Term | Group |", "|---|---|"]
L += [f"| {t} | {g} |" for t, g in sorted(EXACT.items())] + ["", "</details>", "",
      f"<details><summary>{len(LANDSCAPE)} genetic landscape terms (v2 and v3)</summary>", "", "| Landscape term | Group |", "|---|---|"]
L += [f"| {t} | {g} |" for t, g in sorted(LANDSCAPE.items())] + ["", "</details>", "", "## All 394 landform terms", "",
      "Number of components and CONUS acres using each term as a representative landform.", ""]
for g, sub in cw.sort_values("acres", ascending=False).groupby("group", sort=False):
    L += [f"<details><summary><b>{g}</b> — {len(sub)} terms</summary>", "", "| Term | Components | Acres |", "|---|---:|---:|"]
    L += [f"| {r.landform_term} | {int(r.n_comp):,} | {r.acres:,.0f} |" for r in sub.itertuples()] + ["", "</details>", ""]
(ROOT / "docs/legend.md").write_text("\n".join(L)); print("docs/legend.md:", len(L), "lines")
