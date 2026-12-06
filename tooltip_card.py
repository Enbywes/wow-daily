"""아이템 툴팁 그림 (블리자드 API·전투정보실 자료로 직접 그림)."""
import io
import urllib.request

from PIL import Image, ImageDraw

from wow_daily import UA, _font

QUALITY = {"POOR": (157, 157, 157), "COMMON": (255, 255, 255), "UNCOMMON": (30, 255, 0), "RARE": (0, 112, 221),
           "EPIC": (163, 53, 238), "LEGENDARY": (255, 128, 0)}
WHITE, GOLD, GREEN, GREY = (255, 255, 255), (255, 209, 0), (30, 255, 0), (170, 170, 170)
BOX_BG, BOX_EDGE = (4, 6, 22), (120, 120, 130)
W = 430  # 툴팁 상자 너비


def _icon(url, size=56):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        im = Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=20).read())).convert("RGB")
        return im.resize((size, size))
    except Exception:
        return None


def _wrap(draw, text, font, width):
    lines, cur = [], ""
    for ch in text:
        if draw.textlength(cur + ch, font=font) > width and cur:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines


def tooltip_lines(p, level=None):
    """preview_item(또는 전투정보실 장비) → [(글, 색, 오른쪽 글)]"""
    out = [(p.get("name", ""), QUALITY.get((p.get("quality") or {}).get("type"), WHITE), None)]
    if level:
        out.append((f"아이템 레벨 {level}", GOLD, None))
    if p.get("binding"):
        out.append((p["binding"]["name"], WHITE, None))
    if p.get("unique_equipped"):
        out.append((p["unique_equipped"] if isinstance(p["unique_equipped"], str) else "고유 장착", WHITE, None))
    inv = (p.get("inventory_type") or {}).get("name", "")
    sub = (p.get("item_subclass") or {}).get("name", "")
    if inv:
        out.append((inv, WHITE, "" if sub == "기타" else sub))
    wp = p.get("weapon") or {}
    if wp:
        out.append((((wp.get("damage") or {}).get("display_string") or ""), WHITE,
                    (wp.get("attack_speed") or {}).get("display_string")))
        if (wp.get("dps") or {}).get("display_string"):
            out.append((wp["dps"]["display_string"], WHITE, None))
    arm = p.get("armor") or {}
    if arm.get("display") or arm.get("value"):
        out.append(((arm.get("display") or {}).get("display_string") or f'방어도 {arm["value"]}', WHITE, None))
    for s in p.get("stats") or []:
        d = (s.get("display") or {}).get("display_string")
        if d:
            out.append((d, GREEN if s.get("is_equip_bonus") else WHITE, None))
    for en in p.get("enchantments") or []:
        if en.get("display_string"):
            d = en["display_string"]
            out.append((d if d.startswith("마법부여") else f"마법부여: {d}", GREEN, None))
    if (p.get("durability") or {}).get("display_string"):
        out.append((p["durability"]["display_string"], WHITE, None))
    req = p.get("requirements") or {}
    if (req.get("level") or {}).get("display_string"):
        out.append((req["level"]["display_string"].replace("최소 ", ""), WHITE, None))
    if (req.get("reputation") or {}).get("display_string"):
        out.append((req["reputation"]["display_string"], WHITE, None))
    for sp in p.get("spells") or []:
        if sp.get("description"):
            out.append((sp["description"], GREEN, None))
    sp = (p.get("sell_price") or {}).get("display_strings")
    if sp:
        money = " ".join(f"{v}{u}" for v, u in ((sp.get("gold"), "골"), (sp.get("silver"), "실"), (sp.get("copper"), "동"))
                         if v and v != "0")
        out.append((f'{sp.get("header", "판매 가격:")} {money}', WHITE, None))
    return out


def draw_tooltip(p, icon_url=None, level=None, header=None, footer=None):
    """툴팁 한 장. header: 위 작은 글(예: '손 1위'), footer: 아래 작은 글(구하는 곳)."""
    f_name, f_txt, f_small = _font(22), _font(18, False), _font(17)
    scratch = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    rows = []
    for text, color, right in tooltip_lines(p, level):
        font = f_name if not rows else f_txt
        for k, ln in enumerate(_wrap(scratch, text, font, W - 24 - (90 if right else 0))):
            rows.append((ln, color, right if k == 0 else None, font))
    lh = 25
    head_h = 30 if header else 0
    foot = _wrap(scratch, footer, f_small, W + 66 - 10) if footer else []
    box_h = 14 + lh * len(rows) + 10
    H = head_h + max(box_h, 62) + (8 + 23 * len(foot) if foot else 0) + 4
    im = Image.new("RGB", (W + 72, H), (24, 25, 30))
    d = ImageDraw.Draw(im)
    y0 = 0
    if header:
        d.text((0, 2), header, font=f_small, fill=GOLD)
        y0 = head_h
    ic = _icon(icon_url) if icon_url else None
    d.rounded_rectangle([0, y0, 60, y0 + 60], 6, fill=(0, 0, 0), outline=BOX_EDGE)
    if ic:
        im.paste(ic, (2, y0 + 2))
    bx = 66
    d.rounded_rectangle([bx, y0, bx + W, y0 + box_h], 4, fill=BOX_BG, outline=BOX_EDGE)
    y = y0 + 8
    for ln, color, right, font in rows:
        d.text((bx + 12, y), ln, font=font, fill=color)
        if right:
            d.text((bx + W - 12 - d.textlength(right, font=font), y), right, font=font, fill=color)
        y += lh
    y = y0 + max(box_h, 62) + 8
    for ln in foot:
        d.text((bx, y), ln, font=f_small, fill=GREY)
        y += 23
    return im


def grid(tiles, cols=2, gap=24, pad=20, title=None):
    w = max(t.width for t in tiles)
    rows = [tiles[i:i + cols] for i in range(0, len(tiles), cols)]
    th = 44 if title else 0
    H = pad * 2 + th + sum(max(t.height for t in r) for r in rows) + gap * (len(rows) - 1)
    im = Image.new("RGB", (pad * 2 + w * cols + gap * (cols - 1), H), (24, 25, 30))
    d = ImageDraw.Draw(im)
    if title:
        d.text((pad, pad), title, font=_font(26), fill=WHITE)
    y = pad + th
    for r in rows:
        for k, t in enumerate(r):
            im.paste(t, (pad + k * (w + gap), y))
        y += max(t.height for t in r) + gap
    return im
