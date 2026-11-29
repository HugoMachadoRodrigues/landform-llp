"""Download SSURGO map-unit polygons and landform-group proportions for one survey area via SDA."""
import sys, csv, json
from pathlib import Path
import geopandas as gpd, pandas as pd
from shapely import wkt
sys.path.insert(0, str(Path(__file__).parent))
from sda import sda
from legend import classify, resolve

def polygons(area):
    head, rows = sda(f"SELECT mukey, mupolygongeo.STAsText() AS wkt FROM mupolygon WHERE areasymbol = '{area}'")
    df = pd.DataFrame(rows, columns=head)
    return gpd.GeoDataFrame(df[["mukey"]], geometry=df["wkt"].map(wkt.loads), crs="EPSG:4326")

def components(area):
    q = f"""
    SELECT mu.mukey, c.cokey, c.compname, c.comppct_r, c.compkind, g.geomfname AS landform, s.geomfname AS landscape
    FROM legend l JOIN mapunit mu ON mu.lkey = l.lkey
    JOIN component c ON c.mukey = mu.mukey
    LEFT JOIN cogeomordesc g ON g.cokey = c.cokey AND g.geomftname = 'Landform' AND g.rvindicator = 'Yes'
    LEFT JOIN cogeomordesc s ON s.cokey = c.cokey AND s.geomftname = 'Landscape' AND s.rvindicator = 'Yes'
    WHERE l.areasymbol = '{area}'"""
    head, rows = sda(q)
    return pd.DataFrame(rows, columns=head)

def proportions(comp, legend="v2"):
    comp = comp.copy()
    comp["comppct_r"] = pd.to_numeric(comp["comppct_r"], errors="coerce").fillna(0)
    comp = comp.drop_duplicates("cokey")
    if legend == "v1":
        comp["group"] = comp["landform"].map(lambda t: classify(t) if isinstance(t, str) and t else "UNK")
    else:
        comp["group"] = [resolve(lf, ls)[0] for lf, ls in zip(comp["landform"], comp.get("landscape"))]
    p = comp.pivot_table(index="mukey", columns="group", values="comppct_r", aggfunc="sum", fill_value=0)
    return p

if __name__ == "__main__":
    area, out = sys.argv[1], Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    if not (out / "mupolygon.gpkg").exists():
        gdf = polygons(area); gdf.to_file(out / "mupolygon.gpkg", driver="GPKG")
        print(f"{area}: {len(gdf)} polygons, {gdf.mukey.nunique()} map units")
    comp = components(area); comp.to_csv(out / "components.csv", index=False)
    proportions(comp, "v1").to_csv(out / "mu_group_pct.csv")          # landform-only legend
    p = proportions(comp, "v2"); p.to_csv(out / "mu_group_pct_v2.csv")  # landscape-aware legend
    print(f"{area}: {len(comp)} component rows; v2 group shares (% of summed comppct):")
    print((p.sum() / p.values.sum() * 100).round(1).sort_values(ascending=False).to_string())

# ---------------------------------------------------------------------------
# Legend v3: hierarchy-aware resolution of components with several representative landform records.
def components_v3(area):
    q = f"""
    SELECT mu.mukey, c.cokey, c.compname, c.comppct_r, g.geomfeatid, g.existsonfeat, g.geomfname AS landform,
           s.geomfname AS landscape
    FROM legend l JOIN mapunit mu ON mu.lkey = l.lkey
    JOIN component c ON c.mukey = mu.mukey
    LEFT JOIN cogeomordesc g ON g.cokey = c.cokey AND g.geomftname = 'Landform' AND g.rvindicator = 'Yes'
    LEFT JOIN cogeomordesc s ON s.cokey = c.cokey AND s.geomftname = 'Landscape' AND s.rvindicator = 'Yes'
    WHERE l.areasymbol = '{area}'"""
    head, rows = sda(q)
    return pd.DataFrame(rows, columns=head)

def proportions_v3(comp):
    from legend import resolve_records
    comp = comp.copy(); comp["comppct_r"] = pd.to_numeric(comp["comppct_r"], errors="coerce").fillna(0)
    rows = []
    for ck, x in comp.groupby("cokey", sort=False):
        recs = list({(f, o, lf) for f, o, lf in zip(x.geomfeatid, x.existsonfeat, x.landform) if isinstance(lf, str) and lf})
        ls = next((v for v in x.landscape if isinstance(v, str) and v), None)
        rows.append((x.mukey.iloc[0], x.comppct_r.iloc[0], resolve_records(recs, ls)[0]))
    d = pd.DataFrame(rows, columns=["mukey", "comppct_r", "group"])
    d.loc[d.group == "ANTH", "group"] = "OTHER"
    return d.pivot_table(index="mukey", columns="group", values="comppct_r", aggfunc="sum", fill_value=0)
