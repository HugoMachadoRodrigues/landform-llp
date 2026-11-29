"""Minimal client for USDA-NRCS Soil Data Access (SDA) tabular queries."""
import json, sys, urllib.request

URL = "https://sdmdataaccess.sc.egov.usda.gov/Tabular/post.rest"

def sda(query: str, timeout: int = 300):
    req = urllib.request.Request(URL,
        data=json.dumps({"query": query, "format": "JSON+COLUMNNAME"}).encode(),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.load(r)
    rows = d.get("Table", [])
    return rows[0], rows[1:]  # header, data

if __name__ == "__main__":
    head, rows = sda(sys.stdin.read())
    print("\t".join(head))
    for r in rows:
        print("\t".join("" if v is None else str(v) for v in r))
