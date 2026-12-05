"""장비 추천 (우리 방식).

친구마다 직업·주 특성·레벨과 지금 낀 장비(공식 전투정보실)를 읽고,
블리자드 API로 '지금 낄 수 있는' 포에버 아이템을 찾아 능력치 점수로 비교한다.

점수 = 능력치 × 가중치의 합 (+ 무기 초당 공격력 × 무기 가중치)
가중치는 그 특성의 주 능력치 1점을 1.0으로 둔 값이다. 근거는 WEIGHTS 옆 설명에 적었다.

구하는 곳은 QuestieDB(https://github.com/Questie/QuestieDB, GPLv3) 자료로 만든 data/item_sources.json 에서 붙인다.
한계: API에 없는 포에버 신규 아이템은 후보에서 빠진다. 제작·필드 드롭은 구하는 곳이 비어 있을 수 있다.
임의 접미사 아이템(…의 올빼미 등)은 API에 능력치가 없어 후보에서 빠진다.
"""
import base64
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

from wow_daily import ARMORY, UA, CONFIG, http_get

API = "https://kr.api.blizzard.com"
NS = "static-forever-kr"

# ── 가중치 ─────────────────────────────────────────────
# 키: 아이템 능력치 이름. "dps" = 근접 무기 초당 공격력, "rdps" = 원거리 무기(활·총·석궁·마법봉) 초당 공격력.
# hit/crit/spell_hit/spell_crit 는 1%당 값.
# 특성(가장 많이 찍은 계열)별 능력치 가중치. 주 능력치 = 1 로 맞춤.
# 단위: 일반 능력치 1점당. hit·crit·spell_hit·spell_crit·haste·block·dodge·parry 는 1%당.
# 기준: WoWSims(classic·sod) 기본 EP 값을 주 능력치 1로 나눠 맞추고, 렙업 중이라 체력을 조금 더 쳐 줌.
#       Pawn_Sniper(클래식 Pawn 값), Wowhead·Method·Icy Veins 포에버 우선순위와 비교함 (docs/stat_weights.md).
_LOCK = {"SPELL_POWER": 1.0, "SPELL_DAMAGE_DONE": 1.0, "INTELLECT": 0.25, "STAMINA": 0.3, "SPIRIT": 0.1,
         "MANA_REGENERATION": 0.3, "spell_hit": 12, "spell_crit": 6, "spell_haste": 7, "rdps": 0.4}
_HUNT = {"AGILITY": 1.0, "RANGED_ATTACK_POWER": 0.5, "ATTACK_POWER": 0.5, "STRENGTH": 0.1, "STAMINA": 0.3,
         "INTELLECT": 0.15, "SPIRIT": 0.05, "armor": 0.005, "rdps": 2.6, "dps": 0.2, "hit": 15, "crit": 10, "haste": 6}
