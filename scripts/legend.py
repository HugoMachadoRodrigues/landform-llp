"""Harmonize SSURGO landform terms (cogeomordesc, geomftname='Landform') into genetic process groups.

Rules are ordered: the first matching rule wins. Exact-term overrides are checked before keyword rules.
"""
import csv, re, sys
from collections import defaultdict

GROUPS = {
    "FLU_FP":  "Fluvial: floodplains, channels and drainageways",
    "FLU_TR":  "Fluvial: stream terraces",
    "PIED":    "Piedmont: alluvial fans and pediments",
    "LAC":     "Lacustrine and playa",
    "GL_TILL": "Glacial: till and moraines",
    "GL_FLU":  "Glaciofluvial: outwash and ice-contact",
    "EOL":     "Eolian: dunes, sand sheets, loess",
    "COAST":   "Coastal and marine",
    "WET":     "Depressions and wetlands",
    "UPL":     "Erosional uplands: hills, ridges, hillslopes",
    "MTN":     "Mountains",
    "TAB":     "Tablelands, structural forms and scarps",
    "PLAIN":   "Plains and flats (undifferentiated)",
    "VOLC":    "Volcanic",
    "MASS":    "Mass movement",
    "KARST":   "Karst",
    "ANTH":    "Anthropogenic",
}

EXACT = {
    # generic terms that keyword rules would misplace
    "flats": "PLAIN", "plains": "PLAIN", "coastal plains": "COAST", "valleys": "FLU_FP",
    "valley floors": "FLU_FP", "valley flats": "FLU_FP", "drainageways": "FLU_FP", "draws": "FLU_FP",
    "coves": "FLU_FP", "canyons": "FLU_FP", "gorges": "FLU_FP", "arroyos": "FLU_FP", "river valleys": "FLU_FP",
    "mountain valleys": "MTN", "valley sides": "UPL", "flatwoods": "COAST", "pocosins": "WET",
    "carolina bays": "WET", "basin floors": "LAC", "basin-floor remnants": "LAC", "bolsons": "PIED",
    "colluvial aprons": "MASS", "talus slopes": "MASS", "avalanche chutes": "MTN",
    "glacial-valley walls": "MTN", "glacial-valley floors": "GL_FLU", "cirques": "MTN",
    "cirque headwalls": "MTN", "cirque floors": "MTN", "canyon walls": "TAB", "islands": "COAST",
    "lakes": "LAC", "streams": "FLU_FP", "intermittent streams": "FLU_FP", "toes": "MASS",
    "benches": "TAB", "ledges": "TAB", "rims": "TAB", "breaks": "TAB", "bluffs": "TAB",
    "erosion remnants": "TAB", "spurs": "UPL", "seeps": "WET", "hummocks": "UPL",
    "patterned ground": "PLAIN", "bars": "FLU_FP", "point bars": "FLU_FP", "deltas": "COAST",
    "delta plains": "COAST", "outwash deltas": "GL_FLU", "fluviomarine terraces": "COAST",
    "karstic marine terraces": "COAST", "kettles": "GL_FLU", "loess hills": "EOL", "loess bluffs": "EOL",
    "parna dunes": "EOL", "playa dunes": "EOL", "wave-worked till plains": "GL_TILL",
    "till-floored lake plains": "LAC", "water-lain moraines": "GL_TILL", "kame moraines": "GL_FLU",
    "fan terraces": "PIED", "strath terraces": "FLU_TR", "valley trains": "GL_FLU",
    "flows": "VOLC", "free faces": "TAB", "bays (geom.)": "COAST", "ballenas": "PIED",
    "broad interstream divides": "UPL", "divides": "UPL", "interfluves": "UPL",
    "meander belts": "FLU_FP", "oxbows": "FLU_FP", "sloughs": "FLU_FP",
    "glacial lakes": "LAC", "glacial lakes (relict)": "LAC", "salt marshes": "COAST",
    "rivers": "FLU_FP", "washes": "FLU_FP", "gullies": "FLU_FP", "ravines": "FLU_FP", "coulees": "FLU_FP",
    "saddles": "UPL", "rotational slides": "MASS", "slides": "MASS", "mudflows": "MASS", "lahars": "VOLC",
    "spits": "COAST", "shores": "COAST", "mud flats": "COAST", "deflation flats": "EOL",
}

