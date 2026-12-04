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


def where_html(p):
    w = p.get("where") or "자료 없음 (제작이나 필드 드롭일 수 있어요)"
    return f'<div class="src">구하는 곳: {html.escape(w)} · <a href="{html.escape(p["url"])}" target="_blank" rel="noopener">Wowhead</a></div>'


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
.hint{font-size:12px;color:var(--dim)}
"""

JS = """
const D=JSON.parse(document.getElementById('d').textContent);
let cur=null;
function show(k){cur=k;document.querySelectorAll('.slot').forEach(b=>b.classList.toggle('on',b.dataset.k===k));
 const s=D[k];const el=document.getElementById('cmp');const p=s.picks;
 let r='<h2>'+s.label+'</h2>';
 if(p.length){r+='<div class="ranks">'+p.map((x,i)=>'<button data-i="'+i+'" onmouseenter="pick('+i+')" onclick="pick('+i+')"><b>'+(i+1)+'위</b><span style="color:'+x.qc+'">'+x.name+'</span>'+(x.better?' <span class="better">▲ 더 좋아요</span>':'')+'</button>').join('')+'</div>';}
 else r+='<p class="hint">비교할 후보가 없어요.</p>';
 r+='<div class="pair"><div><p class="lab">지금 낀 것</p>'+(s.cur?s.cur.html:'<p class="hint">비어 있어요</p>')+'</div><div id="pp"></div></div>';
 el.innerHTML=r; if(p.length) pick(0);
 if(window.innerWidth<=860 && show.ready) el.scrollIntoView({behavior:'smooth'});
}
function pick(i){const x=D[cur].picks[i];
 document.querySelectorAll('.ranks button').forEach(b=>b.classList.toggle('on',+b.dataset.i===i));
 document.getElementById('pp').innerHTML='<p class="lab">'+(i+1)+'위 추천</p>'+x.html+'<div class="src">구하는 곳: '+x.where+' · <a href="'+x.url+'" target="_blank" rel="noopener">Wowhead</a></div>';}
const first=document.querySelector('.slot .up');
show(first?first.parentNode.dataset.k:document.querySelector('.slot').dataset.k); show.ready=1;
"""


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
        for p in (a["picks"] if a else [])[:3]:
            picks.append({"name": html.escape(p["name"]), "qc": QCSS.get(p.get("q"), "#fff"),
                          "html": tip_html(p["pv"], p.get("icon"), p.get("level"), p["url"]),
                          "where": html.escape(p.get("where") or "자료 없음 (제작이나 필드 드롭일 수 있어요)"),
                          "url": html.escape(p["url"]), "better": p["score"] > h["score"]})
        q = ((h["pv"].get("quality") or {}).get("type"))
        data[gk] = {"label": f'{label} · {html.escape(h["name"])}',
                    "cur": {"html": tip_html(h["pv"], h.get("icon"), None, h["url"])}, "picks": picks}
        up = '<span class="up">▲</span>' if any(x["better"] for x in picks) else ""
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
<style>{CSS}{DOLL_CSS}</style></head><body><main>
<header><h1>{html.escape(c["name"])}</h1><p>{c["level"]}레벨 {html.escape(c.get("race_ko", ""))} {html.escape(c["spec_ko"])} {html.escape(c["cls_ko"])} · {updated} 기준</p></header>
<div class="wrap"><div><div class="doll"{bgstyle}><div class="col">{left}</div><div class="fig">{fig}</div><div class="col">{right}</div></div>
<div class="bottom">{bottom}</div><p class="hint">▲ 표시는 더 좋은 아이템이 있는 부위예요. 부위를 누르면 오른쪽(휴대폰은 아래)에서 비교해요.</p></div>
<div id="cmp" class="cmp"></div></div>
<script type="application/json" id="d">{blob}</script><script>{JS}</script>
{FOOT}
</main></body></html>"""


FOOT = """<footer>순위는 직업·특성별 능력치 가중치로 매긴 어림값이에요(제작·무작위 능력치 아이템은 빠질 수 있어요).
아이템 정보: Blizzard Battle.net API · 구하는 곳: <a href="https://github.com/Questie/QuestieDB">QuestieDB</a> 포에버 자료(GPLv3) ·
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
    for c in result:
        with open(os.path.join(SITE, page_name(c["slug"])), "w", encoding="utf-8") as f:
            f.write(char_page(c, result, updated))
    links = "".join(f'<a href="{urllib.parse.quote(page_name(c["slug"]))}"><b>{html.escape(c["name"])}</b><br>'
                    f'<span class="src">{c["level"]}레벨 {html.escape(c["spec_ko"])} {html.escape(c["cls_ko"])} · '
                    f'바꿀 만한 부위 {sum(1 for a in c["advice"] if any(p["score"] > a["now"]["score"] for p in a["picks"]))}곳</span></a>'
                    for c in result)
    with open(os.path.join(SITE, "index.html"), "w", encoding="utf-8") as f:
        f.write(f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>호드 전령 아이템 보기</title>
<style>{CSS}</style></head><body><main><header><h1>⚔️ 호드 전령 · 내 아이템 보기</h1><p>{updated} 기준</p></header>
<div class="cards" style="margin-top:14px">{links}</div>
<h2 style="margin-top:22px">🗺️ 지역 가이드</h2><div class="cards" style="margin-top:10px">{guide_links()}</div>{FOOT}</main></body></html>""")
    with open(os.path.join(SITE, ".nojekyll"), "w") as f:
        f.write("")