WEIGHTS = {
    # 고통: 암흑 주문(부패·고통의 저주·흡수)만 씀 → 암흑 1.0, 화염 0. 지속 피해는 치명타가 안 터져 치명타는 낮게.
    # 정신력은 생명력 전환이 있어 거의 안 쳐 줌(Icy Veins). 렙업 중 생존을 위해 체력 0.3.
    "WARLOCK_affliction": {**_LOCK, "BONUS_STAT_SHADOW_DAMAGE_DONE": 1.0, "BONUS_STAT_FIRE_DAMAGE_DONE": 0},
    "WARLOCK_demonology": {**_LOCK, "STAMINA": 0.4, "BONUS_STAT_SHADOW_DAMAGE_DONE": 1.0, "BONUS_STAT_FIRE_DAMAGE_DONE": 0},
    # 파괴: 암흑 화살·불태우기를 같이 씀 → 화염 1.0, 암흑 0.9(WoWSims 0.9). 치명타가 더 중요(8).
    "WARLOCK_destruction": {**_LOCK, "BONUS_STAT_FIRE_DAMAGE_DONE": 1.0, "BONUS_STAT_SHADOW_DAMAGE_DONE": 0.9, "spell_crit": 8},
    # 야성 표범: WoWSims 힘 2.4 ≈ 민첩 2.43 → 둘 다 1.0, 전투력 0.42, 적중 11, 치명타 12(1%당).
    # 변신 중에는 무기 공격력·주문력이 안 쓰여서 0. 렙업 중 곰도 쓰니 체력·방어도 조금.
    "DRUID_feral": {"STRENGTH": 1.0, "AGILITY": 1.0, "ATTACK_POWER": 0.42, "STAMINA": 0.3, "INTELLECT": 0.2,
                    "SPIRIT": 0.1, "MANA_REGENERATION": 0.3, "armor": 0.02, "hit": 11, "crit": 12, "haste": 6,
                    "dodge": 3},
    "DRUID_balance": {"SPELL_POWER": 1.0, "SPELL_DAMAGE_DONE": 1.0, "BONUS_STAT_NATURE_DAMAGE_DONE": 0.8,
                      "BONUS_STAT_ARCANE_DAMAGE_DONE": 0.6, "INTELLECT": 0.4, "STAMINA": 0.3, "SPIRIT": 0.2,
                      "MANA_REGENERATION": 0.6, "spell_crit": 8, "spell_hit": 12, "spell_haste": 7},
    "DRUID_restoration": {"SPELL_HEALING_DONE": 1.0, "SPELL_POWER": 1.0, "INTELLECT": 0.6, "SPIRIT": 0.5,
                          "MANA_REGENERATION": 1.5, "STAMINA": 0.25, "spell_crit": 6, "spell_haste": 6},
    # 사냥꾼: WoWSims(sod) 민첩 1.0 기준, 원거리 무기 초당 공격력 2.61, 적중 15, 치명타 10.2(1%당).
    # 포에버는 펫이 치명타를 물려받아 치명타를 높게 봄(Wowhead·Method). 지능은 마나·정밀 조준 때문에 조금.
    "HUNTER_beast-mastery": {**_HUNT, "crit": 12},
    "HUNTER_marksmanship": {**_HUNT, "INTELLECT": 0.25, "crit": 11},
    "HUNTER_survival": {**_HUNT, "AGILITY": 1.0, "STAMINA": 0.4, "crit": 10},
    # 방어 전사: WoWSims 방어 탱커 값을 체력 1로 나눔 → 방어 숙련 1.4, 민첩 1.2, 힘 0.67, 방패 피해 방어량 0.6,
    # 방패 막기·회피·무기 막기 1%당 0.6~1.1, 방어도 0.075, 주무기 초당 공격력 5(위협 수준). 적중·치명타는 낮게.
    "WARRIOR_protection": {"STAMINA": 1.0, "DEFENSE_SKILL_RATING": 1.4, "AGILITY": 1.2, "STRENGTH": 0.67,
                           "block_value": 0.6, "block": 0.6, "dodge": 1.1, "parry": 1.1, "armor": 0.075,
                           "ATTACK_POWER": 0.14, "dps": 5.0, "rdps": 0.1, "hit": 0.6, "crit": 0.4},
    # 무기·분노: WoWSims 힘 2.51, 민첩 1.86, 적중 28.7, 치명타 25.1(전투력 1 기준) → 힘 1로 나눔.
    "WARRIOR_arms": {"STRENGTH": 1.0, "AGILITY": 0.74, "STAMINA": 0.2, "ATTACK_POWER": 0.4, "armor": 0.005,
                     "dps": 4.7, "rdps": 0.1, "hit": 11, "crit": 10, "haste": 6},
    "WARRIOR_fury": {"STRENGTH": 1.0, "AGILITY": 0.74, "STAMINA": 0.2, "ATTACK_POWER": 0.4, "armor": 0.005,
                     "dps": 4.0, "rdps": 0.1, "hit": 11.5, "crit": 10, "haste": 6},
}
# 특성을 못 읽었을 때 직업 기본값
WEIGHTS["WARLOCK"] = WEIGHTS["WARLOCK_affliction"]
WEIGHTS["DRUID"] = WEIGHTS["DRUID_balance"]
WEIGHTS["HUNTER"] = WEIGHTS["HUNTER_beast-mastery"]
WEIGHTS["WARRIOR"] = WEIGHTS["WARRIOR_protection"]

