import json, urllib.parse
import gear_advice as g
api = g.Api()
for iid in (7714, 254007, 12029, 10019):
    for ns in ("static-forever-kr", "static-classic-kr", "static-classic1x-kr"):
        try:
            q = urllib.parse.urlencode({"namespace": ns, "locale": "ko_KR"})
            j = json.loads(g.http_get(f"{g.API}/data/wow/item/{iid}?{q}", {"Authorization": f"Bearer {api.token}"}))
        except Exception as e:
            print("RESULT", iid, ns, "ERR", str(e)[:60]); continue
        p = j.get("preview_item") or {}
        print("RESULT", iid, ns, j.get("name"), json.dumps({"stats": [(s.get("type") or {}).get("type") for s in p.get("stats") or []],
              "spells": [s.get("description") for s in p.get("spells") or []], "keys": sorted(p)}, ensure_ascii=False))
