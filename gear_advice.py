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
# 출처 1순위: WoWSims 포에버(github.com/wowsims/forever, MIT) 기본 EP 값을 주 능력치 1로 나눈 값.
#   포에버 장비의 등급 능력치(HIT_RATING 등)는 1점당. 옛 장비의 "착용 효과: … 1%" 는 hit·crit 등 1%당 키로 따로 계산.
# 포에버 시뮬레이터에 기본값이 없는 특성(마법사·흑마법사·회복 드루이드·신성/보호 성기사·복원 주술사)은
#   WoWSims classic·sod 값으로 맞춤. 렙업 중이라 체력은 조금 더 쳐 줌. 비교: docs/stat_weights.md
_PCT_CASTER = {"spell_hit": 12, "spell_crit": 7, "spell_haste": 7}
_PCT_MELEE = {"hit": 11, "crit": 10, "haste": 6}
WEIGHTS = {
    # --- 흑마법사 (포에버 시뮬레이터 기본값 없음 → classic: 주문력 1, 암흑 0.9, 화염 0.1, 지능 0.23, 정신력 0) ---
    # 고통: 암흑만 씀 → 화염 0. 지속 피해는 치명타가 약해 치명타 낮게.
    "WARLOCK_affliction": {"SPELL_POWER": 1, "SPELL_DAMAGE_DONE": 1, "BONUS_STAT_SHADOW_DAMAGE_DONE": 1,
                           "BONUS_STAT_FIRE_DAMAGE_DONE": 0, "INTELLECT": 0.25, "STAMINA": 0.3, "SPIRIT": 0.1,
                           "MANA_REGENERATION": 0.3, "HIT_RATING": 1.2, "CRIT_RATING": 0.6, "HASTE_RATING": 0.9,
                           "SPELL_PENETRATION": 1.0, "rdps": 0.4, **_PCT_CASTER, "spell_crit": 6},
    "WARLOCK_demonology": {"SPELL_POWER": 1, "SPELL_DAMAGE_DONE": 1, "BONUS_STAT_SHADOW_DAMAGE_DONE": 1,
                           "BONUS_STAT_FIRE_DAMAGE_DONE": 0.2, "INTELLECT": 0.25, "STAMINA": 0.4, "SPIRIT": 0.1,
                           "MANA_REGENERATION": 0.3, "HIT_RATING": 1.2, "CRIT_RATING": 0.8, "HASTE_RATING": 0.9,
                           "SPELL_PENETRATION": 1.0, "rdps": 0.4, **_PCT_CASTER},
    "WARLOCK_destruction": {"SPELL_POWER": 1, "SPELL_DAMAGE_DONE": 1, "BONUS_STAT_FIRE_DAMAGE_DONE": 1,
                            "BONUS_STAT_SHADOW_DAMAGE_DONE": 0.9, "INTELLECT": 0.25, "STAMINA": 0.3, "SPIRIT": 0.1,
                            "MANA_REGENERATION": 0.3, "HIT_RATING": 1.2, "CRIT_RATING": 0.9, "HASTE_RATING": 0.9,
                            "SPELL_PENETRATION": 1.0, "rdps": 0.4, **_PCT_CASTER, "spell_crit": 8},
    # --- 드루이드 ---
    # 표범(포에버 CatEp, 민첩 1로 나눔): 힘 0.88, 전투력 0.36, 적중 0.85, 치명타 0.78, 숙련 0.81, 가속 0.31 (1점당)
    "DRUID_feral": {"AGILITY": 1, "STRENGTH": 0.88, "ATTACK_POWER": 0.36, "HIT_RATING": 0.85, "CRIT_RATING": 0.78,
                    "EXPERTISE_RATING": 0.81, "HASTE_RATING": 0.31, "ARMOR_PENETRATION_RATING": 0.12,
                    "INTELLECT": 0.08, "SPIRIT": 0.03, "MANA_REGENERATION": 0.1, "STAMINA": 0.3, "armor": 0.02,
                    **_PCT_MELEE, "crit": 12},
    # 곰(포에버 BearEp, 체력 1로 나눔) — 특성 이름은 같은 '야성'이라 곰 전용 캐릭터가 생기면 쓸 수 있게 둠
    "DRUID_bear": {"STAMINA": 1, "STRENGTH": 0.41, "AGILITY": 0.34, "ATTACK_POWER": 0.19, "HIT_RATING": 0.75,
                   "CRIT_RATING": 0.32, "HASTE_RATING": 0.28, "EXPERTISE_RATING": 1.46, "DEFENSE_SKILL_RATING": 0.44,
                   "armor": 0.2, "dodge": 1.0, **_PCT_MELEE},
    # 조화(포에버): 주문 공격력 1, 비전 0.62, 자연 0.38, 지능 0.23, 적중 1.15, 치명타 0.72, 가속 1.0
    "DRUID_balance": {"SPELL_POWER": 1, "SPELL_DAMAGE_DONE": 1, "BONUS_STAT_ARCANE_DAMAGE_DONE": 0.62,
                      "BONUS_STAT_NATURE_DAMAGE_DONE": 0.38, "INTELLECT": 0.23, "SPIRIT": 0.02,
                      "MANA_REGENERATION": 0.08, "HIT_RATING": 1.15, "CRIT_RATING": 0.72, "HASTE_RATING": 1.0,
                      "STAMINA": 0.3, **_PCT_CASTER},
    # 회복(포에버 기본값 없음 → 신성 사제 값과 비슷하게)
    "DRUID_restoration": {"SPELL_HEALING_DONE": 1, "SPELL_POWER": 1, "INTELLECT": 0.35, "SPIRIT": 0.35,
                          "MANA_REGENERATION": 0.6, "CRIT_RATING": 0.35, "HASTE_RATING": 0.5, "STAMINA": 0.25,
                          "spell_crit": 5, "spell_haste": 6},
    # --- 사냥꾼 (포에버, 민첩 1 기준) ---
    # 야수·사격: 원거리 "Turret" 값 — 지능은 0.81이지만 천 지능 장비가 위로 올라오지 않게 렙업용으로 0.5, 원거리 무기 3.29, 적중 1.32, 치명타 0.87, 가속 0.71
    "HUNTER_beast-mastery": {"AGILITY": 1, "INTELLECT": 0.5, "SPIRIT": 0.21, "RANGED_ATTACK_POWER": 0.34,
                             "ATTACK_POWER": 0.1, "ARMOR_PENETRATION_RATING": 0.12, "HIT_RATING": 1.32,
                             "CRIT_RATING": 0.87, "HASTE_RATING": 0.71, "MANA_REGENERATION": 0.66, "STAMINA": 0.3,
                             "rdps": 3.29, "armor": 0.005, **_PCT_MELEE, "hit": 15, "crit": 12},
    "HUNTER_marksmanship": {"AGILITY": 1, "INTELLECT": 0.5, "SPIRIT": 0.21, "RANGED_ATTACK_POWER": 0.34,
                            "ATTACK_POWER": 0.1, "ARMOR_PENETRATION_RATING": 0.12, "HIT_RATING": 1.32,
                            "CRIT_RATING": 0.87, "HASTE_RATING": 0.71, "MANA_REGENERATION": 0.66, "STAMINA": 0.3,
                            "rdps": 3.29, "armor": 0.005, **_PCT_MELEE, "hit": 15, "crit": 11},
    # 생존: 근접도 섞는 'Weave' 값 — 힘 0.22, 지능 0.44, 근접 무기 2.93, 원거리 무기 1.63, 숙련 0.64
    "HUNTER_survival": {"AGILITY": 1, "STRENGTH": 0.22, "INTELLECT": 0.44, "SPIRIT": 0.03, "ATTACK_POWER": 0.2,
                        "RANGED_ATTACK_POWER": 0.19, "ARMOR_PENETRATION_RATING": 0.14, "HIT_RATING": 1.43,
                        "CRIT_RATING": 0.83, "HASTE_RATING": 0.52, "EXPERTISE_RATING": 0.64, "MANA_REGENERATION": 0.1,
                        "STAMINA": 0.35, "dps": 2.93, "rdps": 1.63, "armor": 0.005, **_PCT_MELEE, "hit": 15},
    # --- 전사 (포에버, 힘 1 / 방어는 체력 1 기준) ---
    "WARRIOR_arms": {"STRENGTH": 1, "AGILITY": 0.8, "ATTACK_POWER": 0.45, "ARMOR_PENETRATION_RATING": 0.21,
                     "HIT_RATING": 2.29, "HASTE_RATING": 0.59, "CRIT_RATING": 1.05, "EXPERTISE_RATING": 0.71,
                     "STAMINA": 0.2, "dps": 7.6, "armor": 0.005, **_PCT_MELEE},
    "WARRIOR_fury": {"STRENGTH": 1, "AGILITY": 0.77, "ATTACK_POWER": 0.45, "ARMOR_PENETRATION_RATING": 0.18,
                     "HIT_RATING": 0.77, "HASTE_RATING": 0.8, "CRIT_RATING": 1.03, "EXPERTISE_RATING": 1.07,
                     "STAMINA": 0.2, "dps": 5.72, "armor": 0.005, **_PCT_MELEE},
    # 방어(포에버 'Balanced'): 체력 1, 숙련 1.8, 방패 피해 방어량 0.7, 힘 0.55, 민첩 0.5, 방어 0.36, 치명타 0.37
    "WARRIOR_protection": {"STAMINA": 1, "EXPERTISE_RATING": 1.8, "BLOCK_VALUE": 0.7, "block_value": 0.7,
                           "STRENGTH": 0.55, "AGILITY": 0.5, "DEFENSE_SKILL_RATING": 0.36, "CRIT_RATING": 0.37,
                           "ATTACK_POWER": 0.23, "HASTE_RATING": 0.23, "PARRY_RATING": 0.11, "DODGE_RATING": 0.1,
                           "ARMOR_PENETRATION_RATING": 0.1, "HIT_RATING": 0.04, "HEALTH_REGEN": 0.06, "armor": 0.06,
                           "dps": 1.2, "block": 0.6, "dodge": 1.1, "parry": 1.1, "hit": 0.6, "crit": 0.4},
    # --- 성기사 ---
    "PALADIN_holy": {"SPELL_HEALING_DONE": 1, "SPELL_POWER": 1, "INTELLECT": 0.6, "SPIRIT": 0.2,
                     "MANA_REGENERATION": 0.8, "CRIT_RATING": 0.6, "HASTE_RATING": 0.4, "STAMINA": 0.25,
                     "spell_crit": 8, "spell_haste": 6},
    "PALADIN_protection": {"STAMINA": 1, "EXPERTISE_RATING": 1.5, "BLOCK_VALUE": 0.8, "block_value": 0.8,
                           "STRENGTH": 0.5, "AGILITY": 0.5, "DEFENSE_SKILL_RATING": 0.4, "SPELL_POWER": 0.4,
                           "SPELL_DAMAGE_DONE": 0.4, "CRIT_RATING": 0.3, "INTELLECT": 0.2, "PARRY_RATING": 0.12,
                           "DODGE_RATING": 0.1, "armor": 0.06, "dps": 1.2, "block": 0.8, "dodge": 1.1, "parry": 1.1},
    # 징벌(포에버, 힘 1로 나눔): 민첩 0.8, 지능 0.62, 주문 공격력 0.81, 신성 0.66, 숙련 2.27, 적중 3.2, 무기 5.9
    "PALADIN_retribution": {"STRENGTH": 1, "AGILITY": 0.8, "INTELLECT": 0.62, "SPELL_DAMAGE_DONE": 0.81,
                            "SPELL_POWER": 0.81, "BONUS_STAT_HOLY_DAMAGE_DONE": 0.66, "SPELL_PENETRATION": 0.28,
                            "ATTACK_POWER": 0.42, "HIT_RATING": 3.2, "CRIT_RATING": 1.14, "HASTE_RATING": 1.47,
                            "ARMOR_PENETRATION_RATING": 0.1, "EXPERTISE_RATING": 2.27, "STAMINA": 0.2, "dps": 5.9,
                            "armor": 0.005, **_PCT_MELEE},
    # --- 도적 (포에버, 민첩 1로 나눔) ---
    "ROGUE_assassination": {"AGILITY": 1, "STRENGTH": 0.53, "ATTACK_POWER": 0.49, "CRIT_RATING": 0.98,
                            "HASTE_RATING": 0.94, "HIT_RATING": 1.36, "EXPERTISE_RATING": 1.34,
                            "ARMOR_PENETRATION_RATING": 0.19, "SPELL_PENETRATION": 0.32, "STAMINA": 0.3,
                            "dps": 4.1, "armor": 0.005, **_PCT_MELEE, "crit": 12},
    "ROGUE_combat": {"AGILITY": 1, "STRENGTH": 0.56, "ATTACK_POWER": 0.51, "CRIT_RATING": 0.87, "HASTE_RATING": 0.88,
                     "HIT_RATING": 1.23, "EXPERTISE_RATING": 1.3, "ARMOR_PENETRATION_RATING": 0.21, "STAMINA": 0.3,
                     "dps": 5.4, "armor": 0.005, **_PCT_MELEE},
    "ROGUE_subtlety": {"AGILITY": 1, "STRENGTH": 0.57, "ATTACK_POWER": 0.52, "CRIT_RATING": 0.84, "HASTE_RATING": 0.74,
                       "HIT_RATING": 1.1, "EXPERTISE_RATING": 1.25, "ARMOR_PENETRATION_RATING": 0.17, "STAMINA": 0.35,
                       "dps": 5.4, "armor": 0.005, **_PCT_MELEE},
    # --- 사제 (포에버) ---
    # 암흑: 주문 공격력·암흑 1, 주문 관통 2.49(!), 적중 1.2, 치명타 0.99, 지능 0.26, 가속은 거의 0
    "PRIEST_shadow": {"SPELL_POWER": 1, "SPELL_DAMAGE_DONE": 1, "BONUS_STAT_SHADOW_DAMAGE_DONE": 1,
                      "SPELL_PENETRATION": 2.49, "HIT_RATING": 1.2, "CRIT_RATING": 0.99, "INTELLECT": 0.26,
                      "STAMINA": 0.3, "SPIRIT": 0.1, "MANA_REGENERATION": 0.1, **_PCT_CASTER},
    "PRIEST_discipline": {"SPELL_HEALING_DONE": 1, "SPELL_POWER": 1, "CRIT_RATING": 0.7, "HASTE_RATING": 0.15,
                          "INTELLECT": 0.2, "SPIRIT": 0.15, "MANA_REGENERATION": 0.4, "STAMINA": 0.25,
                          "spell_crit": 8, "spell_haste": 3},
    "PRIEST_holy": {"SPELL_HEALING_DONE": 1, "SPELL_POWER": 1, "CRIT_RATING": 0.3, "HASTE_RATING": 0.5,
                    "INTELLECT": 0.35, "SPIRIT": 0.3, "MANA_REGENERATION": 0.6, "STAMINA": 0.25,
                    "spell_crit": 4, "spell_haste": 6},
    # --- 주술사 (포에버) ---
    "SHAMAN_elemental": {"SPELL_POWER": 1, "SPELL_DAMAGE_DONE": 1, "BONUS_STAT_NATURE_DAMAGE_DONE": 0.69,
                         "BONUS_STAT_FIRE_DAMAGE_DONE": 0.31, "SPELL_PENETRATION": 1.81, "HIT_RATING": 1.18,
                         "CRIT_RATING": 0.61, "HASTE_RATING": 1.23, "INTELLECT": 0.19, "SPIRIT": 0.02,
                         "MANA_REGENERATION": 0.04, "STAMINA": 0.3, **_PCT_CASTER},
    # 고양(힘 1로 나눔): 민첩 0.7, 지능 1.0(!), 적중 3.5, 숙련 2.28, 치명타 1.32, 주문 공격력 0.63, 무기 6.56
    "SHAMAN_enhancement": {"STRENGTH": 1, "AGILITY": 0.7, "INTELLECT": 1.0, "SPIRIT": 0.13, "ATTACK_POWER": 0.45,
                           "HIT_RATING": 3.5, "CRIT_RATING": 1.32, "HASTE_RATING": 1.15, "EXPERTISE_RATING": 2.28,
                           "ARMOR_PENETRATION_RATING": 0.18, "SPELL_DAMAGE_DONE": 0.63, "SPELL_POWER": 0.63,
                           "BONUS_STAT_FIRE_DAMAGE_DONE": 0.31, "BONUS_STAT_NATURE_DAMAGE_DONE": 0.31,
                           "SPELL_PENETRATION": 1.4, "STAMINA": 0.2, "dps": 6.56, "armor": 0.005, **_PCT_MELEE},
    "SHAMAN_restoration": {"SPELL_HEALING_DONE": 1, "SPELL_POWER": 1, "INTELLECT": 0.4, "SPIRIT": 0.2,
                           "MANA_REGENERATION": 1.0, "CRIT_RATING": 0.4, "HASTE_RATING": 0.5, "STAMINA": 0.25,
                           "spell_crit": 5, "spell_haste": 6},
    # --- 마법사 (포에버 기본값 없음 → 자기 계열만 1, 나머지 0) ---
    "MAGE_arcane": {"SPELL_POWER": 1, "SPELL_DAMAGE_DONE": 1, "BONUS_STAT_ARCANE_DAMAGE_DONE": 1, "INTELLECT": 0.45,
                    "SPIRIT": 0.25, "MANA_REGENERATION": 0.3, "HIT_RATING": 1.2, "CRIT_RATING": 0.8, "HASTE_RATING": 1.0,
                    "SPELL_PENETRATION": 1.0, "STAMINA": 0.3, "rdps": 0.4, **_PCT_CASTER},
    "MAGE_fire": {"SPELL_POWER": 1, "SPELL_DAMAGE_DONE": 1, "BONUS_STAT_FIRE_DAMAGE_DONE": 1, "INTELLECT": 0.3,
                  "SPIRIT": 0.1, "MANA_REGENERATION": 0.3, "HIT_RATING": 1.2, "CRIT_RATING": 1.0, "HASTE_RATING": 0.9,
                  "SPELL_PENETRATION": 1.0, "STAMINA": 0.3, "rdps": 0.4, **_PCT_CASTER, "spell_crit": 10},
    "MAGE_frost": {"SPELL_POWER": 1, "SPELL_DAMAGE_DONE": 1, "BONUS_STAT_FROST_DAMAGE_DONE": 1, "INTELLECT": 0.3,
                   "SPIRIT": 0.1, "MANA_REGENERATION": 0.3, "HIT_RATING": 1.2, "CRIT_RATING": 0.7, "HASTE_RATING": 0.9,
                   "SPELL_PENETRATION": 1.0, "STAMINA": 0.3, "rdps": 0.4, **_PCT_CASTER},
}
# 같은 수치면 모든 계열 주문력이 한 계열 공격력보다 조금 낫다(다른 계열 주문에도 붙으니까, 명각 12-05).
_SCHOOLS = ("SHADOW", "FIRE", "FROST", "ARCANE", "NATURE", "HOLY")
for _w in WEIGHTS.values():
    _top = max(_w.get(f"BONUS_STAT_{x}_DAMAGE_DONE", 0) for x in _SCHOOLS)
    for _k in ("SPELL_POWER", "SPELL_DAMAGE_DONE"):
        if _top and _w.get(_k, 0) and _w[_k] <= _top:
            _w[_k] = round(_top + 0.05, 2)
