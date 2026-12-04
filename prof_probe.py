import json
from gear_advice import Api
api = Api()
idx = api.get("/data/wow/profession/index")
out = {}
for p in idx.get("professions", []):
    d = api.get(f"/data/wow/profession/{p['id']}")
    tiers = d.get("skill_tiers") or []
    for t in tiers:
        st = api.get(f"/data/wow/profession/{p['id']}/skill-tier/{t['id']}")
        names = [r["name"] for c in st.get("categories", []) for r in c.get("recipes", [])]
        out.setdefault(p["name"], []).extend(names)
    print("PROF", p["id"], p["name"], len(tiers), len(out.get(p["name"], [])))
r = api.get(f"/data/wow/profession/{idx['professions'][0]['id']}/skill-tier/{(api.get('/data/wow/profession/'+str(idx['professions'][0]['id'])).get('skill_tiers') or [{}])[0].get('id')}")
print("SAMPLE", json.dumps(r, ensure_ascii=False)[:800])
print("RECIPES " + json.dumps(out, ensure_ascii=False))
