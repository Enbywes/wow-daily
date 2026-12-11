"""'내 아이템 보기' 페이지: 캐릭터마다 부위별 1~3위를 툴팁 모양으로 보여 주는 정적 HTML."""
import datetime as dt
import html
import json
import os
import urllib.parse

from tooltip_card import tooltip_lines

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(ROOT, "site")
KST = dt.timezone(dt.timedelta(hours=9))


def page_name(slug):
    return slug + ".html"


def page_url(base, slug):
    return base.rstrip("/") + "/" + urllib.parse.quote(page_name(slug))


CSS = """
:root{--bg:#15161b;--panel:#1d1f26;--box:#04061a;--edge:#787882;--txt:#e9e9ee;--dim:#9a9ca8;--gold:#ffd100;--green:#1eff00;--up:#ffb347}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--txt);font:15px/1.45 "Noto Sans KR","Apple SD Gothic Neo","Malgun Gothic",sans-serif}
main{max-width:1180px;margin:0 auto;padding:16px}
a{color:inherit}
header h1{margin:4px 0 2px;font-size:22px}
header p{margin:0;color:var(--dim);font-size:13px}
nav{margin:10px 0 18px;display:flex;flex-wrap:wrap;gap:8px}
nav a{padding:6px 12px;border:1px solid #333645;border-radius:999px;text-decoration:none;font-size:14px;background:var(--panel)}
nav a.on{border-color:var(--gold);color:var(--gold)}
section{background:var(--panel);border-radius:10px;padding:12px;margin:0 0 14px}
section h2{margin:0 0 4px;font-size:17px;display:flex;align-items:center;gap:8px}
.badge{font-size:12px;padding:2px 8px;border-radius:999px;background:#2a2d38;color:var(--dim);font-weight:normal}
.badge.up{background:#3a2a10;color:var(--up)}
.now{color:var(--dim);font-size:13px;margin:0 0 10px}
.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
@media (max-width:860px){.grid{grid-template-columns:1fr}}
.card{display:flex;flex-direction:column;gap:6px}
.rank{font-size:13px;color:var(--gold)}
.rank .cur{color:var(--dim)}
.tip{display:flex;gap:8px;align-items:flex-start}
.tip img{width:48px;height:48px;border:1px solid var(--edge);border-radius:6px;flex:none;background:#000}
.box{flex:1;min-width:0;background:var(--box);border:1px solid var(--edge);border-radius:4px;padding:8px 10px}
.box div{display:flex;justify-content:space-between;gap:8px}
.box .n{font-size:16px;font-weight:bold;text-decoration:none}
.src{font-size:13px;color:var(--dim)}
.srcbox{background:#101320;border:1px solid #3a3f55;border-radius:8px;padding:10px 12px;margin-top:8px;font-size:14px}
.srcbox .sr{display:flex;gap:10px;padding:6px 0;border-top:1px solid #23273a}.srcbox .sr:first-of-type{border-top:0}
.srcbox .si{font-size:20px;line-height:1.2}.srcbox .st{font-size:12px;color:var(--gold);font-weight:bold}
.srcbox .sd{font-size:13px;color:var(--dim);margin-top:2px}.srcbox .dim,.dim{color:var(--dim)}.srcbox .rep{color:#7fd4ff;font-weight:bold}.srcbox a.ql{color:#ffd76a;text-decoration:none}.srcbox a.ql:hover{text-decoration:underline}
.src a{color:#7fb7ff}
.empty{color:var(--dim);font-size:13px}
footer{color:var(--dim);font-size:12px;margin:20px 0 8px}
footer a{color:#7fb7ff}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:12px}
.cards a{display:block;padding:14px;border-radius:10px;background:var(--panel);text-decoration:none}
"""


def _rgb(c):
    return "#%02x%02x%02x" % c


def tip_html(pv, icon, level, url):
    rows = []
    for k, (text, color, right) in enumerate(tooltip_lines(pv, level)):
        t = html.escape(text)
        if k == 0:
            t = f'<a class="n" href="{html.escape(url)}" target="_blank" rel="noopener" style="color:{_rgb(color)}">{t}</a>'
            rows.append(f"<div>{t}</div>")
            continue
        r = f"<span>{html.escape(right)}</span>" if right else ""
        rows.append(f'<div style="color:{_rgb(color)}"><span>{t}</span>{r}</div>')
    img = f'<img src="{html.escape(icon)}" alt="" loading="lazy">' if icon else '<img alt="">'
    return f'<div class="tip">{img}<div class="box">{"".join(rows)}</div></div>'


def avg_ilvl(c):
    """낀 아이템(셔츠·휘장 빼고)의 평균 아이템 레벨. 아침 카드와 같은 기준."""
    lv = [h["ilvl"] for a in c.get("advice", []) for h in a["have"] if h.get("ilvl")]
    return sum(lv) / len(lv) if lv else None


def avg_ilvl_html(c):
    v = avg_ilvl(c)
    return f' · <span class="ilvl">🎒 평균 아이템 레벨 <b>{v:.1f}</b></span>' if v else ""


def talent_link(c):
    import talent_page as tp
    if not tp.has_talents(c):
        return ""
    return (f'<p style="margin:6px 0 0"><a style="color:var(--gold);font-size:14px" '
            f'href="{urllib.parse.quote(tp.talent_page_name(c["slug"]))}">🌳 특성 보기</a></p>')


def where_html(p):
    w = p.get("where") or "자료 없음"
    return f'<div class="src">구하는 곳: {html.escape(w)} · <a href="{html.escape(p["url"])}" target="_blank" rel="noopener">Wowhead</a></div>'


WNAME = {"SPELL_POWER": "주문력", "SPELL_DAMAGE_DONE": "주문 피해", "BONUS_STAT_SHADOW_DAMAGE_DONE": "암흑 주문 피해",
         "BONUS_STAT_FIRE_DAMAGE_DONE": "화염 주문 피해", "BONUS_STAT_NATURE_DAMAGE_DONE": "자연 주문 피해",
         "BONUS_STAT_ARCANE_DAMAGE_DONE": "비전 주문 피해", "INTELLECT": "지능", "STAMINA": "체력", "SPIRIT": "정신력",
         "MANA_REGENERATION": "5초당 마나 회복", "spell_hit": "주문 적중 1% (효과)", "spell_crit": "주문 치명타 1% (효과)",
         "rdps": "원거리 무기 초당 공격력", "dps": "근접 무기 초당 공격력", "STRENGTH": "힘", "AGILITY": "민첩",
         "ATTACK_POWER": "전투력", "RANGED_ATTACK_POWER": "원거리 전투력", "armor": "방어도", "hit": "적중 1% (효과)",
         "crit": "치명타 1% (효과)", "DEFENSE_SKILL_RATING": "방어 숙련", "SPELL_HEALING_DONE": "주문 치유", "spell_haste": "시전 속도 1%", "HIT_RATING": "적중도 (1점)", "CRIT_RATING": "치명타 및 극대화 (1점)",
         "HASTE_RATING": "가속 (1점)", "EXPERTISE_RATING": "숙련 (1점)", "ARMOR_PENETRATION_RATING": "방어구 관통 (1점)",
         "SPELL_PENETRATION": "주문 관통", "DODGE_RATING": "회피 (1점)", "PARRY_RATING": "무기 막기 (1점)",
         "BLOCK_VALUE": "방패 피해 방어량", "BONUS_STAT_HOLY_DAMAGE_DONE": "신성 주문 피해",
         "BONUS_STAT_FROST_DAMAGE_DONE": "냉기 주문 피해", "HEALTH_REGEN": "5초당 생명력",
         "haste": "공격 속도 1%", "block": "방패 막기 1%", "block_value": "방패 피해 방어량", "dodge": "회피 1%",
         "parry": "무기 막기 1%"}