# 직업별로 낄 수 있는 방어구(item_subclass id: 1 천, 2 가죽, 3 사슬, 4 판금, 6 방패)와 무기
ARMOR = {"WARLOCK": {1}, "DRUID": {1, 2}, "HUNTER": {1, 2, 3}, "WARRIOR": {1, 2, 3, 4, 6}}
ARMOR_AT_40 = {"HUNTER": 3, "WARRIOR": 4}  # 40레벨부터 배우는 갑옷
WEAPONS = {  # 0 한손도끼 1 양손도끼 2 활 3 총 4 한손둔기 5 양손둔기 6 장창 7 한손검 8 양손검 10 지팡이 13 장착무기 15 단검 16 투척 18 석궁 19 마법봉
    "WARLOCK": {7, 10, 15, 19}, "DRUID": {4, 5, 6, 10, 13, 15},
    "HUNTER": {0, 1, 2, 3, 6, 7, 8, 10, 13, 15, 18}, "WARRIOR": {0, 1, 2, 3, 4, 5, 6, 7, 8, 10, 13, 15, 16, 18},
}
# 한쪽 진영만 평판을 쌓을 수 있는 세력 (얼라이언스 / 호드)
ALLIANCE_REP = {47, 54, 69, 72, 509, 730, 890, 930}
HORDE_REP = {68, 76, 81, 510, 530, 729, 889, 911}
CLASS_ID = {"WARRIOR": 1, "HUNTER": 3, "WARLOCK": 9, "DRUID": 11}

SLOT_OF = {"HEAD": "head", "NECK": "neck", "SHOULDER": "shoulder", "CLOAK": "back", "CHEST": "chest", "ROBE": "chest",
           "WRIST": "wrist", "HAND": "hand", "WAIST": "waist", "LEGS": "leg", "FEET": "foot", "FINGER": "finger",
           "TRINKET": "trinket", "HOLDABLE": "offhand", "SHIELD": "offhand", "WEAPONOFFHAND": "offhand",
           "WEAPON": "weapon1h", "WEAPONMAINHAND": "weapon1h", "TWOHWEAPON": "weapon2h",
           "RANGED": "ranged", "RANGEDRIGHT": "ranged", "THROWN": "ranged"}
SLOT_KO = {"head": "머리", "neck": "목", "shoulder": "어깨", "back": "망토", "chest": "가슴", "wrist": "손목", "hand": "손",
           "waist": "허리", "leg": "다리", "foot": "발", "finger": "반지", "trinket": "장신구", "offhand": "보조장비",
           "weapon": "주무기", "ranged": "원거리"}

PCT = [  # 효과 문장 → 1%당 능력치 (먼저 맞는 것 하나만)
    (re.compile(r"방패.*?(?:막을|방어할) 확률.*?(\d+)%"), "block"),
    (re.compile(r"무기 막기.*?(\d+)%"), "parry"),
    (re.compile(r"회피.*?(\d+)%"), "dodge"),
    (re.compile(r"시전 속도.*?(\d+)%"), "spell_haste"),
    (re.compile(r"공격 속도.*?(\d+)%"), "haste"),
    (re.compile(r"주문.*?극대화.*?(\d+)%"), "spell_crit"),
    (re.compile(r"주문.*?적중.*?(\d+)%"), "spell_hit"),
    (re.compile(r"치명타.*?(\d+)%"), "crit"),
    (re.compile(r"적중.*?(\d+)%"), "hit"),
]
FLAT = [
    (re.compile(r"방패.*?방어량.*?(\d+)"), "block_value"),
    (re.compile(r"방어 숙련.*?(\d+)"), "DEFENSE_SKILL_RATING"),
    (re.compile(r"원거리 전투력이 (\d+)"), "RANGED_ATTACK_POWER"),
    (re.compile(r"전투력이 (\d+)"), "ATTACK_POWER"),
    (re.compile(r"암흑 계열.*?최대 (\d+)"), "BONUS_STAT_SHADOW_DAMAGE_DONE"),
    (re.compile(r"화염 계열.*?최대 (\d+)"), "BONUS_STAT_FIRE_DAMAGE_DONE"),
    (re.compile(r"자연 계열.*?최대 (\d+)"), "BONUS_STAT_NATURE_DAMAGE_DONE"),
    (re.compile(r"모든 주문.*?피해.*?최대 (\d+)"), "SPELL_POWER"),
]


