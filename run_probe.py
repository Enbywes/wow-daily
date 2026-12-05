import gzip, base64, json
from concurrent.futures import ThreadPoolExecutor
import gear_advice as g
api = g.Api()
w = g.WEIGHTS["WARLOCK_affliction"]
ids = json.load(open("data/cloth_quest_ids.json")) + [10007]
with ThreadPoolExecutor(8) as ex:
    full = [x for x in ex.map(api.item, ids) if x]
rows = []
for it in full:
    p = it.get("preview_item") or it
    rows.append({"id": it["id"], "name": it.get("name"), "rl": it.get("required_level"), "ilvl": it.get("level"),
                 "inv": (it.get("inventory_type") or {}).get("type"), "q": (it.get("quality") or {}).get("type"),
                 "score": round(g.score(g.stats_of(p), w), 1), "stats": g.stats_of(p),
                 "src": g.SOURCES.get(str(it["id"]), []), "rep": ((p.get("requirements") or {}).get("reputation") or {}).get("display_string")})
print("RESULTZ " + base64.b64encode(gzip.compress(json.dumps(rows, ensure_ascii=False).encode(), 9)).decode())