WNOTE = {
    "WARLOCK_affliction": "고통은 암흑 주문만 써서 암흑 공격력이 핵심, 화염은 0점이에요. 지속 피해라 치명타는 낮게, 적중은 높게 봐요. 생명력 전환이 있어 정신력은 거의 안 쳐 줘요.",
    "WARLOCK_demonology": "악마는 암흑 화살 위주라 암흑이 핵심이고 화염은 조금만 쳐요. 악마 수호로 체력을 조금 더 쳐 줘요.",
    "WARLOCK_destruction": "파괴는 화염 1, 암흑 0.9로 둘 다 써요. 치명타를 더 쳐 줘요.",
    "DRUID_feral": "야성 표범은 민첩이 기준이고 힘이 거의 같아요(0.88). 숙련·적중·치명타가 커요. 변신 중엔 무기 공격력과 주문력이 안 쓰여서 0점이에요.",
    "DRUID_bear": "곰은 체력이 기준이고 숙련·적중·방어도를 크게 쳐요.",
    "DRUID_balance": "조화는 주문 공격력이 기준이고 적중·가속이 커요. 비전이 자연보다 조금 더 중요해요.",
    "DRUID_restoration": "회복은 치유량이 전부고, 마나 오래 가는 지능·정신력·마나 회복을 쳐 줘요.",
    "HUNTER_beast-mastery": "사냥꾼은 민첩이 기준이고 원거리 무기 공격력을 가장 크게 쳐요. 포에버 시뮬레이터는 지능(마나)도 꽤 높게 봐요(0.81). 렙업 중 천 장비가 위로 올라오지 않게 0.5로 낮췄어요. 힘은 안 써요.",
    "HUNTER_marksmanship": "사격은 야수와 같은 원거리 기준이에요.",
    "HUNTER_survival": "생존은 근접도 섞어 써서 근접 무기와 힘·숙련을 조금 쳐 줘요.",
    "WARRIOR_protection": "포에버 방어 전사는 체력이 기준이고 숙련(위협 수준)과 방패 피해 방어량을 크게 쳐요. 힘·민첩은 중간, 방어·회피·무기 막기 등급은 1점당으로는 작아요. 저항력은 0점이에요.",
    "WARRIOR_arms": "무기 전사는 힘이 기준이고 양손 무기 공격력과 적중을 크게 쳐요.",
    "WARRIOR_fury": "분노 전사는 힘이 기준이고 무기 공격력·숙련·치명타를 크게 쳐요.",
    "PALADIN_holy": "신성 성기사는 치유량과 지능·극대화를 쳐 줘요.",
    "PALADIN_protection": "보호 성기사는 체력이 기준이고 숙련·방패 피해 방어량·주문력(신성 위협)을 쳐 줘요.",
    "PALADIN_retribution": "징벌은 힘이 기준이고 무기 공격력·적중·숙련이 커요. 포에버에선 주문 공격력과 지능도 꽤 쳐 줘요.",
    "ROGUE_assassination": "암살 도적은 민첩이 기준이고 적중·숙련·치명타가 커요.",
    "ROGUE_combat": "전투 도적은 민첩이 기준이고 주무기 공격력·적중·숙련이 커요.",
    "ROGUE_subtlety": "잠행 도적은 민첩이 기준이고 주무기 공격력·숙련을 쳐 줘요.",
    "PRIEST_shadow": "암흑 사제는 주문 공격력·암흑이 기준이고, 포에버에선 주문 관통을 아주 높게(2.49) 쳐요.",
    "PRIEST_discipline": "수양 사제는 치유량과 극대화를 쳐 줘요.",
    "PRIEST_holy": "신성 사제는 치유량과 가속·마나 회복을 쳐 줘요.",
    "SHAMAN_elemental": "정기 주술사는 주문 공격력이 기준이고 주문 관통·가속·적중이 커요. 자연이 화염보다 중요해요.",
    "SHAMAN_enhancement": "고양 주술사는 힘이 기준이고 무기 공격력·적중·숙련이 커요. 포에버에선 지능도 힘만큼 쳐 줘요.",
    "SHAMAN_restoration": "복원 주술사는 치유량과 마나 회복을 쳐 줘요.",
    "MAGE_arcane": "비전 마법사는 비전 공격력과 지능을 쳐 주고, 다른 계열은 0점이에요.",
    "MAGE_fire": "화염 마법사는 화염 공격력과 극대화를 쳐 주고, 다른 계열은 0점이에요.",
    "MAGE_frost": "냉기 마법사는 냉기 공격력을 쳐 주고, 다른 계열은 0점이에요.",
}


def weights_html(c):
    import gear_advice as ga
    w = ga.weights_for(c["cls"], c.get("spec"))
    key = ga.weights_key(c["cls"], c.get("spec"))
    # 1%짜리(적중·치명타)는 다른 능력치와 단위가 달라 막대 길이에서 뺀다
    PCTK = ("hit", "crit", "haste", "block", "dodge", "parry")
    top = max((v for k, v in w.items() if not k.endswith(PCTK)), default=1) or 1
    exk = max(("STRENGTH", "AGILITY", "INTELLECT", "STAMINA"), key=lambda k: w.get(k, 0))
    rows = ""
    for k, v in sorted(w.items(), key=lambda kv: -kv[1]):
        pct = min(100, v / top * 100) if not k.endswith(PCTK) else min(100, v / 12 * 100)
        rows += (f'<tr><td>{html.escape(WNAME.get(k, k))}</td><td style="width:44px;text-align:right">{v:g}</td>'
                 f'<td style="width:45%"><div class="bar" style="width:{pct:.0f}%"></div></td></tr>')
    return (f'<details class="wt"><summary>⚖️ 가중치 보기 · {html.escape(c["spec_ko"])} {html.escape(c["cls_ko"])} 점수 기준</summary>'
            f'<p class="note">아이템 점수 = 능력치 × 가중치를 모두 더한 값이에요. 예: {html.escape(WNAME.get(exk, exk))} +6이면 6 × {w.get(exk, 0):g} = {6 * w.get(exk, 0):g}점.</p>'
            f'<table>{rows}</table><p class="note">{html.escape(WNOTE.get(key, ""))} (1점)은 포에버 장비의 등급 능력치 1점당, (효과)는 옛 장비의 착용 효과 1%당 점수예요. 기준은 WoWSims 포에버 시뮬레이터 값이에요.</p></details>')


