import gzip, base64, json
from concurrent.futures import ThreadPoolExecutor
import gear_advice as g
api = g.Api()
w = g.WEIGHTS["WARLOCK_affliction"]
pool = api.search(**{"required_level": "[36,55]", "item_class.id": "4", "item_subclass.id": "1"})
ids = [i["id"] for i in pool if (i.get("inventory_type") or {}).get("type") == "LEGS"]
with ThreadPoolExecutor(8) as ex:
    full = [x for x in ex.map(api.item, ids) if x]
rows = []
for it in full:
    p = it.get("preview_item") or it
    rows.append({"id": it["id"], "name": it.get("name"), "rl": it.get("required_level"), "ilvl": it.get("level"),
                 "q": (it.get("quality") or {}).get("type"), "score": round(g.score(g.stats_of(p), w), 1),
                 "stats": g.stats_of(p), "src": g.SOURCES.get(str(it["id"]), []), "pv": p})
print("RESULTZ " + base64.b64encode(gzip.compress(json.dumps(rows, ensure_ascii=False).encode(), 9)).decode())
