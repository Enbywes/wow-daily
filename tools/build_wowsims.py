"""WoWSims 포에버 아이템 자료 → data/wowsims_items.json

자료: WoWSims Forever (https://github.com/wowsims/forever, MIT) assets/database/db.json
한국어 이름: QuestieDB (GPLv3) l10n/Forever/lookupItems/koKR.lua

쓰는 법: python3 -I tools/build_wowsims.py <db.json> <QuestieDB 폴더>
"""
import json
import os
import re
import sys

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "wowsims_items.json")

# WoWSims proto/common.proto enum Stat → 블리자드 능력치 이름
STAT = {0: "STRENGTH", 1: "AGILITY", 2: "STAMINA", 3: "INTELLECT", 4: "SPELL_HEALING_DONE", 5: "SPELL_POWER",
        6: "BONUS_STAT_ARCANE_DAMAGE_DONE", 7: "BONUS_STAT_FIRE_DAMAGE_DONE", 8: "BONUS_STAT_FROST_DAMAGE_DONE",
        9: "BONUS_STAT_HOLY_DAMAGE_DONE", 10: "BONUS_STAT_NATURE_DAMAGE_DONE", 11: "BONUS_STAT_SHADOW_DAMAGE_DONE",
        12: "SPELL_PENETRATION", 13: "SPIRIT", 14: "ATTACK_POWER", 15: "RANGED_ATTACK_POWER",
        16: "FERAL_ATTACK_POWER", 17: "HIT_RATING", 18: "CRIT_RATING", 19: "HASTE_RATING",
        20: "ARMOR_PENETRATION_RATING", 21: "EXPERTISE_RATING", 22: "DEFENSE_SKILL_RATING", 23: "BLOCK_RATING",
        24: "BLOCK_VALUE", 25: "DODGE_RATING", 26: "PARRY_RATING", 27: "armor", 28: "EXTRA_ARMOR",
        29: "HEALTH", 30: "MANA", 31: "MANA_REGENERATION", 32: "ARCANE_RESISTANCE", 33: "FIRE_RESISTANCE",
        34: "FROST_RESISTANCE", 35: "NATURE_RESISTANCE", 36: "SHADOW_RESISTANCE"}

INV = {1: "HEAD", 2: "NECK", 3: "SHOULDER", 4: "CLOAK", 5: "CHEST", 6: "WRIST", 7: "HAND", 8: "WAIST", 9: "LEGS",
       10: "FEET", 11: "FINGER", 12: "TRINKET"}
ARMOR_SUB = {1: 1, 2: 2, 3: 3, 4: 4}
# 무기 종류 → (한손 하위 분류, 양손 하위 분류)
WEAPON_SUB = {1: (0, 1), 2: (15, 15), 3: (13, 13), 4: (4, 5), 6: (6, 6), 8: (10, 10), 9: (7, 8)}
RANGED = {1: ("RANGED", 2, 2), 2: ("RANGEDRIGHT", 2, 18), 3: ("RANGEDRIGHT", 2, 3), 4: ("THROWN", 2, 16),
          5: ("RANGEDRIGHT", 2, 19), 6: ("RELIC", 4, 8), 7: ("RELIC", 4, 7), 8: ("RELIC", 4, 9)}
QUALITY = {0: "POOR", 1: "COMMON", 2: "UNCOMMON", 3: "RARE", 4: "EPIC", 5: "LEGENDARY", 6: "ARTIFACT", 7: "HEIRLOOM"}


def ko_names(questie):
    p = os.path.join(questie, "l10n", "Forever", "lookupItems", "koKR.lua")
    out = {}
    for m in re.finditer(r'^\[(\d+)\] = "((?:[^"\\]|\\.)*)"', open(p, encoding="utf-8").read(), re.M):
        out[int(m.group(1))] = m.group(2).replace('\\"', '"')
    return out


def slot_of(it):
    t = it.get("type")
    if t in INV:
        sub = ARMOR_SUB.get(it.get("armorType"), 0)
        if t == 4:
            sub = 1
        return INV[t], 4, sub
    if t == 13:
        w, h = it.get("weaponType"), it.get("handType")
        if w == 7:
            return "SHIELD", 4, 6
        if w == 5:
            return "HOLDABLE", 4, 0
        if w not in WEAPON_SUB:
            return None
        if h == 4:
            return "TWOHWEAPON", 2, WEAPON_SUB[w][1]
        inv = {1: "WEAPONMAINHAND", 3: "WEAPONOFFHAND"}.get(h, "WEAPON")
        return inv, 2, WEAPON_SUB[w][0]
    if t == 14:
        r = RANGED.get(it.get("rangedWeaponType"))
        return r
    return None


def main(db_path, questie):
    db = json.load(open(db_path, encoding="utf-8"))
    names = ko_names(questie)
    out = {}
    for it in db["items"]:
        s = slot_of(it)
        if not s or it.get("reqLvl", 1) > 60:
            continue
        so = (it.get("scalingOptions") or {}).get("0") or {}
        stats = {}
        for k, v in (so.get("stats") or {}).items():
            key = STAT.get(int(k))
            if key and v:
                stats[key] = round(v, 2)
        # 블리자드 자료처럼: 피해·치유가 같으면 '주문력' 하나, 다르면 '주문 공격력'+'주문 치유'
        heal = stats.pop("SPELL_HEALING_DONE", 0)
        if heal and heal != stats.get("SPELL_POWER"):
            if stats.get("SPELL_POWER"):
                stats["SPELL_DAMAGE_DONE"] = stats.pop("SPELL_POWER")
            stats["SPELL_HEALING_DONE"] = heal
        armor = stats.pop("armor", 0)
        # 옛 '전투력 +N'은 근접·원거리 둘 다 올리는데, 블리자드 자료처럼 전투력 하나로만 적는다
        if stats.get("RANGED_ATTACK_POWER") and stats.get("RANGED_ATTACK_POWER") == stats.get("ATTACK_POWER"):
            del stats["RANGED_ATTACK_POWER"]
        e = {"n": names.get(it["id"]), "en": it.get("name"), "rl": it.get("reqLvl", 1), "q": QUALITY.get(it.get("quality"), "COMMON"),
             "inv": s[0], "cls": s[1], "sub": s[2], "ilvl": so.get("ilvl"), "stats": stats}
        if armor:
            e["armor"] = round(armor)
        if so.get("weaponDamageMax"):
            e["dmg"] = [round(so.get("weaponDamageMin", 0)), round(so["weaponDamageMax"])]
            e["speed"] = it.get("weaponSpeed")
        if it.get("factionRestriction"):
            e["fac"] = {1: "ALLIANCE", 2: "HORDE"}.get(it["factionRestriction"])
        if it.get("classAllowlist"):
            e["classes"] = it["classAllowlist"]
        if it.get("unique"):
            e["unique"] = True
        out[str(it["id"])] = e
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    print(len(out), "items,", sum(1 for e in out.values() if e["n"]), "with Korean names")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
