import json, os, sys, urllib.request, csv
IDS = ["dutch_ship_large_01","dutch_ship_large_02","ship_pinnace","cannon_01","modular_wooden_pier","wooden_barrels_01","wooden_crate_01","wooden_bucket_01","wooden_lantern_01"]
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent":"asset-fetch/1.0"}), timeout=60).read()
rows=[]
for a in IDS:
    info=json.loads(get(f"https://api.polyhaven.com/info/{a}"))
    files=json.loads(get(f"https://api.polyhaven.com/files/{a}"))
    g=files["gltf"]["1k"]["gltf"]
    d=f"assets/{a}"; os.makedirs(d,exist_ok=True)
    open(f"{d}/{a}.gltf","wb").write(get(g["url"]))
    for rel,f in g.get("include",{}).items():
        p=f"{d}/{rel}"; os.makedirs(os.path.dirname(p),exist_ok=True); open(p,"wb").write(get(f["url"]))
    rows.append([a,info["name"],f"https://polyhaven.com/a/{a}","CC0",", ".join(info.get("authors",{}).keys())])
    print("ok",a)
with open("licenses.csv","w",newline="") as f:
    w=csv.writer(f); w.writerow(["id","name","source_url","license","author"]); w.writerows(rows)
