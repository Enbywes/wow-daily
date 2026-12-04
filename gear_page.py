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


def char_page(c, all_chars, updated):
    out = []
    for a in c["advice"]:
        cur_ids = {h["id"] for h in a["have"]}
        rows = [dict(h, cur=True) for h in a["have"]] + [dict(p, cur=False) for p in a["picks"]]
        rows.sort(key=lambda r: -r["score"])
        top = rows[:3]
        better = [p for p in a["picks"] if p["score"] > a["now"]["score"]]
        badge = '<span class="badge up">더 좋은 게 있어요</span>' if better and not top[0]["cur"] else '<span class="badge">지금 것이 좋아요</span>'
        now = " · ".join(html.escape(h["name"]) for h in a["have"])
        cards = []
        for i, r in enumerate(top, 1):
            label = f'{i}위' + (' <span class="cur">(지금 낀 것)</span>' if r["cur"] else "")
            body = tip_html(r["pv"], r.get("icon"), r.get("level"), r["url"])
            src = "" if r["cur"] else where_html(r)
            cards.append(f'<div class="card"><div class="rank">{label}</div>{body}{src}</div>')
        if not top:
            cards.append('<div class="empty">비교할 후보가 없어요.</div>')
        out.append(f'<section><h2>{html.escape(a["slot"])} {badge}</h2><p class="now">지금: {now}</p>'
                   f'<div class="grid">{"".join(cards)}</div></section>')
    nav = "".join(f'<a class="{"on" if x["slug"] == c["slug"] else ""}" href="{urllib.parse.quote(page_name(x["slug"]))}">'
                  f'{html.escape(x["name"])}</a>' for x in all_chars)
    title = f'{c["name"]} 아이템'
    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title>
<style>{CSS}</style></head><body><main>
<header><h1>{html.escape(c["name"])}</h1><p>{c["level"]}레벨 {html.escape(c["spec_ko"])} {html.escape(c["cls_ko"])} · {updated} 기준</p></header>
<nav><a href="index.html">전체</a>{nav}</nav>
{"".join(out)}
{FOOT}
</main></body></html>"""


FOOT = """<footer>순위는 직업·특성별 능력치 가중치로 매긴 어림값이에요(제작·무작위 능력치 아이템은 빠질 수 있어요).
아이템 정보: Blizzard Battle.net API · 구하는 곳: <a href="https://github.com/Questie/QuestieDB">QuestieDB</a> 포에버 자료(GPLv3) ·
아이템 링크: Wowhead</footer>"""


def write_site(result):
    os.makedirs(SITE, exist_ok=True)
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
<div class="cards" style="margin-top:14px">{links}</div>{FOOT}</main></body></html>""")
    with open(os.path.join(SITE, ".nojekyll"), "w") as f:
        f.write("")
