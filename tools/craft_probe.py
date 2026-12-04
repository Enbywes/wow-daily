"""조사용: 전문기술·제작법 자료가 API에 어떻게 있는지 본다."""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from gear_advice import Api
api = Api()
out = {}
def tryget(k, path, **p):
    try:
        out[k] = api.get(path, **p)
    except Exception as e:
        out[k] = f"ERR {e}"
tryget("prof_index", "/data/wow/profession/index")
tryget("prof_197", "/data/wow/profession/197")
tryget("prof_164", "/data/wow/profession/164")
tryget("prof_202", "/data/wow/profession/202")
r = api.get("/data/wow/search/item", _pageSize=5, orderby="id", **{"item_class.id": "9", "item_subclass.id": "2"})
out["recipe_search"] = {"pageCount": r.get("pageCount"), "total": r.get("totalCount") or r.get("maxPageSize"), "first": r.get("results", [])[:2]}
ids = [x["data"]["id"] for x in r.get("results", [])][:2]
for i in ids + [10300, 14492]:
    out[f"item_{i}"] = api.item(i)
print("PROBE " + json.dumps(out, ensure_ascii=False)[:60000])