def stats_of(it):
    """아이템(전투정보실 장비 또는 API preview_item)에서 능력치 사전을 만든다."""
    s = {}
    for x in it.get("stats") or []:
        t = (x.get("type") or {}).get("type")
        if t:
            v = x.get("value", 0)
            s[t] = s.get(t, 0) + v
            # 포에버 장비의 등급 능력치: 적중 / 치명타 및 극대화 (1 = 1%) / 추가 방어도
            for k in {"HIT_RATING": ("hit", "spell_hit"), "CRIT_RATING": ("crit", "spell_crit"),
                      "HASTE_RATING": ("haste", "spell_haste"), "EXTRA_ARMOR": ("armor",),
                      "PARRY_RATING": ("parry",), "DODGE_RATING": ("dodge",), "BLOCK_RATING": ("block",),
                      "BLOCK_VALUE": ("block_value",)}.get(t, ()):
                s[k] = s.get(k, 0) + v
    for sp in it.get("spells") or []:
        d = sp.get("description") or ""
        if not d.startswith("착용 효과"):
            continue
        for rx, k in PCT + FLAT:
            m = rx.search(d)
            if m:
                s[k] = s.get(k, 0) + int(m.group(1))
                break
    arm = (it.get("armor") or {}).get("value")
    if arm:
        s["armor"] = arm
    dps = ((it.get("weapon") or {}).get("dps") or {}).get("value")
    if dps:
        inv = (it.get("inventory_type") or {}).get("type")
        s["rdps" if inv in ("RANGED", "RANGEDRIGHT", "THROWN") else "dps"] = dps
    return s


def score(stats, w):
    return sum(v * w.get(k, 0) for k, v in stats.items())


def weights_key(cls, spec_id):
    if cls == "DRUID" and "feral" in (spec_id or ""):
        return "DRUID_feral"
    k = f"{cls}_{spec_id}"
    return k if k in WEIGHTS else cls


def weights_for(cls, spec_id):
    return WEIGHTS[weights_key(cls, spec_id)]


def fetch_profile(slug):
    html = http_get(ARMORY + urllib.parse.quote(slug))
    m = re.search(r"characterProfileInitialState = ([\s\S]*?);?\s*</script>", html)
    c = json.loads(m.group(1))["character"]
    specs = c.get("specs") or []
    main = max(specs, key=lambda s: s.get("spentPoints", 0)) if specs else {}
    return {"slug": slug, "name": f'{c["name"]} {c.get("surname", "")}'.strip(), "level": c["level"],
            "cls": c["class"]["enum"], "cls_ko": c["class"]["name"], "spec": main.get("id", ""),
            "spec_ko": main.get("name", ""), "faction": c["faction"]["enum"], "gear": c.get("gear") or {},
            "race_ko": (c.get("race") or {}).get("name", ""),
            "render": (((c.get("render") or {}).get("foreground") or {}).get("url")
                       or ((c.get("media") or {}).get("main-raw") or {}).get("url")),
            "bg": ((c.get("render") or {}).get("background") or {}).get("url")}


class Api:
    def __init__(self):
        cid, sec = os.environ["BLIZZARD_CLIENT_ID"], os.environ["BLIZZARD_CLIENT_SECRET"]
        req = urllib.request.Request("https://oauth.battle.net/token", data=b"grant_type=client_credentials",
                                     headers={"Authorization": "Basic " + base64.b64encode(f"{cid}:{sec}".encode()).decode(),
                                              "User-Agent": UA})
        self.token = json.loads(urllib.request.urlopen(req, timeout=30).read())["access_token"]
        self.cache = {}

    def get(self, path, **params):
        q = urllib.parse.urlencode({**params, "namespace": NS, "locale": "ko_KR"})
        return json.loads(http_get(f"{API}{path}?{q}", {"Authorization": f"Bearer {self.token}"}))

    def search(self, **params):
        out, page = [], 1
        while True:
            j = self.get("/data/wow/search/item", _pageSize=1000, _page=page, orderby="id", **params)
            out += [r["data"] for r in j.get("results", [])]
            if page >= j.get("pageCount", 1):
                return out
            page += 1

    def icon(self, iid):
        try:
            m = self.get(f"/data/wow/media/item/{iid}")
            return next((a["value"] for a in m.get("assets", []) if a["key"] == "icon"), None)
        except Exception:
            return None

    def item(self, iid):
        if iid not in self.cache:
            try:
                self.cache[iid] = self.get(f"/data/wow/item/{iid}")
            except Exception:
                self.cache[iid] = None
        return self.cache[iid]