# 특성을 못 읽었을 때 직업 기본값
for _c, _k in {"WARLOCK": "WARLOCK_affliction", "DRUID": "DRUID_balance", "HUNTER": "HUNTER_beast-mastery",
               "WARRIOR": "WARRIOR_protection", "MAGE": "MAGE_frost", "PRIEST": "PRIEST_holy",
               "SHAMAN": "SHAMAN_elemental", "PALADIN": "PALADIN_retribution", "ROGUE": "ROGUE_combat"}.items():
    WEIGHTS[_c] = WEIGHTS[_k]
# 전문기술 탭은 친구들 직업 기준만 순위를 매긴다 (tools/build_crafting.py)
WEIGHTS_CRAFT = {k: WEIGHTS[k] for k in ("WARLOCK", "DRUID_feral", "DRUID", "HUNTER")}

# 직업별로 낄 수 있는 방어구(item_subclass id: 1 천, 2 가죽, 3 사슬, 4 판금, 6 방패)와 무기
ARMOR = {"WARLOCK": {1}, "MAGE": {1}, "PRIEST": {1}, "DRUID": {1, 2}, "ROGUE": {1, 2}, "HUNTER": {1, 2, 3}, "SHAMAN": {1, 2, 3, 6},
         "WARRIOR": {1, 2, 3, 4, 6}, "PALADIN": {1, 2, 3, 4, 6}}