def _xy(x):
    return f" ({x[0]}, {x[1]})" if x else ""


def _money(c):
    if not c:
        return ""
    g, sv, cp = c // 10000, c // 100 % 100, c % 100
    return " ".join(f"{v}{u}" for v, u in ((g, "골"), (sv, "실"), (cp, "동")) if v)


def pattern_lines(iid, rep, side):
    """제작 아이템의 도안: 이름·필요 숙련도·도안 파는 곳·필요 평판·가격."""
    from gear_advice import SOURCES, load_crafting
    if not hasattr(pattern_lines, "craft"):
        pattern_lines.craft = load_crafting()
    c = pattern_lines.craft.get(iid)
    e = lambda x: html.escape(str(x or ""))
    if not c:
        return ""
    if c.get("trainer"):
        return "기술 전문가에게 배워요"
    out = []
    for pt in c.get("patterns", [])[:2]:
        line = (f'<b>{e(pt["name"])}</b>' if ':' in (pt.get('name') or '') else f'도안 <b>{e(pt["name"])}</b>') + (f' (숙련도 {pt["skill"]})' if pt.get("skill") else "")
        subs = []
        for s in SOURCES.get(str(pt["id"]), []):
            if s.get("side") and side not in s["side"]:
                continue
            z = s.get("zone") or ""
            if s["t"] == "vendor":
                subs.append(f'🛒 상인 <b>{e(s["name"])}</b> · {e(z)}{_xy(s.get("xy"))}')
            elif s["t"] == "drop":
                subs.append(f'{"🏰 던전 " + e(z) + " · " if s.get("dungeon") else "🗡️ "}<b>{e(s["name"])}</b>' +
                            ("" if s.get("dungeon") else f" · {e(z)}{_xy(s.get('xy'))}") + " 드롭")
            elif s["t"] == "world":
                subs.append(f"🎲 여러 몹 드롭 · {e(z)}")
            elif s["t"] == "quest":
                subs.append(f'📜 퀘스트 「{e(s.get("name"))}」')
            elif s["t"] == "object":
                subs.append("📦 보물상자")
        r = rep.get(str(pt["id"]))
        if r:
            subs.append(f'<span class="rep">⚑ {e(r)}</span>')
        if pt.get("price"):
            subs.append(f'💰 도안 가격 {_money(pt["price"])}')
        out.append(line + "".join(f"<br>　{x}" for x in subs[:4]))
    return "<br>".join(out)


def source_detail(iid, name, faction="HORDE", where="", rep=None):
    """구하는 곳 자세히 (QuestieDB 자료). 아이템 하나의 HTML 상자."""
    from gear_advice import SOURCES, RECIPES
    side = "H" if faction == "HORDE" else "A"
    e = lambda x: html.escape(str(x or ""))
    rows = []
    craft = RECIPES.get(name) or (where.split(" / ")[0][4:] if where.startswith("제작: ") else None)
    if craft:
        rows.append(("🔨", "제작", f"<b>{e(craft)}</b>으로 만들어요", pattern_lines(iid, rep or {}, side)))
    for s in SOURCES.get(str(iid), []):
        if s.get("side") and side not in s["side"]:
            continue
        z = s.get("zone") or ""
        lv = f' · {s["lvl"]}레벨' if s.get("lvl") else ""
        if s["t"] == "drop":
            if s.get("dungeon"):
                who = "보스" if s.get("boss") and not s.get("rare") else "몬스터"
                rows.append(("🏰", "던전 드롭", f"<b>{e(z)}</b>", f"{who} <b>{e(s['name'])}</b>{lv}"))
            elif s.get("rare"):
                rows.append(("⭐", "희귀 몹", f"<b>{e(s['name'])}</b>{lv}", f"{e(z)}{_xy(s.get('xy'))}"))
            else:
                rows.append(("🗡️", "필드 몬스터", f"<b>{e(s['name'])}</b>{lv}", f"{e(z)}{_xy(s.get('xy'))}"))
        elif s["t"] == "world":
            rows.append(("🎲", "던전 드롭(여러 몹)" if s.get("dungeon") else "필드 드롭(여러 몹)",
                         f"{s.get('n', '')}종류 몹이 떨궈요", e(z)))
        elif s["t"] == "vendor":
            rows.append(("🛒", "상인", f"<b>{e(s['name'])}</b>", f"{e(z)}{_xy(s.get('xy'))}"))
        elif s["t"] == "quest":
            g = s.get("giver") or {}
            lv = []
            if s.get("qlvl"):
                lv.append(f'퀘스트 {s["qlvl"]}레벨')
            if s.get("rlvl"):
                lv.append(f'{s["rlvl"]}레벨부터')
            sub = []
            if g:
                sub.append(f'주는 사람: <b>{e(g["name"])}</b> · {e(g.get("zone") or z)}{_xy(g.get("xy"))}')
            if s.get("text"):
                sub.append(f'할 일: {e(s["text"])}')
            rows.append(("📜", "퀘스트 보상", ((f'<a class="ql" href="https://www.wowhead.com/forever/ko/quest={int(s["id"])}" target="_blank" rel="noopener">「<b>{e(s["name"])}</b>」 ↗</a>' if s.get("id") else f'「<b>{e(s["name"])}</b>」') if s.get("name") else "이름 모를 퀘스트") + (f' <span class="dim">({", ".join(lv)})</span>' if lv else ""),
                         "<br>".join(sub)))
        elif s["t"] == "object":
            rows.append(("📦", "보물상자·채집물", "필드에서 열거나 캐서 얻어요", ""))
    if not rows:
        return '<div class="srcbox"><p class="lab">구하는 곳</p><div class="dim">자료 없음 (포에버 새 아이템일 수 있어요)</div></div>'
    body = "".join(f'<div class="sr"><span class="si">{i}</span><div><div class="st">{e(t)}</div><div>{a}</div>'
                   + (f'<div class="sd">{b}</div>' if b else "") + "</div></div>" for i, t, a, b in rows[:4])
    return f'<div class="srcbox"><p class="lab">구하는 곳</p>{body}</div>'


LEFT = [("head", "머리"), ("neck", "목"), ("shoulder", "어깨"), ("back", "등"), ("chest", "가슴"), ("wrist", "손목")]
RIGHT = [("hand", "손"), ("waist", "허리"), ("leg", "다리"), ("foot", "발"), ("leftFinger", "반지"), ("rightFinger", "반지"),
         ("leftTrinket", "장신구"), ("rightTrinket", "장신구")]
