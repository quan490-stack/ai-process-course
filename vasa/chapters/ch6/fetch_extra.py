"""ch6-only assets (Poly Haven, CC0). Writes to ../../assets and logs to licenses_extra.csv. Run from anywhere."""
import json, os, csv, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); ASSETS = os.path.join(HERE, '..', '..', 'assets')
IDS = ["dining_table", "wooden_bookshelf_worn", "painted_wooden_chair_01"]
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "asset-fetch/1.0"}), timeout=60).read()
rows = []
for a in IDS:
    info = json.loads(get(f"https://api.polyhaven.com/info/{a}")); files = json.loads(get(f"https://api.polyhaven.com/files/{a}"))
    g = files["gltf"]["1k"]["gltf"]; d = os.path.join(ASSETS, a); os.makedirs(d, exist_ok=True)
    open(f"{d}/{a}.gltf", "wb").write(get(g["url"]))
    for rel, f in g.get("include", {}).items():
        p = os.path.join(d, rel); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "wb").write(get(f["url"]))
    rows.append([a, info["name"], f"https://polyhaven.com/a/{a}", info.get("license", "CC0") if False else "CC0", ", ".join(info.get("authors", {}).keys())])
    print("ok", a)
with open(os.path.join(HERE, "licenses_extra.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["id", "name", "source_url", "license", "author"]); w.writerows(rows)