ARMOR_AT_40 = {"HUNTER": 3, "SHAMAN": 3, "WARRIOR": 4, "PALADIN": 4}  # 40레벨부터 배우는 갑옷
WEAPONS = {  # 0 한손도끼 1 양손도끼 2 활 3 총 4 한손둔기 5 양손둔기 6 장창 7 한손검 8 양손검 10 지팡이 13 장착무기 15 단검 16 투척 18 석궁 19 마법봉
    "WARLOCK": {7, 10, 15, 19}, "DRUID": {4, 5, 6, 10, 13, 15},
    "HUNTER": {0, 1, 2, 3, 6, 7, 8, 10, 13, 15, 18}, "WARRIOR": {0, 1, 2, 3, 4, 5, 6, 7, 8, 10, 13, 15, 16, 18},
    "MAGE": {7, 10, 15, 19}, "PRIEST": {4, 10, 15, 19}, "SHAMAN": {0, 1, 4, 5, 10, 13, 15},
    "PALADIN": {0, 1, 4, 5, 6, 7, 8}, "ROGUE": {2, 3, 4, 7, 13, 15, 16, 18},
}
# 한쪽 진영만 평판을 쌓을 수 있는 세력 (얼라이언스 / 호드)
ALLIANCE_REP = {47, 54, 69, 72, 509, 730, 890, 930}
HORDE_REP = {68, 76, 81, 510, 530, 729, 889, 911}
CLASS_ID = {"WARRIOR": 1, "PALADIN": 2, "HUNTER": 3, "ROGUE": 4, "PRIEST": 5, "SHAMAN": 7, "MAGE": 8,
            "WARLOCK": 9, "DRUID": 11}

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
    (re.compile(r"냉기 계열.*?최대 (\d+)"), "BONUS_STAT_FROST_DAMAGE_DONE"),
    (re.compile(r"비전 계열.*?최대 (\d+)"), "BONUS_STAT_ARCANE_DAMAGE_DONE"),
    (re.compile(r"신성 계열.*?최대 (\d+)"), "BONUS_STAT_HOLY_DAMAGE_DONE"),
    (re.compile(r"모든 주문.*?피해.*?최대 (\d+)"), "SPELL_POWER"),
    (re.compile(r"치유량.*?최대 (\d+)"), "SPELL_HEALING_DONE"),
    (re.compile(r"5초마다 (\d+)의 마나"), "MANA_REGENERATION"),
]


