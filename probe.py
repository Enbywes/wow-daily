import os, json, base64, urllib.request, urllib.parse, sys
UA = "wow-daily-probe"
cid, sec = os.environ["BLIZZARD_CLIENT_ID"], os.environ["BLIZZARD_CLIENT_SECRET"]
req = urllib.request.Request("https://oauth.battle.net/token", data=b"grant_type=client_credentials",
    headers={"Authorization": "Basic " + base64.b64encode(f"{cid}:{sec}".encode()).decode(), "User-Agent": UA})
tok = json.loads(urllib.request.urlopen(req, timeout=30).read())["access_token"]
def get(path, ns, region="kr"):
    sep = "&" if "?" in path else "?"
    url = f"https://{region}.api.blizzard.com{path}{sep}namespace={ns}&locale=ko_KR"
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers={"Authorization": f"Bearer {tok}", "User-Agent": UA}), timeout=30)
        return 200, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, None
    except Exception as e:
        return str(e), None
def show(label, path, nss):
    for ns in nss:
        c, j = get(path, ns)
        if c == 200:
            s = json.dumps(j, ensure_ascii=False)
            print(f"OK  {label} [{ns}] keys={list(j.keys())[:12]} :: {s[:400]}")
            return j
    print(f"NO  {label} {path} last={c}")
    return None
D = ["dynamic-forever-kr", "dynamic-classic-kr", "dynamic-classic1x-kr"]
S = ["static-forever-kr", "static-classic-kr"]
P = ["profile-forever-kr", "profile-classic-kr", "profile-classic1x-kr"]
realms = show("realm index", "/data/wow/realm/index", D)
show("connected realm index", "/data/wow/connected-realm/index", D)
cr = None
c, j = get("/data/wow/connected-realm/index", "dynamic-forever-kr")
if j and j.get("connected_realms"):
    href = j["connected_realms"][0]["href"]; crid = href.split("connected-realm/")[1].split("?")[0]
    cr = show("connected realm detail(server status)", f"/data/wow/connected-realm/{crid}", D)
    ah = show("auction house index", f"/data/wow/connected-realm/{crid}/auctions/index", D)
    for aid in (2, 6, 7):
        c2, a = get(f"/data/wow/connected-realm/{crid}/auctions/{aid}", "dynamic-forever-kr")
        print(f"{'OK ' if c2==200 else 'NO '} auctions/{aid} code={c2} count={len((a or {}).get('auctions',[]))}")
    c3, a = get(f"/data/wow/connected-realm/{crid}/auctions", "dynamic-forever-kr"); print("auctions(plain)", c3, len((a or {}).get('auctions',[])))
show("wow token price", "/data/wow/token/index", D)
show("pvp season index", "/data/wow/pvp-season/index", D)
show("pvp region index", "/data/wow/pvp-region/index", D)
for lbl, p in [("item 7054", "/data/wow/item/7054"), ("item media", "/data/wow/media/item/7054"), ("spell 133", "/data/wow/spell/133"),
               ("class index", "/data/wow/playable-class/index"), ("race index", "/data/wow/playable-race/index"),
               ("profession index", "/data/wow/profession/index"), ("item class index", "/data/wow/item-class/index"),
               ("achievement index", "/data/wow/achievement/index"), ("creature 3100", "/data/wow/creature/3100"),
               ("mount index", "/data/wow/mount/index"), ("pet index", "/data/wow/pet/index"), ("quest index", "/data/wow/quest/index"),
               ("reputation faction index", "/data/wow/reputation-faction/index"), ("talent tree index", "/data/wow/talent-tree/index"),
               ("item search", "/data/wow/search/item?name.ko_KR=검&orderby=id&_page=1"), ("power type index", "/data/wow/power-type/index")]:
    show(lbl, p, S)
# characters: realm slug from realm index
rs = [(r["slug"], r.get("name")) for r in (realms or {}).get("realms", [])]
print("REALMS", rs)
chars = [("야수","주아란"),("warlock","honeyfist"),("노지미깡","덕수리"),("고래","노랑")]
subs = ["", "/equipment", "/statistics", "/specializations", "/appearance", "/character-media", "/professions", "/achievements",
        "/achievements/statistics", "/reputations", "/pvp-summary", "/hunter-pets", "/collections", "/collections/mounts", "/collections/pets",
        "/titles", "/quests", "/quests/completed", "/encounters", "/encounters/raids", "/status", "/soulbinds"]
for realm, name in chars:
    slugs = [realm] + [s for s, _ in rs]
    found = None
    for rs_ in [realm, urllib.parse.quote(realm)]:
        for ns in P:
            c, j = get(f"/profile/wow/character/{urllib.parse.quote(realm.lower()) if rs_==realm else rs_}/{urllib.parse.quote(name.lower())}", ns)
            if c == 200:
                found = (urllib.parse.quote(realm.lower()), ns, j); break
        if found: break
    if not found:
        # try realm slugs from index
        for s, _ in rs:
            c, j = get(f"/profile/wow/character/{s}/{urllib.parse.quote(name.lower())}", "profile-forever-kr")
            if c == 200: found = (s, "profile-forever-kr", j); break
    print("CHAR", name, realm, "->", found[:2] if found else "NOT FOUND")
    if found and name == "덕수리":
        s, ns, j = found
        for sub in subs:
            show(f"char{sub or ' summary'}", f"/profile/wow/character/{s}/{urllib.parse.quote(name.lower())}{sub}", [ns])
        g = (j or {}).get("guild")
        if g:
            gs = g["realm"]["slug"]; gn = g.get("slug") or urllib.parse.quote(g["name"].lower().replace(" ", "-"))
            for sub in ["", "/roster", "/achievements", "/activity"]:
                show(f"guild{sub or ' summary'}", f"/data/wow/guild/{gs}/{gn}{sub}", [ns])
