"""착용 장비 그림 카드: 아이템 능력치는 WoWSims 포에버 자료, 착용 효과·마법부여 설명은 전투정보실에서."""
import json
from pathlib import Path

from PIL import Image, ImageDraw

from gear_page import WNAME
from tooltip_card import QUALITY, _icon, _wrap
from wow_daily import _font

ROOT = Path(__file__).resolve().parent
SLOTS = [("head", "머리"), ("neck", "목"), ("shoulder", "어깨"), ("back", "등"), ("chest", "가슴"), ("wrist", "손목"),
         ("hand", "손"), ("waist", "허리"), ("leg", "다리"), ("foot", "발"), ("leftFinger", "반지"),
         ("rightFinger", "반지"), ("leftTrinket", "장신구"), ("rightTrinket", "장신구"), ("weapon", "주무기"),
         ("offhand", "보조"), ("ranged", "원거리")]
BG, ROW_BG, EDGE = (16, 12, 12), (28, 22, 22), (90, 70, 40)
WHITE, GREY, GREEN, GOLD = (236, 232, 224), (160, 150, 140), (30, 255, 0), (240, 200, 110)
_WS = None
RESIST = {"ARCANE_RESISTANCE": "비전 저항", "FIRE_RESISTANCE": "화염 저항", "FROST_RESISTANCE": "냉기 저항",
          "NATURE_RESISTANCE": "자연 저항", "SHADOW_RESISTANCE": "암흑 저항"}


def wowsims():
    global _WS
    if _WS is None:
        p = ROOT / "data" / "wowsims_items.json"
        _WS = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    return _WS


def stat_line(item_id, g):
    """WoWSims 포에버 자료로 능력치 한 줄. 자료에 없으면 전투정보실 값."""
    ws = wowsims().get(str(item_id))
    parts = []
    if ws:
        if ws.get("dmg"):
            lo, hi = ws["dmg"]
            parts.append(f"공격력 {lo:g}-{hi:g} · 속도 {ws['speed']:.2f}")
        elif ws.get("armor"):
            parts.append(f"방어도 {ws['armor']}")
        st = {k: v for k, v in (ws.get("stats") or {}).items() if v}
        res = [k for k in RESIST if k in st]
        if len(res) == 5 and len({st[k] for k in res}) == 1:  # 모든 저항
            parts.append(f"모든 저항 +{st[res[0]]:g}")
            st = {k: v for k, v in st.items() if k not in RESIST}
        parts += [f"{RESIST.get(k) or WNAME.get(k, k)} +{v:g}" for k, v in st.items()]
        return " · ".join(parts), ws.get("ilvl"), False
    wp = g.get("weapon") or {}
    if wp:
        parts.append(((wp.get("damage") or {}).get("display_string") or "") + " · " + ((wp.get("attack_speed") or {}).get("display_string") or ""))
    elif (g.get("armor") or {}).get("value"):
        parts.append(f'방어도 {g["armor"]["value"]}')
    parts += [s["display"]["display_string"] for s in g.get("stats") or [] if s.get("display")]
    return " · ".join(parts), None, True


def make_gear_image(ch, path):
    gear = ch.get("_gear") or {}
    W, pad, colw = 1200, 24, 564
    scratch = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    f_name, f_txt, f_small = _font(22), _font(18, False), _font(16, False)
    tiles = []
    for key, label in SLOTS:
        g = gear.get(key)
        if not g:
            continue
        stats, ilvl, from_armory = stat_line(g.get("id"), g)
        lines = [(t, WHITE, f_txt) for t in _wrap(scratch, stats, f_txt, colw - 86)] if stats else []
        for e in g.get("enchantments") or []:
            for t in _wrap(scratch, e.get("display_string", ""), f_txt, colw - 86):
                lines.append((t, GREEN, f_txt))
        for sp in g.get("spells") or []:
            desc = (sp.get("description") or "").strip()
            for t in _wrap(scratch, desc, f_txt, colw - 86):
                lines.append((t, GREEN, f_txt))
        media = g.get("media") or {}
        icon = next((a["value"] for a in (media.get("assets") or (media.get("content") or {}).get("assets") or []) if a.get("key") == "icon"), None)
        right = f"{label}" + (f" · 템렙 {ilvl}" if ilvl else "")
        tiles.append((g.get("name", ""), QUALITY.get((g.get("quality") or {}).get("type"), WHITE), right, lines, icon))
    # 두 줄로 나눠 그리기: 왼쪽 열을 먼저 채운다
    half = (len(tiles) + 1) // 2
    cols = [tiles[:half], tiles[half:]]
    hts = [[max(60, 38 + 23 * len(t[3])) + 10 for t in c] for c in cols]
    H = 96 + max(sum(h) for h in hts) + pad
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.text((pad, 22), f'{ch["name"]} 착용 장비', font=_font(34), fill=GOLD)
    sub = "능력치: WoWSims 포에버 자료 · 효과 설명: 공식 전투정보실"
    d.text((W - pad - d.textlength(sub, font=f_small), 36), sub, font=f_small, fill=GREY)
    for ci, col in enumerate(cols):
        x, y = pad + ci * (colw + 24), 80
        for (name, qc, right, lines, icon), h in zip(col, hts[ci]):
            d.rounded_rectangle([x, y, x + colw, y + h - 10], 6, fill=ROW_BG, outline=EDGE)
            ic = _icon(icon, 48) if icon else None
            if ic:
                im.paste(ic, (x + 8, y + 8))
            tx = x + 66
            d.text((tx, y + 6), name, font=f_name, fill=qc)
            d.text((x + colw - 10 - d.textlength(right, font=f_small), y + 10), right, font=f_small, fill=GREY)
            yy = y + 36
            for t, c, f in lines:
                d.text((tx, yy), t, font=f, fill=c)
                yy += 23
            y += h
    im.save(path, quality=90)
