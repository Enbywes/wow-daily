"""'특성 보기' 페이지: 캐릭터가 찍은 특성을 게임 특성 창처럼 세 나무로 보여 준다.

자료: 찍은 특성 = 와우 포에버 전투정보실, 칸 배치 = WoWSims Forever(MIT),
한국어 이름·설명·아이콘 = 블리자드 Battle.net API(포에버). 만드는 법: tools/build_talents.py
"""
import html
import json
import os
import urllib.parse

ROOT = os.path.dirname(os.path.abspath(__file__))
TALENTS_PATH = os.path.join(ROOT, "data", "talents.json")
TALENTS = json.load(open(TALENTS_PATH, encoding="utf-8")) if os.path.exists(TALENTS_PATH) else {}

TREE_KO = {"Arms": "무기", "Fury": "분노", "Protection": "방어", "Holy": "신성", "Retribution": "징벌",
           "Beast Mastery": "야수", "Marksmanship": "사격", "Survival": "생존", "Assassination": "암살", "Combat": "전투",
           "Subtlety": "잠행", "Discipline": "수양", "Shadow": "암흑", "Elemental": "정기", "Enhancement": "고양",
           "Restoration": "복원", "Arcane": "비전", "Fire": "화염", "Frost": "냉기", "Affliction": "고통",
           "Demonology": "악마", "Destruction": "파괴", "Balance": "조화", "Feral Combat": "야성"}
CLASS_TREE_KO = {("PALADIN", "Protection"): "보호", ("DRUID", "Restoration"): "회복"}
CELL, GAP = 46, 18  # 칸 크기, 칸 사이


def talent_page_name(slug):
    return slug + "-talents.html"


def has_talents(c):
    return bool(TALENTS.get(c.get("cls")) and c.get("talent_specs"))


def taken_map(c):
    out = {}
    for s in c.get("talent_specs") or []:
        for t in s.get("talents") or []:
            out[t["id"]] = t.get("rank", 0)
    return out


def tree_html(tree, ko_name, icon, taken):
    tals = tree["talents"]
    rows = max(t["row"] for t in tals) + 1
    pts = sum(taken.get(t["id"], 0) for t in tals)
    at = {(t["row"], t["col"]): t for t in tals}
    w, h = 4 * CELL + 3 * GAP, rows * CELL + (rows - 1) * GAP
    lines = []
    for t in tals:
        if not t.get("pre"):
            continue
        pr, pc = t["pre"]
        on = taken.get(t["id"], 0) > 0
        x1, y1 = pc * (CELL + GAP) + CELL / 2, pr * (CELL + GAP) + CELL
        x2, y2 = t["col"] * (CELL + GAP) + CELL / 2, t["row"] * (CELL + GAP)
        if pr == t["row"]:  # 옆 칸으로 이어짐
            y1 = y2 = pr * (CELL + GAP) + CELL / 2
            x1 = pc * (CELL + GAP) + (CELL if pc < t["col"] else 0)
            x2 = t["col"] * (CELL + GAP) + (0 if pc < t["col"] else CELL)
        elif pc != t["col"]:  # 꺾어서 내려감
            lines.append(f'<path d="M{pc * (CELL + GAP) + (CELL if pc < t["col"] else 0)} {pr * (CELL + GAP) + CELL / 2} '
                         f'H{x2} V{y2}" class="{"on" if on else ""}"/>')
            continue
        lines.append(f'<path d="M{x1} {y1} L{x2} {y2}" class="{"on" if on else ""}"/>')
    cells = []
    for t in tals:
        r = taken.get(t["id"], 0)
        cls = "max" if r >= t["max"] else ("part" if r else "off")
        cur = t["ranks"][r - 1] if r and t["ranks"] else ""
        nxt = t["ranks"][r] if r < len(t["ranks"]) else ""
        tip = {"n": t["name"], "r": f"{r}/{t['max']}", "c": cur, "x": nxt}
        cells.append(f'<button class="tal {cls}" style="left:{t["col"] * (CELL + GAP)}px;top:{t["row"] * (CELL + GAP)}px;'
                     f'background-image:url({html.escape(t["icon"] or "")})" '
                     f'data-t="{html.escape(json.dumps(tip, ensure_ascii=False))}" aria-label="{html.escape(t["name"])} {r}/{t["max"]}">'
                     f'<span class="rk">{r}/{t["max"]}</span></button>')
    head_icon = f'<img src="{html.escape(icon)}" alt="">' if icon else ""
    return (f'<section class="tree{" zero" if not pts else ""}"><h3>{head_icon}{html.escape(ko_name)} <b>{pts}</b></h3>'
            f'<div class="grid" style="width:{w}px;height:{h}px"><svg width="{w}" height="{h}">{"".join(lines)}</svg>'
            f'{"".join(cells)}</div></section>')