BOTTOM = [("weapon", "주무기"), ("offhand", "보조"), ("ranged", "원거리")]
QCSS = {"POOR": "#9d9d9d", "COMMON": "#ffffff", "UNCOMMON": "#1eff00", "RARE": "#0070dd", "EPIC": "#a335ee",
        "LEGENDARY": "#ff8000"}

DOLL_CSS = """
.doll{display:grid;grid-template-columns:64px 1fr 64px;gap:10px;align-items:start;background:#0d0e12 center/cover no-repeat;
 border-radius:10px;padding:10px;position:relative;min-height:560px}
.doll .col{display:flex;flex-direction:column;gap:8px}
.doll .fig{align-self:stretch;display:flex;align-items:flex-end;justify-content:center;overflow:hidden}
.doll .fig img{max-width:100%;max-height:560px;object-fit:contain;filter:drop-shadow(0 6px 12px #000)}
.slot{position:relative;width:60px;height:60px;border-radius:6px;border:2px solid #444;background:#000 center/cover;cursor:pointer;padding:0}
.slot.empty{opacity:.35}
.slot.on{outline:3px solid var(--gold);outline-offset:1px}
.slot .up{position:absolute;right:-6px;top:-6px;background:var(--up);color:#000;font-size:11px;font-weight:bold;border-radius:999px;padding:1px 5px}
.slot .up.urg{background:#ff3b30;color:#fff;font-size:13px;padding:1px 7px;animation:pulse 1.2s ease-in-out infinite}
.slot:has(.urg){box-shadow:0 0 0 2px #ff3b30,0 0 12px #ff3b30aa}
@keyframes pulse{50%{transform:scale(1.25)}}
@media (prefers-reduced-motion:reduce){.slot .up.urg{animation:none}}
.slot .up.bis{background:var(--gold);color:#000;font-size:10px;padding:1px 5px}
.slot:has(.bis){box-shadow:0 0 0 2px var(--gold),0 0 12px #ffd100aa}
.bisbar{background:#2e2608;border:1px solid var(--gold);color:#ffe27a;border-radius:8px;padding:8px 12px;margin:0 0 10px;font-weight:bold}
.ilvl{color:var(--gold)}
.ilvl b{font-size:1.15em}
.urgbar{background:#3a1010;border:1px solid #ff3b30;color:#ffb3ad;border-radius:8px;padding:8px 12px;margin:0 0 10px;font-weight:bold}
.bottom{display:flex;gap:10px;justify-content:center;margin-top:10px}
.wrap{display:grid;grid-template-columns:minmax(300px,420px) 1fr;gap:16px;align-items:start}
@media (max-width:860px){.wrap{grid-template-columns:1fr}.doll{min-height:440px}.doll .fig img{max-height:440px}}
.cmp h2{margin:0 0 8px;font-size:18px}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:12px}
@media (max-width:560px){.pair{grid-template-columns:1fr}}
.lab{font-size:13px;color:var(--dim);margin:0 0 4px}
.ranks{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 10px}
.ranks button{flex:1 1 150px;text-align:left;background:#262833;border:1px solid #3a3d4b;border-radius:8px;color:var(--txt);padding:8px 10px;cursor:pointer;font:inherit}
.ranks button.on{border-color:var(--gold)}
.ranks b{font-size:12px;color:var(--gold);display:block}
.ranks .better{color:var(--up);font-size:12px}
.ranks button.sm{padding:6px 10px}.ranks button.sm .w{display:none}
.more{margin:8px 0 4px;background:none;border:1px dashed var(--edge);color:var(--txt);border-radius:8px;padding:7px 14px;cursor:pointer;font-size:14px}
.wt{margin-top:14px;background:var(--panel);border-radius:10px;padding:10px 14px}.wt summary{cursor:pointer;font-weight:bold}
.wt table{width:100%;border-collapse:collapse;margin-top:8px;font-size:14px}.wt td{padding:4px 6px;border-top:1px solid #2a2d38}
.wt .bar{height:8px;background:var(--gold);border-radius:4px}.wt .note{color:var(--dim);font-size:13px;margin:8px 0 0}
.ranks .w{display:block;font-size:12px;color:var(--dim);margin-top:3px}
.hint{font-size:12px;color:var(--dim)}
.diff{margin:8px 0 6px 56px;background:#0b0c14;border:1px solid #2c2f3b;border-radius:6px;padding:6px 10px;font-size:14px}
.diff .lab{margin:0 0 2px}
.diff .plus{color:#1eff00}.diff .minus{color:#ff4040}
"""

JS = """
const D=JSON.parse(document.getElementById('d').textContent);
let cur=null,N=3;
function show(k,keep){if(k!==cur)N=3;cur=k;document.querySelectorAll('.slot').forEach(b=>b.classList.toggle('on',b.dataset.k===k));
 const s=D[k];const el=document.getElementById('cmp');const p=s.picks;
 let r='<h2>'+s.label+'</h2>'+(s.urgent?'<div class="urgbar">⚠ 빨리 교체하세요 · '+s.urgent+'</div>':'')+(s.bis?'<div class="bisbar">🏆 BiS · '+s.bis+'</div>':'');
 if(p.length){r+='<div class="ranks">'+p.slice(0,N).map((x,i)=>'<button class="'+(i>=3?'sm':'')+'" data-i="'+i+'" onmouseenter="pick('+i+')" onclick="pick('+i+')"><b>'+(i+1)+'위</b><span style="color:'+x.qc+'">'+x.name+'</span>'+(x.better?' <span class="better">▲ 더 좋아요</span>':'')+'<span class="w">'+x.where+'</span></button>').join('')+'</div>';
  if(p.length>N) r+='<button class="more" onclick="N=Math.min(N+10,30);show(cur,1)">+ 더 보기 ('+(N+1)+'~'+Math.min(N+10,p.length)+'위)</button>';}
 else r+='<p class="hint">비교할 후보가 없어요.</p>';
 r+='<div class="pair"><div><p class="lab">지금 낀 것</p>'+(s.cur?s.cur.html:'<p class="hint">비어 있어요</p>')+'</div><div id="pp"></div></div>';
 const sel=keep?(show.sel||0):0; el.innerHTML=r; if(p.length) pick(sel);
 if(!keep && window.innerWidth<=860 && show.ready) el.scrollIntoView({behavior:'smooth'});
}
function pick(i){const x=D[cur].picks[i];show.sel=i;
 document.querySelectorAll('.ranks button').forEach(b=>b.classList.toggle('on',+b.dataset.i===i));
 document.getElementById('pp').innerHTML='<p class="lab">'+(i+1)+'위 추천</p>'+x.html+x.diff+x.detail+'<div class="src"><a href="'+x.url+'" target="_blank" rel="noopener">Wowhead에서 보기</a></div>';}
const first=document.querySelector('.slot .urg')||document.querySelector('.slot .up');
show(first?first.parentNode.dataset.k:document.querySelector('.slot').dataset.k); show.ready=1;
"""


