"""ForG(forg.gg) 레벨별·특성별 BiS를 장비창 모양 페이지로 만든다.

ForG 운영자 허락 조건(2026-12-11):
- 하루 1회까지, 페이지 사이 몇 초 간격으로만 읽기
- "출처: ForG (forg.gg)" + 특성 페이지 링크 + 가져온 날짜 표시
- 비상업, ForG 자료를 다른 곳에 다시 배포하지 않기
그래서 ForG에서 읽은 원자료(텍스트)는 이 공개 저장소에 넣지 않는다. 원자료는 비공개 폴더에 두고,
이 스크립트로 보기용 페이지(forg/*.html)만 만들어 넣는다.

쓰는 법:  python tools/forg/build.py <원자료 폴더> <가져온 날짜 YYYY-MM-DD>
원자료 폴더: <직업>.txt(ForG 장비 추천 페이지 '자세히' 글), armory.txt·names.txt·stats.txt(전투정보실 지금 장비)
"""
import html
import json
import os
import re
import sys
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import gear_page as gp  # noqa: E402
from tools.forg.estimate import Model  # noqa: E402

e = html.escape
OUT = os.path.join(ROOT, "forg")

# 캐릭터 → ForG 직업·특성 (특성은 전투정보실에서 가장 많이 찍은 특성)
CHARS = [
    {"slug": "주아란-야수", "short": "주아란", "name": "주아란 야수", "file": "druid", "cls": "드루이드", "spec": "야성(표범)",
     "forg": ("druid", "feral-cat"), "race": "tauren"},
    {"slug": "honeyfist-warlock", "short": "honeyfist", "name": "Honeyfist Warlock", "file": "warlock", "cls": "흑마법사",
     "spec": "악마", "forg": ("warlock", "demonology"), "race": "undead"},
    {"slug": "덕수리-노지미깡", "short": "덕수리", "name": "덕수리 노지미깡", "file": "hunter", "cls": "사냥꾼", "spec": "야수",
     "forg": ("hunter", "beast-mastery"), "race": "troll"},
    {"slug": "노랑-고래", "short": "노랑", "name": "노랑 고래", "file": "warrior", "cls": "전사", "spec": "분노",
     "forg": ("warrior", "fury"), "race": "tauren"},
]

# ForG 칸 이름 → 전투정보실 칸
FORG_SLOT = {"Head": "head", "머리": "head", "Neck": "neck", "목": "neck", "Shoulder": "shoulder", "어깨": "shoulder",
             "Back": "back", "망토": "back", "Chest": "chest", "가슴": "chest", "Wrist": "wrist", "손목": "wrist",
             "Hands": "hand", "손": "hand", "Waist": "waist", "허리": "waist", "Legs": "leg", "다리": "leg",
             "Feet": "foot", "발": "foot", "Finger": "finger", "반지": "finger", "Trinket": "trinket", "장신구": "trinket",
             "Two-Hand": "2h", "양손 무기": "2h", "One-Hand": "1h", "Main": "main", "Off": "off", "Held": "held",
             "Ranged": "ranged"}
SLOT_LIST = {"head": "head", "neck": "neck", "shoulder": "shoulder", "back": "back", "chest": "chest", "wrist": "wrist",
             "hand": "hand", "waist": "waist", "leg": "leg", "foot": "foot", "leftFinger": "finger",
             "rightFinger": "finger", "leftTrinket": "trinket", "rightTrinket": "trinket", "ranged": "ranged"}
LABEL = dict(gp.LEFT + gp.RIGHT + gp.BOTTOM)
LABEL["back"] = "망토"
STAT_RX = re.compile(r"^[가-힣 ]+ -?[\d.]+%?(·[가-힣 ]+ -?[\d.]+%?)*$")
WHERE_KO = {"WD": "월드 드랍", "AH": "경매장 거래"}
NOT_PLACE = {"제작", "월드 드랍", "퀘스트", "드랍", "상인"}


def where_text(s):
    return " · ".join(WHERE_KO.get(p, p) for p in s.split("·") if p)


