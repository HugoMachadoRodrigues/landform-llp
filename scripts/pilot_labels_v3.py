"""Legend v3 compositions for the pilot survey areas -> data/pilot/{A}/mu_group_pct_v3.csv (and components_v3.csv)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from get_ssurgo import components_v3, proportions_v3
for A in sys.argv[1:]:
    d = Path(f"data/pilot/{A}"); c = components_v3(A); c.to_csv(d / "components_v3.csv", index=False)
    p = proportions_v3(c); p.to_csv(d / "mu_group_pct_v3.csv")
    print(A, len(c), "rows;", (p.sum() / p.values.sum() * 100).round(1).sort_values(ascending=False).head(6).to_dict(), flush=True)