EXTRA_LABEL = {"armor": "방어도", "dps": "초당 공격력", "rdps": "초당 공격력", "hit": "적중 %", "crit": "치명타 %",
               "spell_hit": "주문 적중 %", "spell_crit": "주문 극대화 %", "ATTACK_POWER": "전투력",
               "RANGED_ATTACK_POWER": "원거리 전투력", "SPELL_POWER": "주문력"}


def stat_diff(new_pv, old_pv):
    """착용하면 바뀌는 능력치: [(이름, 증감)] — 초록은 오름, 빨강은 내림."""
    from gear_advice import stats_of
    names = dict(EXTRA_LABEL)
    for pv in (old_pv, new_pv):
        for x in (pv or {}).get("stats") or []:
            t = x.get("type") or {}
            if t.get("type") and t.get("name"):
                names[t["type"]] = t["name"]
    a, b = stats_of(new_pv or {}), stats_of(old_pv or {})
    out = []
    for k in list(dict.fromkeys(list(b) + list(a))):
        d = round((a.get(k) or 0) - (b.get(k) or 0), 1)
        if abs(d) >= 0.05:
            out.append((names.get(k, k), int(d) if d == int(d) else d))
    return out


def diff_html(diff):
    if not diff:
        return '<div class="diff"><p class="lab">착용하면</p><div class="hint">능력치 변화 없음</div></div>'
    rows = "".join(f'<div class="{"plus" if d > 0 else "minus"}">{"+" if d > 0 else ""}{d} {html.escape(n)}</div>'
                   for n, d in sorted(diff, key=lambda x: -x[1]))
    return f'<div class="diff"><p class="lab">착용하면 바뀌는 능력치</p>{rows}</div>'


def forg_link(c):
    """ForG 레벨별 BiS 페이지가 있으면 링크 (tools/forg/build.py 가 forg/ 에 만듦)."""
    if not os.path.exists(os.path.join(ROOT, "forg", page_name(c["slug"]))):
        return ""
    return (f'<p style="margin:6px 0 0"><a style="color:var(--gold);font-size:14px" '
            f'href="forg/{urllib.parse.quote(page_name(c["slug"]))}">🏆 ForG 레벨별 BiS와 비교</a></p>')


def char_page(c, all_chars, updated):
    by_gk, adv_of = {}, {}
    for a in c["advice"]:
        for h in a["have"]:
            by_gk[h.get("gk")] = (h, a)
    data, buttons = {}, {}
    for gk, label in LEFT + RIGHT + BOTTOM:
        h, a = by_gk.get(gk, (None, None))
        if not h:
            buttons[gk] = f'<button class="slot empty" data-k="{gk}" title="{label}" onclick="show(\'{gk}\')"></button>'
            data[gk] = {"label": label, "cur": None, "picks": []}
            continue
        picks = []
        for p in (a["picks"] if a else [])[:30]:
            picks.append({"name": html.escape(p["name"]), "qc": QCSS.get(p.get("q"), "#fff"),
                          "html": tip_html(p["pv"], p.get("icon"), p.get("level"), p["url"]),
                          "where": html.escape(p.get("where") or "자료 없음"),
                          "url": html.escape(p["url"]), "better": p["score"] > h["score"],
                          "diff": diff_html(stat_diff(p["pv"], h["pv"])),
                          "detail": source_detail(p["id"], p["name"], c.get("faction", "HORDE"), p.get("where") or "", p.get("pattern_rep"))})
        q = ((h["pv"].get("quality") or {}).get("type"))
        data[gk] = {"label": f'{label} · {html.escape(h["name"])}',
                    "cur": {"html": tip_html(h["pv"], h.get("icon"), None, h["url"])}, "picks": picks}
        urg = h.get("urgent")
        # BiS: 지금 레벨에서 구할 수 있는 후보 중 낀 것보다 점수 높은 게 없음
        bis = (not urg and h.get("score", 0) > 0 and (a or {}).get("pool", 0) > 0
               and not any(p["score"] > h["score"] for p in (a["picks"] if a else [])))
        if urg:
            up = f'<span class="up urg" title="빨리 교체: {html.escape(urg)}">!</span>'
        elif bis:
            up = '<span class="up bis" title="BiS: 지금 레벨 최고">BiS</span>'
        else:
            up = '<span class="up">▲</span>' if any(x["better"] for x in picks) else ""
        data[gk]["urgent"] = html.escape(urg) if urg else None
        data[gk]["bis"] = f'지금 {c.get("level", "")}레벨에서 구할 수 있는 아이템 {a["pool"]}개 중 이 특성 점수 최고예요' if bis else None
        bg = f'background-image:url({html.escape(h["icon"])});' if h.get("icon") else ""
        buttons[gk] = (f'<button class="slot" data-k="{gk}" title="{label}" onclick="show(\'{gk}\')" '
                       f'style="{bg}border-color:{QCSS.get(q, "#444")}">{up}</button>')
    left = "".join(buttons[k] for k, _ in LEFT)
    right = "".join(buttons[k] for k, _ in RIGHT)
    bottom = "".join(buttons[k] for k, _ in BOTTOM)
    fig = f'<img src="{html.escape(c["render"])}" alt="">' if c.get("render") else ""
    bgstyle = f' style="background-image:linear-gradient(#0008,#000a),url({html.escape(c["bg"])})"' if c.get("bg") else ""
    nav = "".join(f'<a class="{"on" if x["slug"] == c["slug"] else ""}" href="{urllib.parse.quote(page_name(x["slug"]))}">'
                  f'{html.escape(x["name"])}</a>' for x in all_chars)
    title = f'{c["name"]} 아이템'
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title>
<style>{CSS}{DOLL_CSS}{TABS_CSS}</style></head><body><main>
{tabs("gear") if os.path.exists(CRAFT_PATH) else ""}
<header><h1>{html.escape(c["name"])}</h1><p>{c["level"]}레벨 {html.escape(c.get("race_ko", ""))} {html.escape(c["spec_ko"])} {html.escape(c["cls_ko"])}{avg_ilvl_html(c)} · {updated} 기준</p>{talent_link(c)}{forg_link(c)}</header>
<div class="wrap"><div><div class="doll"{bgstyle}><div class="col">{left}</div><div class="fig">{fig}</div><div class="col">{right}</div></div>
<div class="bottom">{bottom}</div><p class="hint"><b style="color:#ff6b60">!</b> 표시는 빨리 바꾸면 좋은 부위(10레벨 이상 낮거나 1위가 20% 이상 좋음), ▲ 표시는 더 좋은 아이템이 있는 부위, <b style="color:var(--gold)">BiS</b> 표시는 지금 레벨에서 최고 아이템을 낀 부위예요. 부위를 누르면 오른쪽(휴대폰은 아래)에서 비교해요.</p>{weights_html(c)}</div>
<div id="cmp" class="cmp"></div></div>
<script type="application/json" id="d">{blob}</script><script>{JS}</script>
{FOOT}
</main></body></html>"""


FOOT = """<footer>순위는 직업·특성별 능력치 가중치로 매긴 어림값이에요(제작·무작위 능력치 아이템은 빠질 수 있어요).
아이템 정보: Blizzard Battle.net API + <a href="https://github.com/wowsims/forever">WoWSims 포에버</a>(MIT) · 구하는 곳: <a href="https://github.com/Questie/QuestieDB">QuestieDB</a> 포에버 자료(GPLv3) ·
아이템 링크: Wowhead</footer>"""


def crop_render(url, dest):
    """전신 그림은 빈 공간이 커서 사람 부분만 잘라 저장한다."""
    import io
    import urllib.request
    from PIL import Image
    from wow_daily import UA
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        im = Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=30).read())).convert("RGBA")
        box = im.getchannel("A").point(lambda a: 255 if a > 20 else 0).getbbox()
        if box:
            im = im.crop(box)
        im.thumbnail((600, 900))
        im.save(dest, optimize=True)
        return True
    except Exception:
        return False


def guide_links():
    """guides/index.json 목록을 레벨 순서대로 카드로."""
    try:
        with open(os.path.join(ROOT, "guides", "index.json"), encoding="utf-8") as f:
            gs = sorted(json.load(f), key=lambda g: (g["min"], g["max"]))
    except Exception:
        return ""
    return "".join(f'<a href="guides/{urllib.parse.quote(g["file"])}"><b>{html.escape(g["name"])} ({html.escape(g["side"])})</b><br>'
                   f'<span class="src">{g["min"]}~{g["max"]}레벨 · 퀘스트 묶음 {g["bundles"]}개</span></a>' for g in gs)


def write_site(result):
    os.makedirs(SITE, exist_ok=True)
    os.makedirs(os.path.join(SITE, "img"), exist_ok=True)
    for c in result:
        if c.get("render"):
            name = f'img/{c["slug"]}.png'
            if crop_render(c["render"], os.path.join(SITE, name)):
                c["render"] = urllib.parse.quote(name)
    updated = dt.datetime.now(KST).strftime("%-m월 %-d일 %H:%M")
    import talent_page as tp
    for c in result:
        with open(os.path.join(SITE, page_name(c["slug"])), "w", encoding="utf-8") as f:
            f.write(char_page(c, result, updated))
        if tp.has_talents(c):
            with open(os.path.join(SITE, tp.talent_page_name(c["slug"])), "w", encoding="utf-8") as f:
                f.write(tp.talent_page(c, result, updated, CSS + TABS_CSS, FOOT,
                                       tabs("gear") if os.path.exists(CRAFT_PATH) else "", page_name))
    links = "".join(f'<a href="{urllib.parse.quote(page_name(c["slug"]))}"><b>{html.escape(c["name"])}</b><br>'
                    f'<span class="src">{c["level"]}레벨 {html.escape(c["spec_ko"])} {html.escape(c["cls_ko"])}'
                    + (f' · 평균 템렙 {avg_ilvl(c):.1f}' if avg_ilvl(c) else "") + ' · '
                    f'바꿀 만한 부위 {sum(1 for a in c["advice"] if any(p["score"] > a["now"]["score"] for p in a["picks"]))}곳</span></a>'
                    for c in result)
    with open(os.path.join(SITE, "index.html"), "w", encoding="utf-8") as f:
        f.write(f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>호드 전령 아이템 보기</title>
<style>{CSS}{TABS_CSS}</style></head><body><main><header><h1>⚔️ 호드 전령 · 내 아이템 보기</h1><p>{updated} 기준</p></header>
{tabs("gear") if os.path.exists(CRAFT_PATH) else ""}
<div class="cards" style="margin-top:14px">{links}</div>
<h2 style="margin-top:22px">🗺️ 지역 가이드</h2><div class="cards" style="margin-top:10px">{guide_links()}</div>{FOOT}</main></body></html>""")
    with open(os.path.join(SITE, ".nojekyll"), "w") as f:
        f.write("")
    write_crafting()