def parse_line(line):
    """ForG 한 칸 글 → {ids, cands:[{name,where,tags,stats,pct,score,ilvl}], next:(레벨, 이름, %)}"""
    toks = line.split("¦")
    slot = FORG_SLOT.get(toks[0], toks[0])
    ids_tok = next(t for t in toks if t.startswith("IDS "))
    raw = [re.sub(r"[a-z]$", "", x) for x in ids_tok[4:].split(",") if "#" not in x]
    ids = [x for i, x in enumerate(raw) if i == 0 or x != raw[i - 1]]
    start = next(i for i, t in enumerate(toks) if t.startswith("후보 ")) + 1
    body = [t for t in toks[start:] if t and not t.startswith("점수가 나는") and t not in ("두 개 껴요", "다른 후보 없음")
            and not t.startswith("후보가 1개뿐") and not t.startswith("아이템 레벨 ") and t != "BiS"]
    nxt = None
    if "다음" in body:
        i = body.index("다음")
        lvl = int(body[i + 1].replace("레벨", ""))
        name = body[i + 2]
        drop = 3
        pct = None
        if i + 3 < len(body):
            m = re.fullmatch(r"(\d+)%", body[i + 3])
            m2 = re.fullmatch(rf"{lvl}(\d+)%", body[i + 3])
            if m2:  # 옛 형식: 레벨과 %가 붙어 있음 (38129% = 38레벨, 129%)
                pct, drop = int(m2.group(1)), 4
            elif m:
                pct, drop = int(m.group(1)), 4
        nxt = (lvl, name, pct)
        body = body[:i] + body[i + drop:]
    # 순위 표시로 나눔: "2" 같은 숫자만 있는 칸, 또는 옛 형식 "2이름"
    groups, cur, want = [], [], 2
    for t in body:
        if t == "1" and not groups and not cur:
            continue
        if t == str(want):
            groups.append(cur); cur = []; want += 1
            continue
        if re.match(rf"^{want}[^\d%.]", t) and cur and re.search(r"%$|^\d+(\.\d+)?$|^템렙 \d+$", cur[-1]):
            groups.append(cur); cur = [t[len(str(want)):]]; want += 1
            continue
        cur.append(t)
    groups.append(cur)
    cands = []
    for g in groups:
        if not g:
            continue
        c = {"name": g[0], "where": "", "tags": [], "stats": "", "pct": None, "score": None, "ilvl": None}
        rest = g[1:]
        for j, t in enumerate(rest):
            m = re.match(r"^(\S*?)L(\d+)\??(?:·(.*))?$", t)
            if m and not c["where"]:
                src = m.group(3) or (rest[j + 1] if j + 1 < len(rest) else "")
                c["where"] = where_text(src)
                c["rl"] = int(m.group(2))
                continue
            if t.endswith("전용") and "주문력" not in t and t not in c["tags"]:
                c["tags"].append(t)
            elif re.fullmatch(r"\d+%", t):
                c["pct"] = int(t[:-1])
            elif re.fullmatch(r"\d+(\.\d+)?", t):
                c["score"] = float(t)
            elif t.startswith("템렙 "):
                c["ilvl"] = int(t[3:])
            elif STAT_RX.match(t) and not c["stats"]:
                c["stats"] = t
        cands.append(c)
    off = 1 if nxt else 0  # '다음' 템이 있으면 IDS 두 번째가 그 템
    for i, c in enumerate(cands):
        j = 0 if i == 0 else i + off
        c["id"] = ids[j] if j < len(ids) else None
    pool = next((int(re.sub(r"\D", "", t)) for t in toks if re.fullmatch(r"후보 \d+개", t)), len(cands))
    return slot, {"pool": pool, "cands": cands, "next": nxt, "next_id": ids[1] if nxt and len(ids) > 1 else None}


def load_forg(path):
    out = {}
    for line in open(path, encoding="utf-8"):
        if line.strip():
            k, v = parse_line(line.rstrip("\n"))
            out[k] = v
    return out


