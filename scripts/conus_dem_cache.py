"""Download all 3DEP seamless 1-arcsec (~30 m) tiles over CONUS from Planetary Computer into a local cache,
then build a VRT (dem30.vrt) over them.  usage: conus_dem_cache.py OUT_DIR [N_THREADS]"""
import sys, subprocess, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests, planetary_computer as pc, pystac_client

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); nt = int(sys.argv[2]) if len(sys.argv) > 2 else 12
cat = pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1")
items = list(cat.search(collections=["3dep-seamless"], bbox=[-125, 24, -66.5, 49.5], query={"gsd": {"eq": 30}}).items())
print(len(items), "tiles", flush=True)

def get(it):
    f = out / f"{it.id}.tif"
    if f.exists() and f.stat().st_size > 0: return "skip"
    for k in range(5):
        try:
            href = pc.sign(it.assets["data"].href)
            with requests.get(href, stream=True, timeout=300) as r:
                r.raise_for_status(); tmp = f.with_suffix(".part")
                with open(tmp, "wb") as fh:
                    for ch in r.iter_content(1 << 22): fh.write(ch)
            tmp.rename(f); return "ok"
        except Exception as e:
            time.sleep(5 * (k + 1)); err = e
    return f"FAILED {it.id}: {err}"

t0 = time.time(); n = 0
with ThreadPoolExecutor(nt) as ex:
    for fut in as_completed([ex.submit(get, it) for it in items]):
        n += 1; r = fut.result()
        if r.startswith("FAILED") or n % 50 == 0: print(f"{n}/{len(items)} {time.time()-t0:.0f}s {r}", flush=True)
files = sorted(str(p) for p in out.glob("*.tif"))
subprocess.run(["gdalbuildvrt", str(out / "dem30.vrt")] + files, check=True, capture_output=True)
print("vrt with", len(files), "tiles", flush=True)
