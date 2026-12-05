"""전문기술 추천 제작품 자료(data/crafting.json)를 만든다. 블리자드 API 키가 필요해서 Actions에서 돌린다.

1) 재봉술·대장기술·기계공학의 제작품을 모은다.
   - 전문기술 단계(skill tier)의 제작법 목록 → 제작법 → 만드는 아이템
   - 제조법 아이템(도안·도면·설계도) → 미리보기 안의 만드는 아이템 (도안 아이템이 있으면 '도안으로 배움')
2) 비교 대상: 착용 레벨 1~60 무기·방어구 전부(고급 이상)를 불러와 능력치를 읽는다.
3) 제작품마다
   - 같은 부위·같은 재질에서 착용 레벨이 (자기 레벨-2 ~ 자기 레벨)인 아이템들 중 아이템 레벨 순위
   - 친구들 직업(gear_advice.WEIGHTS) 기준 능력치 점수 순위
   를 붙인다. 페이지는 gear_page.write_crafting 이 이 파일로 그린다.

쓰는 법: python3 tools/build_crafting.py   (환경 변수 BLIZZARD_CLIENT_ID, BLIZZARD_CLIENT_SECRET)
"""
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import gear_advice as ga  # noqa: E402

PROFS = {197: ("tailoring", "재봉술", 2), 164: ("blacksmithing", "대장기술", 4), 202: ("engineering", "기계공학", 3),
         165: ("leatherworking", "가죽세공", 1), 333: ("enchanting", "마법부여", 8), 171: ("alchemy", "연금술", 6)}
BOOK = {"enchanting", "alchemy"}  # 장비가 거의 없어서 제조법 목록도 따로 담는 전문기술
CLASS_KO = {"WARLOCK": "흑마법사", "DRUID": "조화 드루이드", "DRUID_feral": "야성 드루이드", "HUNTER": "사냥꾼", "WARRIOR": "전사"}
QUAL_OK = ("UNCOMMON", "RARE", "EPIC", "LEGENDARY")


def retry(fn, *a, tries=4):
    for k in range(tries):
        try:
            return fn(*a)
        except Exception as e:  # 429·시간 초과 등. 404(API에 없는 아이템)는 다시 묻지 않는다
            if "404" in str(e) or k == tries - 1:
                print("fail", a, e, file=sys.stderr)
                return None
            time.sleep(1.5 * (k + 1))


class Api(ga.Api):
    def search(self, **params):
        return retry(lambda: ga.Api.search(self, **params)) or []

    def item(self, iid):
        if iid not in self.cache:
            self.cache[iid] = retry(lambda i: self.get(f"/data/wow/item/{i}"), iid)
        return self.cache[iid]


def slot_key(it):
    """같은 자리끼리 비교하려는 열쇠: (부위, 재질/무기 종류)."""
    inv = it["inventory_type"]["type"]
    slot = ga.SLOT_OF.get(inv)
    if not slot:
        return None
    cid, sub = it["item_class"]["id"], it["item_subclass"]["id"]
    if cid == 4 and inv not in ("CLOAK", "NECK", "FINGER", "TRINKET", "HOLDABLE"):
        return f"{slot}:{sub}"
    if cid == 2:
        return f"{slot}:w{sub}"
    return slot


def usable_by(it, cls):
    cid, sub = it["item_class"]["id"], it["item_subclass"]["id"]
    inv = it["inventory_type"]["type"]
    base = cls.split("_")[0]
    if cid == 4 and inv not in ("CLOAK", "NECK", "FINGER", "TRINKET", "HOLDABLE"):
        if sub not in ga.ARMOR[base]:
            return False
        if sub == ga.ARMOR_AT_40.get(base) and (it.get("required_level") or 0) < 40:
            return False
    if cid == 2 and sub not in ga.WEAPONS[base]:
        return False
    pc = (((it.get("preview_item") or {}).get("requirements") or {}).get("playable_classes") or {}).get("links")
    if pc and ga.CLASS_ID[base] not in [x.get("id") for x in pc]:
        return False
    return True


