# 포에버(QuestieDB 포에버 자료)에 있는 아이템 중 블리자드 포에버 API에 없는 장비가 얼마나 되나
import gzip, base64, json
from concurrent.futures import ThreadPoolExecutor
import gear_advice as g
api = g.Api()
ids = sorted(int(i) for i in g.SOURCES)
def chk(i):
    try:
        json.loads(g.http_get(f"{g.API}/data/wow/item/{i}?namespace=static-forever-kr&locale=ko_KR", {"Authorization": f"Bearer {api.token}"})); return i, True, None
    except Exception:
        pass
    try:
        j = json.loads(g.http_get(f"{g.API}/data/wow/item/{i}?namespace=static-classic1x-kr&locale=ko_KR", {"Authorization": f"Bearer {api.token}"}))
        p = j.get("preview_item") or {}
        return i, False, {"name": j.get("name"), "rl": j.get("required_level"), "eq": j.get("is_equippable"), "q": (j.get("quality") or {}).get("type"),
                          "cls": (j.get("item_class") or {}).get("id"), "inv": (j.get("inventory_type") or {}).get("type"),
                          "sp": [s.get("description") for s in p.get("spells") or [] if (s.get("description") or "").startswith("착용 효과")]}
    except Exception:
        return i, False, None
with ThreadPoolExecutor(8) as ex: res = list(ex.map(chk, ids))
print("RESULTZ " + base64.b64encode(gzip.compress(json.dumps(res, ensure_ascii=False).encode(), 9)).decode())