# ── 전문기술 탭 ─────────────────────────────────────────
CRAFT_PATH = os.path.join(ROOT, "data", "crafting.json")
PROF_KO = [("tailoring", "🧵 재봉술"), ("leatherworking", "🦬 가죽세공"), ("blacksmithing", "🔨 대장기술"),
           ("engineering", "⚙️ 기계공학"), ("enchanting", "✨ 마법부여"), ("alchemy", "⚗️ 연금술")]
BANDS = [(1, 19), (20, 29), (30, 39), (40, 49), (50, 60)]
SLOT_NAME = {"head": "머리", "neck": "목", "shoulder": "어깨", "back": "망토", "chest": "가슴", "wrist": "손목",
             "hand": "손", "waist": "허리", "leg": "다리", "foot": "발", "finger": "반지", "trinket": "장신구",
             "offhand": "보조장비", "weapon1h": "한손 무기", "weapon2h": "양손 무기", "ranged": "원거리"}
# 재질 버튼: (열쇠, 이름). 아이템 slot 열쇠 "chest:1" 의 뒤 숫자가 재질
MATS = [("1", "천"), ("2", "가죽"), ("3", "사슬"), ("4", "판금"), ("w", "무기"), ("etc", "망토·장신구 등")]
# 능력치 버튼: (열쇠, 이름, API 능력치 이름들, 제조법 이름에서 찾을 글자)
STATS = [
    ("str", "힘", {"STRENGTH"}, ("힘",)),
    ("agi", "민첩", {"AGILITY"}, ("민첩",)),
    ("sta", "체력", {"STAMINA"}, ("체력",)),
    ("int", "지능", {"INTELLECT"}, ("지능",)),
    ("spi", "정신력", {"SPIRIT", "MANA_REGENERATION"}, ("정신력", "마나 회복")),
    ("sp", "주문력", {"SPELL_POWER", "SPELL_DAMAGE_DONE", "BONUS_STAT_SHADOW_DAMAGE_DONE", "BONUS_STAT_FIRE_DAMAGE_DONE",
                    "BONUS_STAT_FROST_DAMAGE_DONE", "BONUS_STAT_ARCANE_DAMAGE_DONE", "BONUS_STAT_NATURE_DAMAGE_DONE",
                    "BONUS_STAT_HOLY_DAMAGE_DONE"}, ("주문력", "주문 공격력", "주문 피해", "공격력")),
    ("heal", "치유", {"SPELL_HEALING_DONE"}, ("치유",)),
    ("ap", "전투력", {"ATTACK_POWER", "RANGED_ATTACK_POWER"}, ("전투력",)),
    ("crit", "치명·적중", {"CRIT_RATING", "HIT_RATING", "crit", "hit", "spell_crit", "spell_hit"}, ("치명", "적중", "극대화")),
    ("def", "방어", {"DEFENSE_SKILL_RATING", "DODGE_RATING", "PARRY_RATING", "BLOCK_RATING", "EXTRA_ARMOR"},
     ("방어", "회피", "막기")),
    ("res", "저항", {"FIRE_RESISTANCE", "NATURE_RESISTANCE", "FROST_RESISTANCE", "SHADOW_RESISTANCE", "ARCANE_RESISTANCE",
                   "BONUS_STAT_SPELL_RESISTANCE_ALL_SCHOOLS"}, ("저항",)),
]