def usable(it, ch):
    """이 캐릭터가 지금 낄 수 있는 아이템인가."""
    cls, lvl = ch["cls"], ch["level"]
    if not it.get("is_equippable") or (it.get("quality") or {}).get("type") in ("POOR", "COMMON", "ARTIFACT", "HEIRLOOM"):
        return False
    rl = it.get("required_level") or 1
    if rl > lvl:
        return False
    cid, sub = it["item_class"]["id"], it["item_subclass"]["id"]
    inv = it["inventory_type"]["type"]
    if cid == 4:
        if inv in ("CLOAK", "NECK", "FINGER", "TRINKET", "HOLDABLE"):
            pass
        elif sub not in ARMOR[cls] or (sub == ARMOR_AT_40.get(cls) and lvl < 40):
            return False
    elif cid == 2:
        if sub not in WEAPONS[cls]:
            return False
    else:
        return False
    req = (it.get("preview_item") or {}).get("requirements") or {}
    pc = (req.get("playable_classes") or {}).get("links")
    if pc and CLASS_ID[cls] not in [x.get("id") for x in pc]:
        return False
    fac = ((req.get("faction") or {}).get("value") or {}).get("type")
    if fac and fac != ch["faction"]:
        return False
    rep = ((req.get("reputation") or {}).get("faction") or {}).get("id")
    if rep in (ALLIANCE_REP if ch["faction"] == "HORDE" else HORDE_REP):
        return False
    return SLOT_OF.get(inv) is not None


SOURCES_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "item_sources.json")
SOURCES = json.load(open(SOURCES_PATH, encoding="utf-8")) if os.path.exists(SOURCES_PATH) else {}


RECIPES = {}  # 제작 아이템 이름 → 전문기술 (run() 에서 블리자드 API로 채움)


def load_recipes(api):
    try:
        for p in api.get("/data/wow/profession/index").get("professions", []):
            if not p.get("name"):
                continue
            d = api.get(f"/data/wow/profession/{p['id']}")
            for t in d.get("skill_tiers") or []:
                st = api.get(f"/data/wow/profession/{p['id']}/skill-tier/{t['id']}")
                for c in st.get("categories", []):
                    for r in c.get("recipes", []):
                        RECIPES.setdefault(r["name"], p["name"])
    except Exception as e:
        print("제작법 목록 실패", e, file=sys.stderr)


def where(iid, faction, name=None):
    """구하는 곳 한 줄 (자료: QuestieDB GPLv3 + 블리자드 제작법 목록)."""
    side = "H" if faction == "HORDE" else "A"
    parts = []
    for s in SOURCES.get(str(iid), []):
        if s.get("side") and side not in s["side"]:
            continue
        z = s.get("zone") or ""
        if s["t"] == "drop":
            if s.get("dungeon"):
                parts.append(f'던전 {z} · {"보스 " if s.get("boss") and not s.get("rare") else ""}{s["name"]}')
            elif s.get("rare"):
                parts.append(f'희귀 몹 {s["name"]}' + (f" ({z})" if z else ""))
            else:
                parts.append(f'필드 몬스터 {s["name"]}' + (f" ({z})" if z else ""))
        elif s["t"] == "world":
            parts.append(("던전 드롭" if s.get("dungeon") else "필드 드롭(여러 몹)") + (f" · {z}" if z else ""))
        elif s["t"] == "vendor":
            parts.append(f'상인 {s["name"]}' + (f" ({z})" if z else ""))
        elif s["t"] == "quest":
            parts.append((f'퀘스트 「{s["name"]}」' if s.get("name") else "퀘스트 보상") + (f" ({z})" if z else ""))
        elif s["t"] == "object":
            parts.append("필드 드롭·보물상자")
    if name and name in RECIPES:
        parts.insert(0, f"제작: {RECIPES[name]}")
    return " / ".join(dict.fromkeys(parts))