def load_armory(d):
    gear, names, stats = {}, {}, {}
    for line in open(os.path.join(d, "armory.txt"), encoding="utf-8"):
        parts = line.split()
        if not parts:
            continue
        g = {}
        for p in parts[2:]:
            k, v = p.split(":")
            g[k] = (v.replace("(2h)", ""), v.endswith("(2h)"))
        gear[parts[0]] = (int(parts[1][1:]), g)
    for line in open(os.path.join(d, "names.txt"), encoding="utf-8"):
        for x in line.strip().split(";"):
            if x:
                i, n, q = x.split("|")
                names[i] = (n, q)
    for line in open(os.path.join(d, "stats.txt"), encoding="utf-8"):
        if line.strip():
            i, s, sp, dps = line.rstrip("\n").split("|")
            stats[i] = (s, sp, dps)
    return gear, names, stats


NORM = {"민첩성": "민첩", "암흑 공격력": "암흑 주문력", "5초당 마나 회복": "마나 회복", "적중": "적중 등급", "치명타": "치명타 등급"}


def stat_dict(s, forg=True):
    d = {}
    for part in filter(None, re.split(r"[·,]", s or "")):
        m = re.match(r"^(.*?) (-?[\d.]+)(%?)$", part.strip())
        if not m:
            continue
        k = m.group(1).strip()
        if not forg:
            if "에 대한" in k or "저항력" in k or k in ("방어", "추가 방어도", "5초당 생명력"):
                continue
            k = NORM.get(k, k)
        if m.group(3):
            k += " %"
        d[k] = d.get(k, 0) + float(m.group(2))
    return d


WS_KO = {"STRENGTH": "힘", "AGILITY": "민첩", "STAMINA": "체력", "INTELLECT": "지능", "SPIRIT": "정신력",
         "SPELL_POWER": "주문력", "SPELL_DAMAGE_DONE": "주문력", "BONUS_STAT_SHADOW_DAMAGE_DONE": "암흑 주문력",
         "BONUS_STAT_FIRE_DAMAGE_DONE": "화염 주문력", "BONUS_STAT_NATURE_DAMAGE_DONE": "자연 주문력",
         "BONUS_STAT_FROST_DAMAGE_DONE": "냉기 주문력", "BONUS_STAT_ARCANE_DAMAGE_DONE": "비전 주문력",
         "BONUS_STAT_HOLY_DAMAGE_DONE": "신성 주문력", "SPELL_HEALING_DONE": "치유량", "ATTACK_POWER": "전투력",
         "RANGED_ATTACK_POWER": "원거리 전투력", "FERAL_ATTACK_POWER": "야성 전투력", "HIT_RATING": "적중 등급",
         "CRIT_RATING": "치명타 등급", "HASTE_RATING": "가속 등급", "MANA_REGENERATION": "마나 회복",
         "DEFENSE_SKILL_RATING": "방어 숙련", "DODGE_RATING": "회피 등급", "PARRY_RATING": "무기 막기 등급",
         "BLOCK_RATING": "방패 막기 등급", "BLOCK_VALUE": "방패 방어량", "EXPERTISE_RATING": "숙련 등급"}
_WS = None


def ws_stats(iid, dps_key=None):
    """WoWSims 포에버 아이템 자료(MIT)에서 능력치. 없으면 None."""
    global _WS
    if _WS is None:
        with open(os.path.join(ROOT, "data", "wowsims_items.json"), encoding="utf-8") as f:
            _WS = json.load(f)
    it = _WS.get(str(iid)) if iid else None
    if not it:
        return None
    d = {}
    for k, v in (it.get("stats") or {}).items():
        if k in WS_KO:
            d[WS_KO[k]] = d.get(WS_KO[k], 0) + v
    if dps_key and it.get("dmg") and it.get("speed"):
        d[dps_key] = round(sum(it["dmg"]) / 2 / it["speed"], 2)
    return d


def fmt(v):
    return str(int(v)) if v == int(v) else f"{v:.2f}".rstrip("0").rstrip(".")


def diff_text(top, cur):
    out = []
    for k in list(dict.fromkeys(list(top) + list(cur))):
        dv = round(top.get(k, 0) - cur.get(k, 0), 2)
        if abs(dv) < 0.05:
            continue
        pct = k.endswith(" %")
        name = k[:-2] if pct else k
        out.append((abs(dv) if k in top else -1, f'{name} {"+" if dv > 0 else "−"}{fmt(abs(dv))}{"%" if pct else ""}'))
    return " · ".join(t for _, t in sorted(out, key=lambda x: -x[0]))