TABS_CSS = """
.tabs{display:flex;gap:8px;margin:10px 0 4px}
.tabs a{padding:7px 14px;border-radius:8px;background:var(--panel);text-decoration:none;font-weight:bold;border:1px solid #333645}
.tabs a.on{border-color:var(--gold);color:var(--gold)}
"""

CRAFT_CSS = """
.chips{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0}
.chips .lab{font-size:12px;color:var(--dim);align-self:center;min-width:44px}
.chips button{padding:5px 11px;border:1px solid #333645;border-radius:999px;background:var(--panel);color:var(--txt);font:inherit;font-size:14px;cursor:pointer}
.chips button.on{border-color:var(--gold);color:var(--gold)}
.why{display:flex;flex-wrap:wrap;gap:6px;margin:2px 0}
.why span{font-size:12px;padding:2px 8px;border-radius:999px;background:#2a2d38;color:var(--txt)}
.why span.top{background:#3a2a10;color:var(--up)}
.recipe{font-size:13px;color:var(--dim)}
.recipe b{color:var(--txt);font-weight:normal}
.citem{background:var(--panel);border-radius:10px;padding:10px;display:flex;flex-direction:column;gap:6px}
.clist{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:12px}
.lvl{font-size:13px;color:var(--gold)}
.search{width:100%;padding:9px 12px;border-radius:8px;border:1px solid #333645;background:var(--panel);color:var(--txt);font:inherit;font-size:15px;margin:6px 0}
.book .n{font-size:15px;font-weight:bold;text-decoration:none}
.book .d{font-size:13px;color:var(--txt)}
h2.sec{font-size:16px;margin:18px 0 8px}
"""

CRAFT_JS = """
// 버튼은 .chips 안에서만 찾는다(카드도 data-p·data-b·data-m 을 가지고 있어서 섞이면 카드를 누를 때 필터가 바뀜)
const btn=a=>document.querySelectorAll('.chips button['+a+']');
let P=document.querySelector('.chips button[data-p].on').dataset.p, B='all', M='all', Q='', G='good'; const S=new Set();
const cards=[...document.querySelectorAll('.citem')];
cards.forEach(e=>e._t=e.textContent.toLowerCase().replace(/\\s+/g,''));
function show(e,g){
 if(!Q && e.dataset.p!==P) return false;
 if(g==='good' && !e.classList.contains('book') && !e.dataset.g) return false;
 const book=e.classList.contains('book');
 if(B!=='all'&&(book||e.dataset.b!==B)) return false;
 if(M!=='all'&&(book||e.dataset.m!==M)) return false;
 const st=(e.dataset.st||'').split(' ');
 for(const s of S) if(!st.includes(s)) return false;
 if(Q && !e._t.includes(Q)) return false;
 return true;}
function apply(){let n=0,nb=0;
 cards.forEach(e=>{const v=show(e,G);e.style.display=v?'':'none';if(v){e.classList.contains('book')?nb++:n++;}});
 document.getElementById('booksec').style.display=nb?'':'none';
 let t=(Q?'모든 전문기술에서 ':'')+'장비 '+n+'개'+(nb?' · 제조법 '+nb+'개':'');
 if(G==='good'){const all=cards.filter(e=>!e.classList.contains('book')&&show(e,'all')).length;
  if(all>n) t=n||nb?t+' · 「모든 제작품」을 누르면 '+all+'개':'추천 기준에 드는 건 없어요. 「모든 제작품」을 누르면 '+all+'개 보여요';}
 if(!n&&!nb&&!t.includes('모든 제작품')) t='고른 조건에 맞는 제작품이 없어요';
 document.getElementById('cnt').textContent=t;}
function one(attr,set){btn(attr).forEach(b=>b.onclick=()=>{set(b.getAttribute(attr));
 btn(attr).forEach(x=>x.classList.toggle('on',x===b));apply()});}
one('data-g',v=>G=v); one('data-p',v=>P=v); one('data-b',v=>B=v); one('data-m',v=>M=v);
btn('data-s').forEach(b=>b.onclick=()=>{const k=b.dataset.s;
 if(k==='all'){S.clear();}else{S.has(k)?S.delete(k):S.add(k);}
 btn('data-s').forEach(x=>x.classList.toggle('on',x.dataset.s==='all'?S.size===0:S.has(x.dataset.s)));apply()});
document.getElementById('q').oninput=e=>{Q=e.target.value.toLowerCase().replace(/\\s+/g,'');apply()};
apply();
"""


def tabs(on):
    return (f'<div class="tabs"><a class="{"on" if on == "gear" else ""}" href="index.html">🧰 내 아이템</a>'
            f'<a href="forg/index.html">🏆 BiS (ForG)</a>'
            f'<a class="{"on" if on == "craft" else ""}" href="crafting.html">⚒️ 전문기술</a></div>')


def ilvl_top(o):
    """같은 레벨대 같은 부위 아이템의 90% 이상보다 아이템 레벨이 높다."""
    return o["peers"] >= 5 and o.get("ilvl_below", 0) >= 0.9


MAIN_ARMOR = {"WARLOCK": lambda rl: {1}, "DRUID": lambda rl: {1, 2}, "DRUID_feral": lambda rl: {2},
              "HUNTER": lambda rl: {2} if rl < 40 else {3}, "WARRIOR": lambda rl: {3} if rl < 40 else {4}}


def fits(cls, o):
    """그 직업이 보통 입는 재질인가 (천옷은 흑마·드루이드만, 판금은 40부터 전사 등). 망토·반지·무기는 모두."""
    part = o["slot"].split(":")
    if len(part) < 2 or part[1].startswith("w"):
        return True
    return int(part[1]) in MAIN_ARMOR[cls](o["rl"])


def top_classes(o):
    return {k: v for k, v in o["cls"].items() if v["rank"] <= 3 and v["of"] >= 5 and fits(k, o)}


def is_good(o):
    """아이템 레벨이 같은 레벨대 상위 10%, 또는 친구 직업 하나라도 능력치 3위 안 (비교 대상 5개 이상)."""
    if ilvl_top(o):
        return True
    return bool(top_classes(o))


def mat_of(o):
    part = o["slot"].split(":")
    if len(part) < 2:
        return "etc"
    return "w" if part[1].startswith("w") else (part[1] if part[1] in ("1", "2", "3", "4") else "etc")