RULES = [  # (regex on the term, group) -- first match wins
    (r"anthrop|mine|spoil|levee \(artificial\)|dredge|landfill|urban", "ANTH"),
    (r"sinkhole|karst|doline|uvala", "KARST"),
    (r"landslide|slump|earthflow|rockfall|debris", "MASS"),
    (r"lava|volcan|cinder|ash flow|pyroclast|tephra|maar|caldera", "VOLC"),
    (r"dune|interdune|sand sheet|blowout|loess|sand ramp", "EOL"),
    (r"marine|beach|barrier|tidal|lagoon|mangrove|strand|nearshore|wave-cut|wave-built|marsh|swale", None),  # resolved below
    (r"outwash|esker|kame|ice-|glacial drainage|crevasse|glaciofluvial", "GL_FLU"),
    (r"moraine|drumlin|till|glacial", "GL_TILL"),
    (r"playa|lake|lacustrine|lakebed", "LAC"),
    (r"fan|pediment|bajada|piedmont|alluvial cone", "PIED"),
    (r"terrace", "FLU_TR"),
    (r"flood|levee|backswamp|meander|channel|alluvial flat|oxbow|slough|scroll", "FLU_FP"),
    (r"depression|bog|fen|swamp|pothole|wetland|basin", "WET"),
    (r"mountain|peak|ridge crest|cirque|horn|col$", "MTN"),
    (r"plateau|mesa|butte|cuesta|hogback|dip slope|structural|escarpment|scarp|cliff|rim|homoclinal|canyon", "TAB"),
    (r"hill|ridge|interfluve|rise|knoll|knob|slope|side|divide|upland", "UPL"),
]

COASTAL = re.compile(r"marine|beach|barrier|tidal|lagoon|mangrove|strand|nearshore|wave-cut|wave-built")

def classify(term: str) -> str:
    t = term.strip().lower()
    if t in EXACT:
        return EXACT[t]
    for pat, grp in RULES:
        if re.search(pat, t):
            if grp is None:  # coastal vs. wetland disambiguation
                if COASTAL.search(t):
                    return "COAST"
                return "WET"   # (freshwater) marshes, swales
            return grp
    return "OTHER"

if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    rows = list(csv.DictReader(open(src), delimiter="\t"))
    tot = sum(float(r["acres"]) for r in rows)
    area = defaultdict(float); terms = defaultdict(int)
    with open(dst, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["landform_term", "group", "n_comp", "acres"])
        for r in rows:
            g = classify(r["geomfname"]); area[g] += float(r["acres"]); terms[g] += 1
            w.writerow([r["geomfname"], g, r["n_comp"], r["acres"]])
    print(f"{'group':8s} {'terms':>5s} {'% area':>7s}  description")
    for g, a in sorted(area.items(), key=lambda x: -x[1]):
        print(f"{g:8s} {terms[g]:5d} {100*a/tot:7.2f}  {GROUPS.get(g, 'unmapped')}")

