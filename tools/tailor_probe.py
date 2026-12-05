import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from gear_advice import Api
api = Api()
want = set(sys.argv[1].split(","))
pats = set(int(x) for x in sys.argv[2].split(","))
out = {}
st = api.get("/data/wow/profession/197/skill-tier/2948")
for cat in st.get("categories") or []:
    for r in cat.get("recipes") or []:
        if any(w in r["name"] for w in want):
            d = api.get(f"/data/wow/recipe/{r['id']}")
            out["R " + r["name"]] = {"cat": cat.get("name"), "rank": d.get("rank"), "reagents": [(x["reagent"]["name"], x["quantity"]) for x in d.get("reagents", [])], "keys": list(d.keys())}
for p in pats:
    it = api.item(p)
    pv = (it or {}).get("preview_item") or {}
    out[f"P {p} {(it or {}).get('name')}"] = {"skill": ((pv.get("requirements") or {}).get("skill") or {}).get("level"), "price": (it or {}).get("purchase_price"), "reagents": ((pv.get("recipe") or {}).get("item") or {}).get("reagents_display_string") or (pv.get("recipe") or {}).get("reagents_display_string"), "rep": (pv.get("requirements") or {}).get("reputation")}
print("OUT " + json.dumps(out, ensure_ascii=False))
