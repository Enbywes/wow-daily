import json, base64, gzip
import gear_advice as g
api = g.Api()
H = {"Authorization": f"Bearer {api.token}"}
out = {}
def get(path, ns, loc="ko_KR", region="kr"):
    try:
        return json.loads(g.http_get(f"https://{region}.api.blizzard.com{path}?namespace={ns}&locale={loc}", H))
    except Exception as e:
        return {"ERR": str(e)[:80]}
for ns in ("static-forever-kr", "static-forever-us"):
    out[f"item {ns}"] = get("/data/wow/item/7714", ns, region=ns.rsplit("-",1)[1])
    out[f"media {ns}"] = get("/data/wow/media/item/7714", ns, region=ns.rsplit("-",1)[1])
old = get("/data/wow/item/7714", "static-classic1x-kr")
sids = [(s.get("spell") or {}).get("id") for s in (old.get("preview_item") or {}).get("spells") or []]
out["old_spell_ids"] = sids
for sid in sids:
    for ns in ("static-forever-kr", "static-forever-us"):
        out[f"spell {sid} {ns}"] = get(f"/data/wow/spell/{sid}", ns, region=ns.rsplit("-",1)[1])
        out[f"spellmedia {sid} {ns}"] = get(f"/data/wow/media/spell/{sid}", ns, region=ns.rsplit("-",1)[1])
out["search forever 7714"] = get("/data/wow/search/item", "static-forever-kr") if False else None
try:
    out["search"] = json.loads(g.http_get(f"{g.API}/data/wow/search/item?namespace=static-forever-kr&locale=ko_KR&id=7714", H))
except Exception as e:
    out["search"] = str(e)[:80]
# 다른 착용 효과 아이템(포에버 API에 있는 것)의 spell id 확인
it = get("/data/wow/item/10002", "static-forever-kr")
out["10002 spells"] = (it.get("preview_item") or {}).get("spells")
out["10002 stats"] = (it.get("preview_item") or {}).get("stats")
print("RESULTZ " + base64.b64encode(gzip.compress(json.dumps(out, ensure_ascii=False).encode(), 9)).decode())