def stats_of(it):
    """아이템(전투정보실 장비 또는 API preview_item)에서 능력치 사전을 만든다."""
    s = {}
    for x in it.get("stats") or []:
        t = (x.get("type") or {}).get("type")
        if t:
            v = x.get("value", 0)
            s[t] = s.get(t, 0) + v
            # 포에버 등급 능력치(HIT_RATING 등)는 이름 그대로 1점당 가중치로 계산. 추가 방어도만 방어도에 더함.
            for k in {"EXTRA_ARMOR": ("armor",)}.get(t, ()):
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
            "talent_specs": [{"name": s.get("name"), "icon": s.get("icon"), "points": s.get("spentPoints", 0),
                              "talents": [{"id": t.get("id"), "rank": t.get("rank", 0)} for t in s.get("talents") or []]}
                             for s in specs],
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

# WoWSims 포에버(github.com/wowsims/forever, MIT) 아이템 능력치. 만드는 법: tools/build_wowsims.py
# 블리자드 자료에 빠진 능력치(예: 무기의 주문력)와 블리자드 API에 없는 포에버 아이템을 여기서 채운다.
WS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "wowsims_items.json")
WS = json.load(open(WS_PATH, encoding="utf-8")) if os.path.exists(WS_PATH) else {}
STAT_KO = {"STRENGTH": "힘", "AGILITY": "민첩성", "STAMINA": "체력", "INTELLECT": "지능", "SPIRIT": "정신력",
           "SPELL_POWER": "주문력", "SPELL_DAMAGE_DONE": "주문 공격력", "SPELL_HEALING_DONE": "주문 치유",
           "BONUS_STAT_SHADOW_DAMAGE_DONE": "암흑 공격력", "BONUS_STAT_FIRE_DAMAGE_DONE": "화염 공격력",
           "BONUS_STAT_FROST_DAMAGE_DONE": "냉기 공격력", "BONUS_STAT_ARCANE_DAMAGE_DONE": "비전 공격력",
           "BONUS_STAT_NATURE_DAMAGE_DONE": "자연 공격력", "BONUS_STAT_HOLY_DAMAGE_DONE": "신성 공격력",
           "ATTACK_POWER": "전투력", "RANGED_ATTACK_POWER": "원거리 전투력", "FERAL_ATTACK_POWER": "야성 전투력",
           "HIT_RATING": "적중도", "CRIT_RATING": "치명타 및 극대화 등급", "HASTE_RATING": "가속 등급",
           "ARMOR_PENETRATION_RATING": "방어구 관통력", "EXPERTISE_RATING": "숙련도", "DEFENSE_SKILL_RATING": "방어 숙련도",
           "BLOCK_RATING": "방패 막기 등급", "BLOCK_VALUE": "방패 피해 방어량", "DODGE_RATING": "회피 등급",
           "PARRY_RATING": "무기 막기 등급", "EXTRA_ARMOR": "추가 방어도", "MANA_REGENERATION": "5초당 마나 회복",
           "SPELL_PENETRATION": "주문 관통력", "HEALTH": "생명력", "MANA": "마나",
           "ARCANE_RESISTANCE": "비전 저항력", "FIRE_RESISTANCE": "화염 저항력", "FROST_RESISTANCE": "냉기 저항력",
           "NATURE_RESISTANCE": "자연 저항력", "SHADOW_RESISTANCE": "암흑 저항력"}