# ---------------------------------------------------------------------------
# Landscape-aware resolution (v2)
# Generic landform terms ("flats", "rises", "hillslopes" ...) carry no genesis on their own; the same
# till surface is called "flats" in one map unit and "ground moraines" in the next. When the component's
# landscape term is genetic, generic landforms inherit the landscape's group.
LANDSCAPE = {
    "coastal plains": "COAST", "delta plains": "COAST", "fluviomarine terraces": "COAST", "barrier islands": "COAST",
    "marine terraces": "COAST", "lagoons": "COAST", "estuaries": "COAST", "bays": "COAST", "shore complexes": "COAST",
    "sounds": "COAST", "gulfs": "COAST",
    "mountains": "MTN", "mountain ranges": "MTN", "mountain systems": "MTN", "fault-block mountains": "MTN",
    "mountains or deeply dissected plateaus": "MTN",
    "till plains": "GL_TILL", "drumlin fields": "GL_TILL", "ice-margin complexes": "GL_TILL",
    "outwash plains": "GL_FLU",
    "lake plains": "LAC", "basin floors": "LAC",
    "alluvial plains": "FLU_FP", "meander belts": "FLU_FP", "alluvial plain remnants": "FLU_TR",
    "fan piedmonts": "PIED", "piedmont slopes": "PIED", "bajadas": "PIED", "bolsons": "PIED", "semi-bolsons": "PIED",
    "sandhills": "EOL", "dune fields": "EOL", "sand plains": "EOL",
    "plateaus": "TAB", "tablelands": "TAB", "plateaus or tablelands": "TAB", "breaks": "TAB", "canyonlands": "TAB",
    "lava plateaus": "VOLC", "lava fields": "VOLC", "lava plains": "VOLC", "volcanic fields": "VOLC",
    "shield volcanoes": "VOLC", "calderas": "VOLC",
    "karst": "KARST", "sinkhole karst": "KARST", "karstlands": "KARST",
    # deliberately generic (no override): uplands, plains, hills, valleys, river valleys, piedmonts (Piedmont
    # province in the East vs. fan piedmonts in the West), intermontane basins, foothills, basins, badlands,
    # islands, lowlands, scablands, batholiths, rift valleys, mountain valleys or canyons
}
GENERIC_FLAT = {"PLAIN"}                                  # flats, plains: inherit any genetic landscape
UPL_OVERRIDE = {"GL_TILL", "GL_FLU", "LAC", "EOL", "PIED", "VOLC", "KARST", "MTN"}  # hillslopes etc. on these

def classify_landscape(term):
    return LANDSCAPE.get(term.strip().lower()) if isinstance(term, str) and term else None

def resolve(landform, landscape):
    """Return (group, rule) for one component; rule in {'landform','landscape','unknown'}."""
    if not (isinstance(landform, str) and landform):
        return "UNK", "unknown"
    g = classify(landform); ls = classify_landscape(landscape)
    if ls and ((g in GENERIC_FLAT) or (g == "UPL" and ls in UPL_OVERRIDE)):
        return ls, "landscape"
    return g, "landform"

# ---------------------------------------------------------------------------
# Hierarchy-aware resolution (v3)
# A component can carry several representative landform records, nested through cogeomordesc.existsonfeat
# (e.g. "rises" exist on "marine terraces"). v2 kept whichever record the query returned first. v3 takes the most
# specific record in the hierarchy; a generic one (UPL, PLAIN) inherits the group of its nearest genetic parent
# feature; the landscape rule of v2 then applies. Unlinked records are ordered by geomfeatid (lowest first).
GENERIC = {"UPL", "PLAIN"}

def resolve_records(recs, landscape):
    """recs: list of (geomfeatid, existsonfeat, landform). Return (group, rule)."""
    recs = [(str(f), str(o), lf) for f, o, lf in recs if isinstance(lf, str) and lf]
    if not recs:
        return "UNK", "unknown"
    if len({lf for _, _, lf in recs}) == 1:
        return resolve(recs[0][2], landscape)
    ids = {f for f, _, _ in recs}; parent = {f: (o if o in ids and o != f else None) for f, o, _ in recs}
    name = {f: lf for f, _, lf in recs}
    def depth(f, seen=()):
        p = parent[f]
        return 0 if p is None or p in seen else 1 + depth(p, seen + (f,))
    def fkey(f):
        try: return float(f)
        except ValueError: return float("inf")
    leaf = sorted(ids, key=lambda f: (-depth(f), fkey(f)))[0]
    path, f = [leaf], leaf
    while parent[f] is not None and parent[f] not in path:
        f = parent[f]; path.append(f)
    path += sorted(ids - set(path), key=fkey)                 # unlinked records after the chain, by geomfeatid
    g0 = classify(name[path[0]])
    if g0 in GENERIC:
        for f in path[1:]:
            g = classify(name[f])
            if g not in GENERIC | {"OTHER", "ANTH"}:
                return g, "hierarchy"
    return resolve(name[path[0]], landscape)