def talent_page(c, all_chars, updated, css, foot, tabs_html, page_name):
    taken = taken_map(c)
    trees = TALENTS.get(c["cls"], [])
    specs = c.get("talent_specs") or []
    parts, total = [], 0
    for i, tr in enumerate(trees):
        ids = {t["id"] for t in tr["talents"]}
        # 전투정보실 특성 이름은 찍은 특성으로 맞추고, 못 맞추면 순서대로
        sp = next((s for s in specs if ids & {t["id"] for t in s.get("talents") or []}), None) or {}
        ko = sp.get("name") or CLASS_TREE_KO.get((c["cls"], tr["name_en"])) or TREE_KO.get(tr["name_en"], tr["name_en"])
        total += sum(taken.get(x, 0) for x in ids)
        parts.append(tree_html(tr, ko, (sp.get("icon") or {}).get("url"), taken))
    nav = "".join(f'<a class="{"on" if x["slug"] == c["slug"] else ""}" href="{urllib.parse.quote(talent_page_name(x["slug"]))}">'
                  f'{html.escape(x["name"])}</a>' for x in all_chars if has_talents(x))
    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(c["name"])} 특성</title>
<style>{css}{TAL_CSS}</style></head><body><main>
{tabs_html}
<header><h1>{html.escape(c["name"])} · 🌳 특성</h1><p>{c["level"]}레벨 {html.escape(c.get("race_ko", ""))} {html.escape(c["spec_ko"])} {html.escape(c["cls_ko"])} · 찍은 점수 <b class="g">{total}</b> · {updated} 기준</p>
<p class="links"><a href="{urllib.parse.quote(page_name(c["slug"]))}">🧰 아이템 보기</a></p></header>
<nav>{nav}</nav>
<div class="trees">{"".join(parts)}</div>
<div id="tip" class="ttip" hidden></div>
<p class="hint">칸에 마우스를 올리거나 누르면 설명이 나와요. 금색 테두리는 끝까지 찍은 특성, 초록 테두리는 일부 찍은 특성이에요.</p>
<script>{TAL_JS}</script>
<footer>찍은 특성: 와우 포에버 전투정보실 · 특성 배치: <a href="https://github.com/wowsims/forever">WoWSims 포에버</a>(MIT) · 이름·설명·아이콘: Blizzard Battle.net API</footer>
</main></body></html>"""


TAL_CSS = """
.g{color:var(--gold)}
.links{margin:6px 0 0}.links a{color:var(--gold);font-size:14px}
nav{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0}
nav a{padding:6px 12px;border:1px solid #333;border-radius:999px;text-decoration:none;font-size:14px}
.trees{display:flex;gap:16px;flex-wrap:wrap;justify-content:center;margin-top:10px}
.tree{background:linear-gradient(#262a35,#121318);border:1px solid #3a3d48;border-radius:10px;padding:12px 16px 18px}
.tree h3{display:flex;align-items:center;gap:8px;margin:0 0 12px;font-size:17px}
.tree h3 img{width:26px;height:26px;border-radius:5px}
.tree h3 b{margin-left:auto;color:var(--gold);font-size:20px}
.tree.zero h3{color:var(--dim)}
.grid{position:relative}
.grid svg{position:absolute;left:0;top:0;overflow:visible}
.grid path{fill:none;stroke:#555a66;stroke-width:4}
.grid path.on{stroke:var(--gold)}
.tal{position:absolute;width:46px;height:46px;border-radius:7px;border:2px solid #555;background:#000 center/cover;cursor:pointer;padding:0}
.tal.off{filter:grayscale(1) brightness(.45)}
.tal.part{border-color:var(--green);box-shadow:0 0 6px #1eff0080}
.tal.max{border-color:var(--gold);box-shadow:0 0 8px #ffd10099}
.tal .rk{position:absolute;right:-8px;bottom:-8px;background:#000;border:1px solid #555;border-radius:6px;font-size:11px;font-weight:bold;padding:0 4px;color:#bbb}
.tal.part .rk{color:var(--green);border-color:var(--green)}
.tal.max .rk{color:var(--gold);border-color:var(--gold)}
.ttip{position:fixed;z-index:9;max-width:300px;background:var(--box);border:1px solid var(--edge);border-radius:6px;padding:8px 10px;font-size:13px;pointer-events:none}
.ttip b{display:block;font-size:15px}.ttip .r{color:var(--dim)}.ttip .c{color:var(--gold);margin-top:4px}.ttip .x{color:var(--dim);margin-top:6px}
footer{margin-top:24px;color:var(--dim);font-size:12px}
@media (max-width:860px){.trees{gap:12px}}
"""

TAL_JS = """
const tip=document.getElementById('tip');
function showTip(b){const t=JSON.parse(b.dataset.t);
 tip.innerHTML='<b>'+t.n+'</b><div class="r">'+t.r+'</div>'+(t.c?'<div class="c">'+t.c+'</div>':'')+(t.x?'<div class="x">다음 점수: '+t.x+'</div>':'');
 tip.hidden=false;const r=b.getBoundingClientRect();let x=r.right+8,y=r.top;
 if(x+300>innerWidth)x=Math.max(8,r.left-308);if(y+tip.offsetHeight>innerHeight)y=innerHeight-tip.offsetHeight-8;
 tip.style.left=x+'px';tip.style.top=y+'px';}
document.querySelectorAll('.tal').forEach(b=>{b.addEventListener('mouseenter',()=>showTip(b));b.addEventListener('click',()=>showTip(b));
 b.addEventListener('mouseleave',()=>tip.hidden=true);});
"""