BASE_STATS = {"STRENGTH", "AGILITY", "STAMINA", "INTELLECT", "SPIRIT"}
INV_KO = {"HEAD": "머리", "NECK": "목", "SHOULDER": "어깨", "CLOAK": "등", "CHEST": "가슴", "WRIST": "손목", "HAND": "손",
          "WAIST": "허리", "LEGS": "다리", "FEET": "발", "FINGER": "손가락", "TRINKET": "장신구", "WEAPONMAINHAND": "주장비",
          "WEAPONOFFHAND": "보조장비", "WEAPON": "한손", "TWOHWEAPON": "양손", "HOLDABLE": "보조장비", "SHIELD": "보조장비",
          "RANGED": "원거리", "RANGEDRIGHT": "원거리", "THROWN": "투척", "RELIC": "유물"}
SUB_KO = {(2, 0): "도끼", (2, 1): "도끼", (2, 2): "활", (2, 3): "총", (2, 4): "둔기", (2, 5): "둔기", (2, 6): "장창",
          (2, 7): "도검", (2, 8): "도검", (2, 10): "지팡이", (2, 13): "장착 무기", (2, 15): "단검", (2, 16): "투척 무기",
          (2, 18): "석궁", (2, 19): "마법봉", (4, 0): "기타", (4, 1): "천", (4, 2): "가죽", (4, 3): "사슬", (4, 4): "판금",
          (4, 6): "방패", (4, 7): "성서", (4, 8): "우상", (4, 9): "토템"}