def build(c, raw, date, armory):
    gear_all, names, stats = armory
    level, gear = gear_all[c["short"]]
    forg = load_forg(os.path.join(raw, c["file"] + ".txt"))
    total = sum(v["cands"][0]["score"] or 0 for k, v in forg.items() if k in SLOT_LIST.values() or k in (
        "2h", "1h", "main", "off", "held")) + sum((forg[k]["cands"][0]["score"] or 0) for k in ("finger", "trinket") if k in forg)
    slots = {}
    weapon_note = ""

    def stats_of(iid, slot):
        dk = "초당 공격력" if slot in ("2h", "1h", "main", "off", "ranged") else None
        w = ws_stats(iid, dk)
        if w is not None:
            return w
        if iid in stats:
            s, sp, dps = stats[iid]
            d = stat_dict(s, forg=False)
            if dk and dps:
                d[dk] = round(float(dps), 2)
            return d
        return None

    model = Model(forg, stats_of)
    err, n = model.check()
    print(f"  {c['short']} 추정 모델: 후보 {n}개로 맞춤, 빼고 맞추기 오차 중앙값 {err:.0f}%" if err is not None else "  추정 모델 없음")
    for gk, _ in gp.LEFT + gp.RIGHT + gp.BOTTOM:
        cur_id, is2h = gear.get(gk, (None, False))
        lst = SLOT_LIST.get(gk)
        if gk == "weapon":
            lst = "2h" if is2h and "2h" in forg else ("main" if "main" in forg else ("1h" if "1h" in forg else "2h"))
            if is2h and lst != "2h":
                weapon_note = f"ForG는 {c['spec']} {c['cls']}에게 한손 무기 두 개를 추천해요. 지금은 양손 무기를 들고 있어서 주무기 칸 순위와 비교했어요."
        elif gk == "offhand":
            lst = "off" if "off" in forg else ("held" if "held" in forg else None)
        if lst not in forg:
            if cur_id:
                slots[gk] = {"label": LABEL[gk], "cur": names.get(cur_id, ("?", ""))[0], "rank": None, "none": True}
            continue
        f = forg[lst]
        horde = [x for x in f["cands"] if "얼라이언스 전용" not in x["tags"]]
        rank = next((i + 1 for i, x in enumerate(horde) if x["id"] == cur_id), None)
        cur_name = names.get(cur_id, ("비어 있음", ""))[0] if cur_id else "비어 있음"
        # 반지·장신구 두 칸: 다른 칸이 이미 1위면 그다음 후보를 추천
        other = {"leftFinger": "rightFinger", "rightFinger": "leftFinger", "leftTrinket": "rightTrinket",
                 "rightTrinket": "leftTrinket"}.get(gk)
        best = horde[0] if horde else None
        if other and best and gear.get(other, (None,))[0] == best["id"] and rank != 1 and len(horde) > 1:
            best = horde[1]
        bs, scores = (best or {}).get("score"), [x["score"] for x in horde if x["score"]]
        gain, est = None, None
        top1 = f["cands"][0]["score"] if f["cands"] else None
        if rank is None and cur_id and lst != "trinket" and top1:
            pcts = [x["pct"] for x in f["cands"] if x["pct"]]
            est = model.pct(stats_of(cur_id, lst), f["cands"][0]["id"], top1, lst, stats_of, min(pcts) if pcts else None)
        if bs and total and rank != 1:
            cur_score = horde[rank - 1]["score"] if rank else None
            if cur_score is None and est is not None:
                cur_score = top1 * est / 100
            if cur_score is not None and best["score"] > cur_score:
                gain = ("", (bs - cur_score) / total * 100)
            elif cur_score is None and scores and not f["cands"][0]["ilvl"]:
                low = min(scores)
                gain = ("최소 ", (bs - low) / total * 100) if bs > low else None
                if cur_id is None:
                    gain = ("", bs / total * 100)
        # 바꾸면: ForG 1위 능력치 − 지금 낀 템 능력치
        diff = ""
        if best and best["id"] != cur_id and not best["stats"].startswith("템렙"):
            top = stat_dict(best["stats"])
            dk = next((k for k in top if "초당 공격력" in k), "초당 공격력" if lst in ("2h", "1h", "main", "off", "ranged") else None)
            wt, wc = ws_stats(best["id"], dk), ws_stats(cur_id, dk)
            mine = next((x for x in f["cands"] if x["id"] == cur_id), None)
            if wt is not None and (wc is not None or not cur_id):
                top, cs = wt, (wc or {})
            elif mine:
                cs = stat_dict(mine["stats"])
            else:
                s, sp, dps = stats.get(cur_id, ("", "", ""))
                cs = stat_dict(s, forg=False)
                if wt is not None:
                    top = wt
                if dk and dps:
                    cs[dk] = round(float(dps), 2)
            diff = diff_text(top, cs)
        slots[gk] = {"label": LABEL[gk], "cur": cur_name, "rank": rank, "est": est, "horde": horde, "best": best, "gain": gain,
                     "diff": diff, "next": f["next"], "list": lst, "pool": f["pool"]}
    return level, slots, weapon_note