def advise(api, ch, pool):
    w = weights_for(ch["cls"], ch["spec"])
    gear = ch["gear"]
    cur = {}  # 슬롯 → [(이름, 점수)]
    for k, g in gear.items():
        if not isinstance(g, dict) or k in ("shirt", "tabard"):
            continue
        slot = {"leftFinger": "finger", "rightFinger": "finger", "leftTrinket": "trinket", "rightTrinket": "trinket"}.get(k, k)
        if slot == "weapon":
            slot = "weapon2h" if g["inventory_type"]["type"] == "TWOHWEAPON" else "weapon1h"
        icon = next((a["value"] for a in ((g.get("media") or {}).get("content") or {}).get("assets", [])
                     if a.get("key") == "icon"), None)
        cur.setdefault(slot, []).append({"name": g["name"], "score": round(score(stats_of(g), w), 1), "id": g["id"],
                                         "pv": g, "icon": icon, "gk": k, "url": f"https://www.wowhead.com/forever/ko/item={g['id']}"})
    # 무기: 지금 양손이면 양손끼리, 한손이면 한손끼리 비교
    cands = {}
    for it in pool:
        if not usable(it, ch):
            continue
        slot = SLOT_OF[it["inventory_type"]["type"]]
        if slot not in cur:
            continue
        p = it.get("preview_item") or {}
        st = stats_of(p)
        if not st:
            continue
        s = score(st, w)
        rq = (p.get("requirements") or {}).get("reputation") or {}
        cands.setdefault(slot, []).append({"id": it["id"], "name": it["name"], "rl": it.get("required_level"),
                                            "sub": it["item_subclass"]["name"],
                                            "rep": (rq.get("display_string") or "") if rq else "",
                                            "q": it["quality"]["type"], "score": round(s, 1),
                                            "bind": (p.get("binding") or {}).get("type"),
                                            "stats": {k: v for k, v in st.items() if w.get(k)},
                                            "pv": p, "level": it.get("level")})
    out = []
    for slot, have in cur.items():
        worst = min(have, key=lambda x: x["score"])
        owned = {x["id"] for x in have}
        best = sorted([c for c in cands.get(slot, []) if c["id"] not in owned], key=lambda c: -c["score"])
        seen, picks = set(), []
        for c in best:
            if not c.get("name"):
                continue
            key = json.dumps(c["stats"], sort_keys=True)
            if c["name"] in seen or key in seen:
                continue
            seen.update((c["name"], key))
            gain = c["score"] - worst["score"]
            picks.append({**c, "gain": round(gain, 1), "where": where(c["id"], ch["faction"], c["name"]),
                          "url": f"https://www.wowhead.com/forever/ko/item={c['id']}"})
            if len(picks) == 30:
                break
        out.append({"slot": SLOT_KO.get(slot.replace("weapon1h", "weapon").replace("weapon2h", "weapon"), slot),
                    "key": slot, "now": worst, "have": have, "picks": picks, "pool": len(cands.get(slot, []))})
    order = ["head", "neck", "shoulder", "back", "chest", "wrist", "hand", "waist", "leg", "foot", "finger", "trinket",
             "weapon2h", "weapon1h", "offhand", "ranged"]
    out.sort(key=lambda a: order.index(a["key"]) if a["key"] in order else 99)
    return out


CRAFT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "crafting.json")


def load_crafting():
    """data/crafting.json (전문기술 탭 자료) → 만들어지는 아이템 id → {prof, patterns, trainer}"""
    try:
        d = json.load(open(CRAFT_PATH, encoding="utf-8"))
    except Exception:
        return {}
    return {i["id"]: i for i in d.get("items", [])}


URGENT_LEVEL_GAP = 10   # 캐릭터 레벨보다 이만큼 이상 낮은 아이템
URGENT_GAIN = 0.20      # 1위 추천이 이만큼(20%) 이상 좋으면


def urgent(h, picks, char_level):
    """빨리 바꿔야 하는 아이템이면 이유 한 줄, 아니면 None. 더 좋은 추천이 있을 때만."""
    best = max((p for p in picks), key=lambda p: p["score"], default=None)
    if not best or best["score"] <= h["score"]:
        return None
    lv = h.get("rl") if h.get("rl") and h["rl"] > 1 else h.get("ilvl")
    if lv and char_level - lv >= URGENT_LEVEL_GAP:
        return f"{char_level - lv}레벨 낮은 아이템"
    if best["score"] - h["score"] >= 2 and (h["score"] <= 0 or best["score"] >= h["score"] * (1 + URGENT_GAIN)):
        if h["score"] <= 0:
            return "1위가 훨씬 좋음"
        r = best["score"] / h["score"]
        return f"1위가 {r:.0f}배 좋음" if r >= 2 else f"1위가 {round((r - 1) * 100)}% 더 좋음"
    return None