QUALITY_KO = {"UNCOMMON": "고급", "RARE": "희귀", "EPIC": "영웅", "LEGENDARY": "전설"}


def ws_stat(k, v):
    v = int(v) if v == int(v) else v
    return {"type": {"type": k, "name": STAT_KO.get(k, k)}, "value": v, "is_equip_bonus": k not in BASE_STATS,
            "display": {"display_string": f"{STAT_KO.get(k, k)} +{v}"}, "_ws": True}


def merge_ws(p, iid):
    """블리자드 자료(p)에 빠진 능력치를 WoWSims 포에버 자료로 채운다. 채운 능력치 이름 목록을 돌려준다."""
    e = WS.get(str(iid))
    if not e:
        return []
    have = {(x.get("type") or {}).get("type") for x in p.get("stats") or []}
    # 블리자드가 '주문 공격력+주문 치유'로 적었으면 같은 뜻의 '주문력'은 더하지 않는다
    if "SPELL_DAMAGE_DONE" in have:
        have.add("SPELL_POWER")
    added = [k for k in e["stats"] if k not in have]
    if added:
        p["stats"] = list(p.get("stats") or []) + [ws_stat(k, e["stats"][k]) for k in added]
    return added


def ws_item(iid):
    """블리자드 API에 없는 포에버 아이템을 WoWSims 자료로 블리자드 아이템 모양으로 만든다."""
    e = WS[str(iid)]
    q = {"type": e["q"], "name": QUALITY_KO.get(e["q"], "")}
    inv = {"type": e["inv"], "name": INV_KO.get(e["inv"], "")}
    sub = {"id": e["sub"], "name": SUB_KO.get((e["cls"], e["sub"]), "")}
    p = {"name": e["n"], "quality": q, "inventory_type": inv, "item_subclass": sub,
         "stats": [ws_stat(k, v) for k, v in e["stats"].items()], "_ws": True,
         "requirements": {"level": {"value": e["rl"], "display_string": f"최소 요구 레벨 {e['rl']}"}}}
    if e.get("armor"):
        p["armor"] = {"value": e["armor"], "display": {"display_string": f"방어도 {e['armor']}"}}
    if e.get("dmg"):
        sp = e.get("speed") or 0
        dps = (e["dmg"][0] + e["dmg"][1]) / 2 / sp if sp else 0
        p["weapon"] = {"damage": {"display_string": f"공격력 {e['dmg'][0]} - {e['dmg'][1]}"},
                       "attack_speed": {"display_string": f"속도 {sp:.2f}"},
                       "dps": {"value": round(dps, 1), "display_string": f"(초당 공격력 {dps:.1f})"}}
    if e.get("fac"):
        p["requirements"]["faction"] = {"value": {"type": e["fac"]}}
    if e.get("classes"):
        p["requirements"]["playable_classes"] = {"links": [{"id": c} for c in e["classes"]]}
    return {"id": int(iid), "name": e["n"], "required_level": e["rl"], "level": e.get("ilvl"), "is_equippable": True,
            "quality": q, "item_class": {"id": e["cls"]}, "item_subclass": sub, "inventory_type": inv,
            "preview_item": p, "_ws": True}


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
    # 전투정보실 장비 자료에 빠진 능력치(예: 무기의 주문력)를 WoWSims 포에버 자료로 채운다
    for c in chars:
        for g in c["gear"].values():
            if isinstance(g, dict) and g.get("id"):
                merge_ws(g, g["id"])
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
    for i, f in pool.items():
        merge_ws(f.setdefault("preview_item", {}), i)
    # 블리자드 API에 없는 포에버 아이템 (WoWSims 포에버 자료 + QuestieDB 포에버 한국어 이름)
    for k, e in WS.items():
        if int(k) not in pool and e.get("n") and lvl_min <= e["rl"] <= lvl_max and e["q"] not in ("POOR", "COMMON"):
            pool[int(k)] = ws_item(k)
    print("후보 아이템", len(pool), file=sys.stderr)
    result = []
    for ch in chars:
        ch_pool = [it for it in pool.values() if (it.get("required_level") or 1) >= ch["level"] - 8]
        result.append({k: ch[k] for k in ("slug", "name", "level", "cls", "cls_ko", "spec", "spec_ko", "faction", "race_ko", "render", "bg", "talent_specs")} |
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
                h["ilvl"] = it.get("level") or (WS.get(str(h["id"])) or {}).get("ilvl")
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