def gain_txt(g):
    if not g:
        return ""
    p, v = g
    if v < 0.95:
        return "" if p else "+1% 미만"
    return f"{p}+{v:.0f}%"


def page(c, level, slots, note, date, all_chars):
    cls, spec = c["forg"]
    url = f"https://forg.gg/forever/gear/{cls}?spec={spec}&lv={level}"
    data = {}
    for gk, s in slots.items():
        if s.get("none"):
            data[gk] = f'<h2>{e(s["label"])}</h2><p class="now">지금 낀 것: <b>{e(s["cur"])}</b></p><p class="hint">ForG에 이 칸 목록이 없어요.</p>'
            continue
        rows = ""
        for i, x in enumerate(s["horde"][:5]):
            on = '<span class="on">지금 낀 것</span>' if x["name"] == s["cur"] or (x is not None and s["rank"] == i + 1) else ""
            tags = "".join(f' <span class="tag">{e(t)}</span>' for t in x["tags"])
            pct = f' <span class="dim">{x["pct"]}%</span>' if x["pct"] else (f' <span class="dim">템렙 {x["ilvl"]}</span>' if x["ilvl"] else "")
            link = f'https://www.wowhead.com/forever/ko/item={x["id"]}' if x["id"] else url
            rows += (f'<div class="pick{" first" if x is s["best"] else ""}"><div class="pn"><b>{"BiS" if i == 0 else f"{i + 1}위"}</b> '
                     f'<a class="iname" href="{e(link)}" target="_blank" rel="noopener">{e(x["name"])}</a>{pct} {on}{tags}</div>'
                     f'<div class="pw">📍 {e(x["where"] or "구하는 곳 정보 없음")}</div>')
            if x is s["best"] and s["diff"]:
                g = gain_txt(s["gain"])
                rows += f'<div class="blue">바꾸면 {e(s["diff"])}{f" <b>(캐릭터 전체 {g})</b>" if g else ""}</div>'
            if x["stats"]:
                rows += f'<div class="pst">능력치: {e(x["stats"])}</div>'
            rows += "</div>"
        nx = ""
        if s["next"]:
            lv, nm, p = s["next"]
            nx = f'<div class="next">⏭ <b>{lv}레벨</b>이 되면 <span class="iname">{e(nm)}</span>{f", 지금 1위의 {p}%" if p else ""}</div>'
        rk = "BiS" if s["rank"] == 1 else (f'{s["rank"]}위' if s["rank"] else "5위 밖")
        if not s["rank"] and s.get("est") is not None:
            rk += f' · BiS의 약 {s["est"]}% (추정)'
        data[gk] = (f'<h2>{e(s["label"])} <span class="fog">ForG {level}레벨 · 후보 {s["pool"]}개 중</span></h2>'
                    f'<p class="now">지금 낀 것: <b>{e(s["cur"])}</b> — <b>{rk}</b></p>'
                    + (f'<p class="hint">{e(note)}</p>' if gk in ("weapon", "offhand") and note else "")
                    + f'<p class="lab">ForG 순위 (호드가 못 끼는 얼라이언스 전용은 뺐어요)</p>{rows}{nx}')

    def btn(gk):
        s = slots.get(gk)
        if not s:
            return f'<button class="slot2 emp" disabled><b>{e(LABEL[gk])}</b><span>—</span></button>'
        if s.get("none"):
            return f'<button class="slot2" data-k="{gk}" onclick="show(\'{gk}\')" style="border-color:#5a5d6a"><b>{e(s["label"])}</b><span>{e(s["cur"])}</span></button>'
        r = s["rank"]
        est = s.get("est")
        badge = '<span class="rk bis">BiS</span>' if r == 1 else (f'<span class="rk">{r}위</span>' if r else
                 f'<span class="rk out">5위 밖{f" · 약 {est}%" if est is not None else ""}</span>')
        col = "#ffd100" if r == 1 else ("#7fb7ff" if r else "#5a5d6a")
        return (f'<button class="slot2" data-k="{gk}" onclick="show(\'{gk}\')" style="border-color:{col}">'
                f'<b>{e(s["label"])}</b><span>{e(s["cur"])}</span>{badge}</button>')

    ranked = [s for s in slots.values() if not s.get("none")]
    n_bis = sum(1 for s in ranked if s["rank"] == 1)
    n_top = sum(1 for s in ranked if s["rank"])
    ups = sorted([(gk, s) for gk, s in slots.items() if not s.get("none") and s.get("gain") and s["best"] and gain_txt(s["gain"])],
                 key=lambda x: -x[1]["gain"][1])
    top = "".join(f'<div class="tcard" onclick="show(\'{gk}\')"><div class="tn"><b>{i + 1}</b> <span class="iname">{e(s["best"]["name"])}</span> '
                  f'<span class="gain">{gain_txt(s["gain"])}</span></div><div class="pw">{e(s["label"])} · {e(s["best"]["where"])}</div>'
                  + (f'<div class="blue">바꾸면 {e(s["diff"])}</div>' if s["diff"] else "") + "</div>"
                  for i, (gk, s) in enumerate(ups[:3]))
    places = {}
    for gk, s in ups:
        p = (s["best"]["where"] or "").split(" · ")[0]
        if p and p not in NOT_PLACE and not p.startswith("제작"):
            places.setdefault(p, []).append((s["label"], s["gain"][1]))
    week = "".join(f'<div class="wk"><b>{e(p)}</b><span>{e(" · ".join(dict.fromkeys(x for x, _ in v)))} — 다 모으면 약 +{max(1, round(sum(g for _, g in v)))}%</span></div>'
                   for p, v in sorted(places.items(), key=lambda kv: -sum(g for _, g in kv[1]))[:4])
    js = "const D=" + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + """;
function show(k){if(!D[k])return;document.querySelectorAll('.slot2').forEach(b=>b.classList.toggle('on',b.dataset.k===k));document.getElementById('cmp').innerHTML=D[k];
if(window.innerWidth<860)document.getElementById('cmp').scrollIntoView({behavior:'smooth'});}
show('""" + next((gk for gk, _ in ups), "weapon") + "');"
    nav = "".join(f'<a class="{"on" if x["slug"] == c["slug"] else ""}" href="{urllib.parse.quote(gp.page_name(x["slug"]))}">{e(x["name"])}</a>'
                  for x in all_chars)
    bg = f"https://render.worldofwarcraft.com/profile-backgrounds/v2/armory_bg_race_{c['race']}.jpg"
    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(c['name'])} BiS (ForG)</title><style>{gp.CSS}{gp.TABS_CSS}{CSS}</style></head><body><main>