def stat_tags(o):
    from gear_advice import stats_of
    have = set(stats_of(o["pv"] or {}))
    have |= {(x.get("type") or {}).get("type") for x in (o["pv"] or {}).get("stats") or []}
    return " ".join(k for k, _, names, _ in STATS if have & names)


def text_tags(text):
    return " ".join(k for k, _, _, words in STATS if any(w in text for w in words))


def recipe_text(o):
    from gear_advice import where
    if o["patterns"]:
        parts = []
        for p in o["patterns"][:2]:
            w = where(p["id"], "HORDE") or "구하는 곳 자료 없음 (필드 드롭이나 새 상인일 수 있어요)"
            sk = f' · 숙련도 {p["skill"]}' if p.get("skill") else ""
            url = f'https://www.wowhead.com/forever/ko/item={p["id"]}'
            parts.append(f'<a href="{url}" target="_blank" rel="noopener"><b>{html.escape(p["name"])}</b></a>{sk}<br>'
                         f'{html.escape(w)}')
        return "📜 " + "<br>📜 ".join(parts)
    return "📜 <b>기술 전문가(트레이너)에게 배움</b>"


def craft_card(o):
    band = next((f"{lo}-{hi}" for lo, hi in BANDS if lo <= o["rl"] <= hi), "50-60")
    slot = SLOT_NAME.get(o["slot"].split(":")[0], o["inv"])
    why = []
    if ilvl_top(o):
        why.append(f'<span class="top">아이템 레벨이 같은 레벨 {html.escape(slot)} {o["peers"]}개 중 '
                   f'{round(o["ilvl_below"] * 100)}%보다 높음</span>')
    for v in sorted(top_classes(o).values(), key=lambda v: v["rank"]):
        why.append(f'<span class="top">{html.escape(v["ko"])} 능력치 {v["rank"]}위 / {v["of"]}개</span>')
    url = f'https://www.wowhead.com/forever/ko/item={o["id"]}'
    g = ' data-g="1"' if is_good(o) else ""
    return (f'<div class="citem" data-p="{o["prof"]}" data-b="{band}" data-m="{mat_of(o)}" data-st="{stat_tags(o)}"{g}>'
            f'<div class="lvl">착용 {o["rl"]}레벨 · 아이템 레벨 {o["ilvl"]} · {html.escape(slot)} {html.escape(o["sub"])}</div>'
            f'{tip_html(o["pv"], o.get("icon"), None, url)}<div class="why">{"".join(why)}</div>'
            f'<div class="recipe">{recipe_text(o)}</div></div>')


def book_card(b):
    from gear_advice import where
    w = where(b["id"], "HORDE") or "구하는 곳 자료 없음 (필드 드롭이나 새 상인일 수 있어요)"
    url = f'https://www.wowhead.com/forever/ko/item={b["id"]}'
    color = QCSS.get(b.get("q"), "#fff")
    desc = b.get("desc") or (f'{b["makes"]} 만드는 법' if b.get("makes") else "")
    return (f'<div class="citem book" data-p="{b["prof"]}" data-st="{text_tags(b["name"] + " " + desc)}">'
            f'<div class="lvl">숙련도 {b["skill"]}</div>'
            f'<a class="n" href="{url}" target="_blank" rel="noopener" style="color:{color}">{html.escape(b["name"])}</a>'
            f'<div class="d">{html.escape(desc)}</div><div class="recipe">📍 {html.escape(w)}</div></div>')


def write_crafting(updated=None):
    if not os.path.exists(CRAFT_PATH):
        return False
    data = json.load(open(CRAFT_PATH, encoding="utf-8"))
    items = data["items"]  # 추천 아닌 것도 넣고 '모든 제작품' 버튼으로 본다
    have = {o["prof"] for o in items} | {b["prof"] for b in data.get("book", [])}
    profs = [(k, v) for k, v in PROF_KO if k in have]
    pbtn = "".join(f'<button data-p="{k}" class="{"on" if i == 0 else ""}">{v}</button>' for i, (k, v) in enumerate(profs))
    bbtn = '<span class="lab">레벨</span><button data-b="all" class="on">전체</button>' + "".join(
        f'<button data-b="{lo}-{hi}">{lo}~{hi}</button>' for lo, hi in BANDS)
    mbtn = '<span class="lab">재질</span><button data-m="all" class="on">전체</button>' + "".join(
        f'<button data-m="{k}">{v}</button>' for k, v in MATS)
    sbtn = '<span class="lab">능력치</span><button data-s="all" class="on">전체</button>' + "".join(
        f'<button data-s="{k}">{v}</button>' for k, v, _, _ in STATS)
    cards = "".join(craft_card(o) for o in items)
    books = "".join(book_card(b) for b in data.get("book", []) if b.get("name"))
    page = f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>전문기술 추천 제작품</title>
<style>{CSS}{TABS_CSS}{CRAFT_CSS}</style></head><body><main>
<header><h1>⚒️ 만들면 좋은 제작품</h1><p>같은 착용 레벨(2레벨 아래까지) 같은 부위 아이템과 비교해 아이템 레벨이 상위 10%이거나 능력치가 3위 안인 것만 모았어요 · 호드 기준</p></header>
{tabs("craft")}
<input id="q" class="search" type="search" placeholder="🔍 이름·얻는 곳으로 찾기">
<div class="chips"><span class="lab">보기</span><button data-g="good" class="on">⭐ 추천만</button><button data-g="all">모든 제작품</button></div>
<div class="chips">{pbtn}</div><div class="chips">{bbtn}</div><div class="chips">{mbtn}</div><div class="chips">{sbtn}</div>
<p class="hint">능력치는 여러 개 고르면 모두 가진 것만 보여요. 마법부여·연금술은 장비가 적어서 제조법 목록을 아래에 같이 보여 줘요.</p>
<p class="hint" id="cnt"></p>
<div class="clist">{cards}</div>
<h2 class="sec" id="booksec">📜 제조법 목록 (숙련도 순)</h2><div class="clist">{books}</div>
<footer>능력치 순위는 우리 친구들 직업(흑마법사·드루이드·사냥꾼·전사) 가중치로 매긴 어림값이에요. 무작위 능력치(…의 올빼미 등) 아이템과 API에 없는 포에버 신규 아이템은 비교에서 빠질 수 있어요. 자료 {html.escape(data.get("made", ""))} 기준.<br>
아이템 정보: Blizzard Battle.net API · 도안 구하는 곳: <a href="https://github.com/Questie/QuestieDB">QuestieDB</a> 포에버 자료(GPLv3) · 아이템 링크: Wowhead</footer>
<script>{CRAFT_JS}</script></main></body></html>"""
    os.makedirs(SITE, exist_ok=True)
    with open(os.path.join(SITE, "crafting.html"), "w", encoding="utf-8") as f:
        f.write(page)
    return True
