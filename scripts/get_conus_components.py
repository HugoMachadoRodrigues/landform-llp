"""Download CONUS SSURGO component table (mukey, muacres, cokey, comppct_r, rv landform, rv landscape) state by state."""
import sys, time
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
from sda import sda

STATES = "AL AZ AR CA CO CT DE FL GA ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split()
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
for st in STATES:
    f = out / f"components_{st}.parquet"
    if f.exists(): continue
    q = f"""
    SELECT l.areasymbol, mu.mukey, mu.muacres, c.cokey, c.compname, c.comppct_r, c.majcompflag,
           g.geomfname AS landform, s.geomfname AS landscape
    FROM legend l JOIN mapunit mu ON mu.lkey = l.lkey
    JOIN component c ON c.mukey = mu.mukey
    LEFT JOIN cogeomordesc g ON g.cokey = c.cokey AND g.geomftname = 'Landform' AND g.rvindicator = 'Yes'
    LEFT JOIN cogeomordesc s ON s.cokey = c.cokey AND s.geomftname = 'Landscape' AND s.rvindicator = 'Yes'
    WHERE l.areatypename = 'Non-MLRA Soil Survey Area' AND LEFT(l.areasymbol, 2) = '{st}'"""
    for attempt in range(3):
        try:
            head, rows = sda(q, timeout=600); break
        except Exception as e:
            print(st, "retry", attempt, e, flush=True); time.sleep(10)
    else:
        print(st, "FAILED", flush=True); continue
    df = pd.DataFrame(rows, columns=head).drop_duplicates("cokey")
    df.to_parquet(f); print(st, len(df), flush=True)