def main():
    api = Api()
    t0 = time.time()
    # ── 1. 제작품 모으기 ──
    crafted = {}  # 아이템 id → {prof, skill, recipe:{...}}
    book = []  # 마법부여·연금술 제조법 아이템 목록
    for pid, (key, ko, sub) in PROFS.items():
        tiers = (api.get(f"/data/wow/profession/{pid}").get("skill_tiers") or [])
        rids = []
        for t in tiers:
            try:
                st = api.get(f"/data/wow/profession/{pid}/skill-tier/{t['id']}")
            except Exception as e:
                print("skill tier fail", pid, e, file=sys.stderr)
                continue
            for cat in st.get("categories") or []:
                rids += [r["id"] for r in cat.get("recipes") or []]
        print(ko, "trainer/all recipes", len(rids), file=sys.stderr)
        with ThreadPoolExecutor(8) as ex:
            recs = list(ex.map(lambda r: retry(lambda i: api.get(f"/data/wow/recipe/{i}"), r), rids))
        for r in recs:
            if not r:
                continue
            ci = (r.get("crafted_item") or r.get("alliance_crafted_item") or r.get("horde_crafted_item") or {}).get("id")
            if ci:
                crafted.setdefault(ci, {"prof": key, "recipe_id": r["id"], "recipe_name": r.get("name")})
        # 제조법 아이템
        pats = api.search(**{"item_class.id": "9", "item_subclass.id": str(sub)})
        with ThreadPoolExecutor(8) as ex:
            full = list(ex.map(api.item, [p["id"] for p in pats]))
        n = 0
        for p in full:
            if not p:
                continue
            pv = p.get("preview_item") or {}
            rc = (pv.get("recipe") or {}).get("item") or {}
            ci = (rc.get("item") or {}).get("id")
            skill = ((pv.get("requirements") or {}).get("skill") or {}).get("level")
            if key in BOOK:
                book.append({"id": p["id"], "prof": key, "name": p["name"], "skill": skill or 0,
                             "desc": p.get("description") or pv.get("description") or "",
                             "makes": rc.get("name"), "makes_id": ci,
                             "q": (p.get("quality") or {}).get("type")})
            if not ci:
                continue
            c = crafted.setdefault(ci, {"prof": key})
            c["prof"] = key
            c.setdefault("patterns", []).append({"id": p["id"], "name": p["name"], "skill": skill,
                                                 "price": p.get("purchase_price") or 0,
                                                 "q": (p.get("quality") or {}).get("type")})
            n += 1
        print(ko, "patterns", n, "elapsed", int(time.time() - t0), file=sys.stderr)

    # ── 2. 제작품 상세 ──
    ids = list(crafted)
    with ThreadPoolExecutor(8) as ex:
        citems = dict(zip(ids, ex.map(api.item, ids)))
    citems = {i: it for i, it in citems.items() if it and it.get("is_equippable") and slot_key(it)}
    print("equippable crafted", len(citems), file=sys.stderr)

    # ── 3. 비교 대상 ──
    pool = {}
    for cid in (2, 4):
        for lv in range(0, 61):  # 검색 한 번에 결과 수 제한이 있어 레벨마다 나눠 찾는다
            for it in api.search(**{"required_level": str(lv), "item_class.id": str(cid)}):
                if (it.get("quality") or {}).get("type") in QUAL_OK:
                    pool[it["id"]] = it
    print("pool search", len(pool), "elapsed", int(time.time() - t0), file=sys.stderr)
    need = [i for i in pool if i not in api.cache]
    with ThreadPoolExecutor(16) as ex:
        list(ex.map(api.item, need))
    full = {i: api.cache.get(i) for i in pool}
    full = {i: it for i, it in full.items() if it and slot_key(it)}
    full.update(citems)
    print("pool full", len(full), "elapsed", int(time.time() - t0), file=sys.stderr)

    by_slot = {}
    for it in full.values():
        by_slot.setdefault(slot_key(it), []).append(it)

    # ── 4. 순위 ──
    out = []
    for iid, it in citems.items():
        rl = it.get("required_level") or 1
        sk = slot_key(it)
        peers = [x for x in by_slot.get(sk, []) if rl - 2 <= (x.get("required_level") or 1) <= rl]
        lv = sorted({x["level"] for x in peers}, reverse=True)
        ilvl_rank = 1 + sum(1 for x in peers if x["level"] > it["level"])
        others = [x for x in peers if x["id"] != iid]
        ilvl_below = sum(1 for x in others if x["level"] < it["level"]) / len(others) if others else 0
        st = ga.stats_of(it.get("preview_item") or {})
        cls_rank = {}
        for cls, w in ga.WEIGHTS_CRAFT.items():
            if not usable_by(it, cls):
                continue
            me = ga.score(st, w)
            if me <= 0:
                continue
            ps = []
            for x in peers:
                if usable_by(x, cls):
                    s = ga.score(ga.stats_of(x.get("preview_item") or {}), w)
                    if s > 0:
                        ps.append(s)
            cls_rank[cls] = {"rank": 1 + sum(1 for s in ps if s > me + 1e-6), "of": len(ps), "ko": CLASS_KO[cls]}
        c = crafted[iid]
        out.append({"id": iid, "name": it["name"], "prof": c["prof"], "rl": rl, "ilvl": it["level"],
                    "q": it["quality"]["type"], "slot": sk, "inv": it["inventory_type"]["name"],
                    "sub": it["item_subclass"]["name"], "peers": len(peers), "ilvl_rank": ilvl_rank,
                    "ilvl_max": lv[0] if lv else it["level"], "ilvl_below": round(ilvl_below, 3), "cls": cls_rank,
                    "patterns": c.get("patterns", []), "trainer": bool(c.get("recipe_id")) and not c.get("patterns"),
                    "pv": it.get("preview_item")})
    # 아이콘은 쓸 것만
    import gear_page
    good = [o for o in out if gear_page.is_good(o)]
    with ThreadPoolExecutor(8) as ex:
        icons = dict(zip([o["id"] for o in good], ex.map(api.icon, [o["id"] for o in good])))
    for o in out:
        o["icon"] = icons.get(o["id"])
    out.sort(key=lambda o: (o["prof"], o["rl"], o["name"]))
    dest = os.path.join(ROOT, "data", "crafting.json")
    with open(dest, "w", encoding="utf-8") as f:
        json.dump({"made": time.strftime("%Y-%m-%d"), "items": out,
                   "book": sorted(book, key=lambda b: (b["prof"], b["skill"] or 0, b["name"] or ""))}, f, ensure_ascii=False, separators=(",", ":"))
    print("wrote", len(out), "good", len(good), "elapsed", int(time.time() - t0), file=sys.stderr)


if __name__ == "__main__":
    main()
