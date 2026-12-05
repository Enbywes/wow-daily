# 더블체크: 포에버 자료(전투정보실·static-forever-kr)에 주문력 등이 빠진 아이템을 찾는다.
# 옛 와우(classic1x) 자료는 비교용으로만 본다. 결과 자료에는 섞지 않음.
import gzip, base64, json, re, time
from concurrent.futures import ThreadPoolExecutor
import gear_advice as g
api = g.Api()
POW = {"SPELL_POWER","SPELL_DAMAGE_DONE","SPELL_HEALING_DONE","ATTACK_POWER","RANGED_ATTACK_POWER","MANA_REGENERATION",
       "HIT_RATING","CRIT_RATING","DODGE_RATING","PARRY_RATING","BLOCK_RATING","BLOCK_VALUE","DEFENSE_SKILL_RATING"} | {f"BONUS_STAT_{x}_DAMAGE_DONE" for x in ("SHADOW","FIRE","FROST","ARCANE","NATURE","HOLY")}
def raw(i, ns):
    try: return api.get(f"/data/wow/item/{i}", ns=ns) if False else json.loads(g.http_get(f"{g.API}/data/wow/item/{i}?namespace={ns}&locale=ko_KR", {"Authorization": f"Bearer {api.token}"}))
    except Exception: return None
def summary(p):
    st = {(x.get("type") or {}).get("type"): x.get("value") for x in p.get("stats") or []}
    eq = [sp.get("description") for sp in p.get("spells") or [] if (sp.get("description") or "").startswith("착용 효과")]
    return st, eq
chars = []
for slug in g.CONFIG["characters"]:
    try: chars.append(g.fetch_profile(slug)); time.sleep(2)
    except Exception as e: print("ERR", slug, e)
worn = {}
for c in chars:
    for k, it in c["gear"].items():
        if isinstance(it, dict) and k not in ("shirt","tabard"):
            worn.setdefault(it["id"], {"name": it["name"], "who": [], "armory": summary(it)})["who"].append(c["name"])
lmin = max(1, min(c["level"] for c in chars) - 8); lmax = max(c["level"] for c in chars)
pool = {}
for cid in (2, 4):
    for it in api.search(**{"required_level": f"[{lmin},{lmax}]", "item_class.id": str(cid)}):
        if (it.get("quality") or {}).get("type") not in ("POOR","COMMON"): pool[it["id"]] = 1
ids = sorted(set(worn) | set(pool))
def both(i): return i, raw(i, "static-forever-kr"), raw(i, "static-classic1x-kr")
with ThreadPoolExecutor(8) as ex: res = list(ex.map(both, ids))
rows = []
for i, fv, old in res:
    f_st, f_eq = summary((fv or {}).get("preview_item") or {})
    if i in worn and not fv:
        f_st, f_eq = worn[i]["armory"]
    o_st, o_eq = summary((old or {}).get("preview_item") or {})
    f_has = {k for k in f_st if k in POW} | {g._spell_key(d) if hasattr(g,"_spell_key") else None for d in f_eq}
    o_pow = []
    for d in o_eq:
        for rx, k in g.PCT + g.FLAT:
            m = rx.search(d)
            if m: o_pow.append((k, int(m.group(1)), d)); break
        else:
            if re.search("주문|치유|전투력|마나|적중|치명타|막기|회피|방어", d): o_pow.append((None, None, d))
    o_pow += [(k, v, None) for k, v in o_st.items() if k in POW]
    missing = [x for x in o_pow if not (f_st.keys() & POW) and not any(rx.search(d) for d in f_eq for rx, _ in g.PCT + g.FLAT)]
    rows.append({"id": i, "name": (fv or old or {}).get("name") or worn.get(i, {}).get("name"), "worn": worn.get(i, {}).get("who"),
                 "in_forever_api": bool(fv), "f_stats": f_st, "f_eq": f_eq, "o_stats": o_st, "o_eq": o_eq, "missing": missing,
                 "level": (fv or {}).get("required_level")})
print("RESULTZ " + base64.b64encode(gzip.compress(json.dumps({"rows": rows, "chars": [(c["name"], c["level"], c["cls"], c["spec"]) for c in chars]}, ensure_ascii=False).encode(), 9)).decode())