def run(api=None):
    """친구들 추천을 만들어 돌려준다. 아이템 하나하나 불러오는 데 몇 분 걸린다."""
    from concurrent.futures import ThreadPoolExecutor
    api = api or Api()
    load_recipes(api)
    print("제작법", len(RECIPES), file=sys.stderr)
    chars = []
    for i, slug in enumerate(CONFIG["characters"]):
        if i:
            time.sleep(2)
        try:
            chars.append(fetch_profile(slug))
        except Exception as e:
            print(f"{slug}: {e}", file=sys.stderr)
    if not chars:
        return []
    lvl_min = max(1, min(c["level"] for c in chars) - 8)
    lvl_max = max(c["level"] for c in chars)
    pool = {}
    for cid in (2, 4):
        for it in api.search(**{"required_level": f"[{lvl_min},{lvl_max}]", "item_class.id": str(cid)}):
            pool[it["id"]] = it
    # 검색 결과는 이름이 여러 언어 묶음이라, 아이템을 하나씩 한국어로 다시 불러 온다
    ids = [i for i in pool if (pool[i].get("quality") or {}).get("type") not in ("POOR", "COMMON")]
    with ThreadPoolExecutor(8) as ex:
        fulls = dict(zip(ids, ex.map(api.item, ids)))
    pool = {i: f for i, f in fulls.items() if f}
    print("후보 아이템", len(pool), file=sys.stderr)
    result = []
    for ch in chars:
        ch_pool = [it for it in pool.values() if (it.get("required_level") or 1) >= ch["level"] - 8]
        result.append({k: ch[k] for k in ("slug", "name", "level", "cls", "cls_ko", "spec", "spec_ko", "faction", "race_ko", "render", "bg")} |
                      {"advice": advise(api, ch, ch_pool)})
    # 지금 낀 아이템의 착용 레벨·아이템 레벨 (교체 권고에 씀)
    worn = sorted({h["id"] for c in result for a in c["advice"] for h in a["have"]})
    with ThreadPoolExecutor(8) as ex:
        winfo = dict(zip(worn, ex.map(api.item, worn)))
    for c in result:
        for a in c["advice"]:
            for h in a["have"]:
                it = winfo.get(h["id"]) or {}
                h["rl"] = it.get("required_level") or ((h["pv"].get("requirements") or {}).get("level") or {}).get("value")
                h["ilvl"] = it.get("level")
                h["urgent"] = urgent(h, a["picks"], c["level"])
    # 제작 아이템: 도안의 필요 평판 (블리자드 아이템 정보)
    craft = load_crafting()
    pids = sorted({pt["id"] for c in result for a in c["advice"] for p in a["picks"]
                   for pt in (craft.get(p["id"]) or {}).get("patterns", [])})
    with ThreadPoolExecutor(8) as ex:
        pinfo = dict(zip(pids, ex.map(api.item, pids)))
    for c in result:
        for a in c["advice"]:
            for p in a["picks"]:
                for pt in (craft.get(p["id"]) or {}).get("patterns", []):
                    it = pinfo.get(pt["id"]) or {}
                    rep = ((it.get("preview_item") or it).get("requirements") or {}).get("reputation") or {}
                    if rep.get("display_string"):
                        p.setdefault("pattern_rep", {})[str(pt["id"])] = rep["display_string"]
    need = sorted({p["id"] for c in result for a in c["advice"] for p in a["picks"]})
    with ThreadPoolExecutor(8) as ex:
        icons = dict(zip(need, ex.map(api.icon, need)))
    for c in result:
        for a in c["advice"]:
            for p in a["picks"]:
                p["icon"] = icons.get(p["id"])
    return result


def main():
    result = run()
    import gear_page
    gear_page.write_site(result)
    print("pages", len(result), file=sys.stderr)


if __name__ == "__main__":
    main()
