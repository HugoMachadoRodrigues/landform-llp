"""Download every representative (rvindicator='Yes') landform record, with its hierarchy fields, for CONUS components
that have more than one representative landform. Used to audit and resolve multi-record components.

usage: get_multi_landforms.py OUT_DIR
Writes OUT_DIR/multi_landform_{ST}.parquet with cokey, geomfeatid, existsonfeat, landform, landscape.
"""
import sys, time
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
from sda import sda

STATES = "AL AZ AR CA CO CT DE FL GA ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split()
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
for st in STATES:
    f = out / f"multi_landform_{st}.parquet"
    if f.exists(): continue
    q = f"""
    SELECT c.cokey, g.geomfeatid, g.existsonfeat, g.geomfname AS landform
    FROM legend l JOIN mapunit mu ON mu.lkey = l.lkey JOIN component c ON c.mukey = mu.mukey
    JOIN cogeomordesc g ON g.cokey = c.cokey AND g.geomftname = 'Landform' AND g.rvindicator = 'Yes'
    WHERE l.areatypename = 'Non-MLRA Soil Survey Area' AND LEFT(l.areasymbol, 2) = '{st}'
      AND c.cokey IN (SELECT cokey FROM cogeomordesc WHERE geomftname = 'Landform' AND rvindicator = 'Yes'
                      GROUP BY cokey HAVING COUNT(DISTINCT geomfname) > 1)"""
    for attempt in range(3):
        try:
            head, rows = sda(q, timeout=600); break
        except Exception as e:
            print(st, "retry", attempt, e, flush=True); time.sleep(10)
    else:
        print(st, "FAILED", flush=True); continue
    pd.DataFrame(rows, columns=head).to_parquet(f); print(st, len(rows), flush=True)
print("MULTI DONE", flush=True)