<div class="tabs"><a href="../{urllib.parse.quote(gp.page_name(c['slug']))}">🧰 내 아이템</a><a class="on" href="index.html">🏆 BiS (ForG)</a><a href="../crafting.html">⚒️ 전문기술</a></div>
<nav>{nav}</nav>
<header><h1>{e(c['name'])}</h1><p>{level}레벨 {e(c['spec'])} {e(c['cls'])} · 레벨은 전투정보실 · ForG {level}레벨 BiS와 비교 · {date} 가져옴</p></header>
<div class="hero"><div class="pct"><p>ForG {level}레벨 순위로 보면</p><b>{n_bis}</b><p>칸이 BiS · 5위 안 {n_top}칸 / 전체 {len(ranked)}칸</p></div>
<div class="tops"><p class="lab">바꾸면 많이 세지는 순</p>{top or '<p class="hint">더 좋은 템이 없어요 👍</p>'}</div></div>
<div class="wrap"><div><div class="doll2" style="background:linear-gradient(#000a,#000c),url({bg}) center/cover"><div class="col">{''.join(btn(k) for k, _ in gp.LEFT)}</div>
<div class="fig2"><img src="../img/{urllib.parse.quote(c['slug'])}.png" alt="" onerror="this.style.display='none'"></div><div class="col">{''.join(btn(k) for k, _ in gp.RIGHT)}</div></div>
<div class="bottom2">{''.join(btn(k) for k, _ in gp.BOTTOM)}</div>
<p class="hint">칸 위 표시 = 지금 낀 템이 ForG {level}레벨 순위에서 몇 위인지 (<b style="color:var(--gold)">BiS</b> = 1위, ForG가 5위까지만 보여 줘서 그 아래는 "5위 밖"이고, 옆의 "약 N%"는 BiS 대비 어림값이에요. ForG가 보여 준 1~5위 점수로 능력치별 무게를 거꾸로 맞춰 계산한 추정이라 10~15% 정도 틀릴 수 있고, 장신구처럼 발동 효과가 중요한 칸은 계산하지 않아요). 칸을 누르면 1위로 바꿨을 때 달라지는 능력치(파란 상자)와 후보를 봐요. +%는 캐릭터 전체 점수 기준 어림값이에요.</p></div>
<div id="cmp" class="cmp"></div></div>
{f'<div class="weekbox"><p class="lab">갈 만한 곳</p>{week}</div>' if week else ''}
<div class="src">출처: <a href="{e(url)}" target="_blank" rel="noopener">ForG (forg.gg) · {e(c['spec'])} {e(c['cls'])} {level}레벨 장비 추천</a> · 가져온 날짜 {date} · ForG 운영자 허락을 받아 비상업으로 보여 줘요. ForG 자료가 바뀌어도 이 페이지는 다시 가져올 때까지 그대로예요.</div>
<script>{js}</script></main></body></html>"""


CSS = """
.hero{display:grid;grid-template-columns:220px 1fr;gap:12px;margin:12px 0}
@media(max-width:860px){.hero{grid-template-columns:1fr}}
.pct{background:var(--panel);border-radius:10px;padding:14px;text-align:center}.pct b{font-size:44px;color:var(--gold)}.pct p{margin:0;color:var(--dim);font-size:13px}
.tops{background:var(--panel);border-radius:10px;padding:12px}.tcard{padding:6px 0;border-top:1px solid #2a2d38;cursor:pointer}.tcard:first-of-type{border-top:0}
.lab{font-size:13px;color:var(--dim);margin:0 0 6px}.hint{font-size:13px;color:var(--dim)}
.iname{color:#4aa8ff;font-weight:bold;text-decoration:none}.gain{color:#1eff00;font-weight:bold}
.blue{margin-top:4px;background:#0e2440;border:1px solid #2f6db3;color:#9fd0ff;border-radius:6px;padding:5px 9px;font-size:13px}
.pw{font-size:13px;color:var(--dim)}.pst{font-size:12px;color:var(--dim);margin-top:3px}
.wrap{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,1fr);gap:14px}@media(max-width:860px){.wrap{grid-template-columns:1fr}}
.doll2{display:grid;grid-template-columns:1fr 200px 1fr;gap:10px;border-radius:10px;padding:10px}
@media(max-width:560px){.doll2{grid-template-columns:1fr 1fr}.fig2{display:none!important}}
.doll2 .col{display:flex;flex-direction:column;gap:6px}
.slot2{position:relative;text-align:left;background:#0b0c12e6;border:2px solid #444;border-radius:8px;color:var(--txt);padding:13px 8px 6px;cursor:pointer;font:inherit}
.slot2.emp{opacity:.4;cursor:default}
.slot2 b{display:block;font-size:11px;color:var(--dim)}.slot2 span{font-size:13px;color:#4aa8ff}
.slot2.on{outline:3px solid var(--gold)}
.slot2 .rk{position:absolute;left:-6px;top:-8px;background:#2a4a7a;color:#dbe9ff;font-size:11px;font-weight:bold;border-radius:999px;padding:1px 7px}
.slot2 .rk.bis{background:var(--gold);color:#000}.slot2 .rk.out{background:#3a3d4b;color:#c9cbd4}
.fig2{display:flex;align-items:flex-end;justify-content:center;overflow:hidden}.fig2 img{max-width:100%;max-height:560px;object-fit:contain}
.bottom2{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin-top:8px}
.cmp h2{font-size:17px;margin:0 0 4px}
.pick{background:#12141c;border:1px solid #2a2d38;border-radius:8px;padding:8px 10px;margin:6px 0}.pick.first{border-color:var(--gold)}
.pick .on{font-size:12px;background:#2e2608;color:var(--gold);border-radius:999px;padding:1px 7px}
.tag{font-size:11px;background:#2a2d38;color:var(--dim);border-radius:999px;padding:1px 7px}
.next{margin-top:8px;background:#1d1830;border:1px solid #5b4b99;color:#d6c9ff;border-radius:8px;padding:8px 10px;font-size:14px}
.fog{font-size:12px;background:#10233a;color:#8fd0ff;border:1px solid #2c5b86;border-radius:999px;padding:2px 9px;font-weight:normal}
.weekbox{background:var(--panel);border-radius:10px;padding:12px;margin-top:14px}.wk{display:flex;gap:10px;padding:5px 0;border-top:1px solid #2a2d38}.wk:first-of-type{border-top:0}.wk span{color:var(--dim)}
.src{margin-top:16px;background:#10233a;border:1px solid #2c5b86;border-radius:8px;padding:8px 12px;font-size:13px;color:#9fd0ff}.src a{color:#cfe8ff}
"""


def main():
    raw, date = sys.argv[1], sys.argv[2]
    armory = load_armory(raw)
    os.makedirs(OUT, exist_ok=True)
    cards = ""
    for c in CHARS:
        level, slots, note = build(c, raw, date, armory)
        with open(os.path.join(OUT, gp.page_name(c["slug"])), "w", encoding="utf-8") as f:
            f.write(page(c, level, slots, note, date, CHARS))
        ranked = [s for s in slots.values() if not s.get("none")]
        cards += (f'<a href="{urllib.parse.quote(gp.page_name(c["slug"]))}"><b>{e(c["name"])}</b><br><span class="src">'
                  f'{level}레벨 {e(c["spec"])} {e(c["cls"])} · BiS {sum(1 for s in ranked if s["rank"] == 1)}칸 · '
                  f'5위 안 {sum(1 for s in ranked if s["rank"])}칸 / {len(ranked)}칸</span></a>')
        print(c["short"], level, {k: s.get("rank") for k, s in slots.items()})
    with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as f:
        f.write(f"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>BiS (ForG)</title><style>{gp.CSS}{gp.TABS_CSS}</style></head><body><main>
<header><h1>🏆 레벨별 BiS (ForG)</h1><p>{date} 가져옴 · 각자 전투정보실 레벨의 ForG 특성별 장비 추천과 비교</p></header>
<div class="tabs"><a href="../index.html">🧰 내 아이템</a><a class="on" href="index.html">🏆 BiS (ForG)</a><a href="../crafting.html">⚒️ 전문기술</a></div>
<div class="cards" style="margin-top:14px">{cards}</div>
<footer>출처: <a href="https://forg.gg">ForG (forg.gg)</a> · 가져온 날짜 {date} · ForG 운영자 허락을 받아 비상업으로 보여 줘요.</footer></main></body></html>""")


if __name__ == "__main__":
    main()
