import os, json, base64, urllib.request, urllib.parse
UA = "wow-daily-probe"
cid, sec = os.environ["BLIZZARD_CLIENT_ID"], os.environ["BLIZZARD_CLIENT_SECRET"]
req = urllib.request.Request("https://oauth.battle.net/token", data=b"grant_type=client_credentials",
    headers={"Authorization": "Basic " + base64.b64encode(f"{cid}:{sec}".encode()).decode(), "User-Agent": UA})
tok = json.loads(urllib.request.urlopen(req, timeout=30).read())["access_token"]
def get(path, params):
    q = urllib.parse.urlencode({**params, "namespace": "static-forever-kr", "locale": "ko_KR"})
    url = f"https://kr.api.blizzard.com{path}?{q}"
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers={"Authorization": f"Bearer {tok}", "User-Agent": UA}), timeout=30)
        return 200, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:200]
# 1 search: required level range, cloth/armor
tests = [
  {"name.ko_KR": "로브", "orderby": "id", "_pageSize": "5"},
  {"required_level": "[34,40]", "_pageSize": "5", "orderby": "id"},
  {"required_level": "[34,40]", "item_class.id": "4", "item_subclass.id": "1", "_pageSize": "1000", "orderby": "id"},
  {"required_level": "[34,40]", "item_class.id": "4", "item_subclass.id": "0", "_pageSize": "1000", "orderby": "id"},
  {"required_level": "[34,40]", "item_class.id": "2", "_pageSize": "1000", "orderby": "id"},
]
out = {}
for t in tests:
    c, j = get("/data/wow/search/item", t)
    if c == 200:
        print("SEARCH OK", t, "pageCount", j.get("pageCount"), "results", len(j.get("results", [])), "max", j.get("maxPageSize"))
        out[json.dumps(t, ensure_ascii=False)] = j
    else:
        print("SEARCH NO", t, c, j)
# detail of one item with stats
for i in (7054, 274149, 273034, 9448):
    c, j = get(f"/data/wow/item/{i}", {})
    print("ITEM", i, c, json.dumps(j, ensure_ascii=False)[:1500] if c == 200 else j)
# collect candidate details: cloth + weapons + misc, rl 30-40
cands = {}
for k, j in out.items():
    for r in j.get("results", []):
        d = r["data"]; cands[d["id"]] = d
print("CANDS", len(cands))
det = {}
for iid, d in cands.items():
    if d.get("quality", {}).get("type") in ("POOR", "COMMON"):
        continue
    c, j = get(f"/data/wow/item/{iid}", {})
    if c == 200:
        p = j.get("preview_item", {})
        det[iid] = {"name": j.get("name"), "q": j["quality"]["type"], "lvl": j.get("level"), "rl": j.get("required_level"),
                    "slot": j["inventory_type"]["type"], "cls": j["item_subclass"]["name"],
                    "stats": [(s["type"]["type"], s["value"]) for s in p.get("stats", [])],
                    "spells": [s.get("description") for s in p.get("spells", [])],
                    "armor": (p.get("armor") or {}).get("value"), "dps": ((p.get("weapon") or {}).get("dps") or {}).get("value"),
                    "bind": (p.get("binding") or {}).get("type"), "src": [k for k in j if k not in ("_links","id","name","quality","level","required_level","media","item_class","item_subclass","inventory_type","purchase_price","sell_price","max_count","is_equippable","is_stackable","preview_item","purchase_quantity")]}
with open("items.json", "w") as f:
    json.dump(det, f, ensure_ascii=False)
print("DETAILS", len(det))
