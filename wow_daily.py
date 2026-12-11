"""매일 아침 와우 포에버(KR) 친구 캐릭터 정보를 디스코드에 올린다.

공식 전투정보실 캐릭터 페이지(robots.txt 허용 경로)를 하루 한 번 캐릭터당 1번만 읽고,
data/history/ 에 저장한 전날 기록과 비교해 오른 값을 보여 준다.

환경 변수
  DISCORD_WEBHOOK          디스코드 웹후크 주소 (GitHub Secrets). 채널이 여럿이면 한 줄에 하나씩
  BLIZZARD_CLIENT_ID/SECRET 있으면 아이템 레벨을 더한다 (선택)
  DRY_RUN=1                 디스코드에 올리지 않고 preview.json 만 만든다
  NO_HISTORY=1              data/history 에 기록하지 않는다 (한 시간마다 새로고침용)
"""
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
HIST = ROOT / "data" / "history"
ILVL_CACHE = ROOT / "data" / "item_levels.json"
KST = dt.timezone(dt.timedelta(hours=9))
UA = "wow-daily-personal/0.1 (+github.com/Enbywes/wow-daily)"
ARMORY = "https://worldofwarcraft.blizzard.com/ko-kr/forever/kr/armory/character/"

# 직업별 특성 트리 순서 (점수를 안 쓴 트리는 페이지에 없어서 0으로 채운다)
TREES = {
    "HUNTER": ["beast", "marks", "surv"],
    "WARLOCK": ["afflic", "demon", "destr"],
    "DRUID": ["balance", "feral", "resto"],
    "WARRIOR": ["arms", "fury", "prot"],
    "MAGE": ["arcane", "fire", "frost"],
    "PRIEST": ["discip", "holy", "shadow"],
    "ROGUE": ["assass", "combat|outlaw", "subtl"],
    "SHAMAN": ["elemen", "enhanc", "resto"],
    "PALADIN": ["holy", "prot", "retri"],
}
CLASS_COLOR = {
    "WARRIOR": 0xC69B6D, "PALADIN": 0xF48CBA, "HUNTER": 0xAAD372, "ROGUE": 0xFFF468,
    "PRIEST": 0xFFFFFF, "SHAMAN": 0x0070DD, "MAGE": 0x3FC7EB, "WARLOCK": 0x8788EE,
    "DRUID": 0xFF7C0A,
}
# (키, 표시 이름, 소수 자리)
STATS = [
    ("ATTACKPOWER", "전투력", 0), ("SPELLPOWER", "주문력", 0),
    ("HEALTH", "생명력", 0), ("MANA", "마나", 0),
    ("STRENGTH", "힘", 0), ("AGILITY", "민첩성", 0), ("INTELLECT", "지능", 0),
    ("STAMINA", "체력", 0), ("SPIRIT", "정신력", 0),
    ("CRITICALSTRIKE", "치명타", 2), ("ARMOR", "방어도", 0),
]


def http_get(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8")


def fetch_character(slug):
    html = http_get(ARMORY + urllib.parse.quote(slug))
    m = re.search(r'id="character-profile-mount-initial-state">\s*var characterProfileInitialState = ([\s\S]*?);?\s*</script>', html)
    if not m:
        raise RuntimeError("캐릭터 정보를 페이지에서 찾지 못함")
    c = json.loads(m.group(1))["character"]
    stats = {}
    for g in c.get("stats", {}).get("groups", []):
        for s in g.get("stats", []):
            v = (s.get("value") or {}).get("value")
            if isinstance(v, (int, float)):
                stats[s["enum"]] = v
    for s in c.get("stats", {}).get("overview", []):
        v = (s.get("value") or {}).get("value")
        if isinstance(v, (int, float)):
            stats.setdefault(s["enum"], v)
    cls = c["class"]["enum"]
    trees = TREES.get(cls)
    specs = c.get("specs", [])
    if trees:
        pts = [0, 0, 0]
        for sp in specs:
            key = (sp.get("id") or "") + " " + (sp.get("slug") or "")
            for i, pat in enumerate(trees):
                if re.search(pat, key):
                    pts[i] = sp.get("spentPoints", 0)
                    break
        points = "/".join(map(str, pts))
    else:
        points = "/".join(str(sp.get("spentPoints", 0)) for sp in specs)
    main_spec = max(specs, key=lambda s: s.get("spentPoints", 0))["name"] if specs else ""
    gear = c.get("gear") or {}
    return {
        "slug": slug,
        "name": f'{c.get("name", "")} {c.get("surname", "")}'.strip(),
        "level": c.get("level"),
        "race": c["race"]["name"], "class": c["class"]["name"], "class_enum": cls,
        "faction": c["faction"]["name"],
        "guild": (c.get("guild") or {}).get("name"),
        "spec_points": points, "main_spec": main_spec,
        "honor_kills": ((c.get("pvp") or {}).get("honorableKills") or {}).get("value", 0),
        "updated": (c.get("lastUpdatedTimestamp") or {}).get("iso8601"),
        "stats": stats,
        "gear_ids": [v["id"] for k, v in gear.items() if isinstance(v, dict) and v.get("id") and k not in ("shirt", "tabard")],
        "avatar": ((c.get("media") or {}).get("avatar") or c.get("avatar") or {}).get("url"),
        "render": (((c.get("render") or {}).get("foreground") or {}).get("url")
                   or ((c.get("media") or {}).get("main-raw") or {}).get("url")),
        "_gear": gear,  # 착용 장비 원본 (그림 카드용, 기록에는 남기지 않음)
        "bg": (((c.get("render") or {}).get("background") or {}).get("url")
               or ((c.get("render") or {}).get("staticFallback") or {}).get("url")),
    }


def item_levels(ids):
    """아이템 레벨: WoWSims 포에버 자료 → 없으면 블리자드 포에버 API. 다른 버전 자료는 쓰지 않는다."""
    cache = json.loads(ILVL_CACHE.read_text()) if ILVL_CACHE.exists() else {}
    if not cache.get("_forever_only"):
        cache = {"_forever_only": 1}  # 예전에 옛 와우 자료로 채운 값은 버린다
    ws_path = ROOT / "data" / "wowsims_items.json"
    ws = json.loads(ws_path.read_text(encoding="utf-8")) if ws_path.exists() else {}
    for i in ids:
        lv = (ws.get(str(i)) or {}).get("ilvl")
        if lv:
            cache[str(i)] = lv
    cid, sec = os.environ.get("BLIZZARD_CLIENT_ID"), os.environ.get("BLIZZARD_CLIENT_SECRET")
    need = [i for i in ids if str(i) not in cache]
    if need and cid and sec:
        try:
            import base64
            req = urllib.request.Request(
                "https://oauth.battle.net/token", data=b"grant_type=client_credentials",
                headers={"Authorization": "Basic " + base64.b64encode(f"{cid}:{sec}".encode()).decode(), "User-Agent": UA})
            token = json.loads(urllib.request.urlopen(req, timeout=30).read())["access_token"]
            for i in need:
                last = None
                for ns in ("static-forever-kr", "static-forever-us"):
                    region = ns.rsplit("-", 1)[1]
                    try:
                        j = json.loads(http_get(
                            f"https://{region}.api.blizzard.com/data/wow/item/{i}?namespace={ns}&locale=ko_KR",
                            {"Authorization": f"Bearer {token}"}))
                        if j.get("level"):
                            cache[str(i)] = j["level"]
                            break
                    except Exception as e:
                        last = e
                else:
                    print(f"item {i}: 못 찾음 ({last})", file=sys.stderr)
        except Exception as e:
            print(f"아이템 레벨 조회 실패: {e}", file=sys.stderr)
    try:
        ILVL_CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1))
    except Exception:
        pass
    return cache
    need = [i for i in ids if str(i) not in cache]
    if need:
        try:
            import base64
            req = urllib.request.Request(
                "https://oauth.battle.net/token", data=b"grant_type=client_credentials",
                headers={"Authorization": "Basic " + base64.b64encode(f"{cid}:{sec}".encode()).decode(), "User-Agent": UA})
            token = json.loads(urllib.request.urlopen(req, timeout=30).read())["access_token"]
            for i in need:
                # 와우 포에버 전용 아이템은 forever, 옛 아이템은 다른 이름표에 있을 수 있어 차례로 본다
                for ns in ("static-forever-kr", "static-classic-kr", "static-classic1x-kr", "static-kr",
                           "static-forever-us", "static-classic-us"):
                    region = ns.rsplit("-", 1)[1]
                    try:
                        j = json.loads(http_get(
                            f"https://{region}.api.blizzard.com/data/wow/item/{i}?namespace={ns}&locale=ko_KR",
                            {"Authorization": f"Bearer {token}"}))
                        if j.get("level"):
                            cache[str(i)] = j["level"]
                            print(f"item {i}: {j['level']} ({ns})", file=sys.stderr)
                            break
                    except Exception as e:
                        last = e
                else:
                    print(f"item {i}: 못 찾음 ({last})", file=sys.stderr)
            ILVL_CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1))
        except Exception as e:
            print(f"아이템 레벨 조회 실패: {e}", file=sys.stderr)
    return cache


def fmt(v, digits):
    return f"{v:,.{digits}f}" + ("%" if digits else "")


def delta_txt(now, before, digits=0):
    if before is None or now is None:
        return ""
    d = now - before
    if round(d, digits or 0) == 0:
        return ""
    return f" ({'+' if d > 0 else ''}{d:,.{digits}f}{'%p' if digits else ''})"


FONT_PATHS = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
]


def _font(size, bold=True):
    from PIL import ImageFont
    order = FONT_PATHS if bold else FONT_PATHS[1:] + FONT_PATHS[:1]
    for f in order:
        if os.path.exists(f):
            try:
                return ImageFont.truetype(f, size, index=1 if "CJK" in f else 0)  # index 1 = KR
            except Exception:
                continue
    return ImageFont.load_default()


def make_card_image(ch, prev, path):
    """공식 전투정보실처럼 종족 배경 + 캐릭터 전신 + 오른쪽에 정보 글을 그린 한 장."""
    from io import BytesIO
    from PIL import Image, ImageDraw, ImageFilter

    def load(url):
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        return Image.open(BytesIO(urllib.request.urlopen(req, timeout=30).read()))

    W, H = 1200, 720
    p = prev.get(ch["slug"]) or {}
    ps = p.get("stats") or {}
    try:
        bg = load(ch["bg"]).convert("RGB")
        r = max(W / bg.width, H / bg.height)
        bg = bg.resize((int(bg.width * r) + 1, int(bg.height * r) + 1), Image.LANCZOS)
        left, top = (bg.width - W) // 2, (bg.height - H) // 2
        bg = bg.crop((left, top, left + W, top + H)).convert("RGBA")
    except Exception:
        bg = Image.new("RGBA", (W, H), (30, 12, 10, 255))
    out = bg
    fg = load(ch["render"]).convert("RGBA")
    box = fg.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox()
    if box:
        fg = fg.crop(box)
    scale = min((H * 0.92) / fg.height, 560 / fg.width)
    fg = fg.resize((max(1, int(fg.width * scale)), int(fg.height * scale)), Image.LANCZOS)
    x, y = 300 - fg.width // 2, H - fg.height - 10
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shade.paste((0, 0, 0, 150), (x + 12, y + 14), fg.getchannel("A").filter(ImageFilter.GaussianBlur(18)))
    out = Image.alpha_composite(out, shade)
    out.alpha_composite(fg, (x, y))

    # 오른쪽 정보 판
    panel = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pd = ImageDraw.Draw(panel)
    for i in range(160):
        pd.rectangle([560 + i, 0, 561 + i, H], fill=(10, 6, 6, int(215 * i / 160)))
    pd.rectangle([720, 0, W, H], fill=(10, 6, 6, 215))
    out = Image.alpha_composite(out, panel)
    d = ImageDraw.Draw(out)
    color = CLASS_COLOR.get(ch["class_enum"], 0xCCCCCC)
    ccol = ((color >> 16) & 255, (color >> 8) & 255, color & 255)
    GOLD, WHITE, GREY, GREEN = (240, 200, 110), (240, 236, 228), (170, 160, 150), (110, 230, 120)
    X = 690
    d.text((X, 40), ch["name"], font=_font(54), fill=ccol, stroke_width=2, stroke_fill=(0, 0, 0))
    lv_d = (ch["level"] - p["level"]) if p.get("level") else 0
    ilvl = ch.get("avg_ilvl")
    d.text((X, 112), f'{ch["level"]}레벨', font=_font(44), fill=WHITE)
    lvx = X + d.textlength(f'{ch["level"]}레벨', font=_font(44)) + 20
    if lv_d > 0:
        t = f"▲ +{lv_d}업!"
        d.text((lvx, 118), t, font=_font(36), fill=GREEN)
        lvx += d.textlength(t, font=_font(36)) + 20
    if ilvl:
        il_d = ilvl - p["avg_ilvl"] if p.get("avg_ilvl") else 0
        t = f"템렙 {ilvl:.1f}"
        d.text((lvx, 120), t, font=_font(34), fill=GOLD)
        if round(il_d, 1):
            d.text((lvx + d.textlength(t, font=_font(34)) + 10, 124), f"+{il_d:.1f}" if il_d > 0 else f"{il_d:.1f}",
                   font=_font(26), fill=GREEN if il_d > 0 else (230, 100, 90))
    d.text((X, 172), f'{ch["race"]} {ch["class"]}', font=_font(30, False), fill=GREY)
    spec = f'특성 {ch["spec_points"]}' + (f' {ch["main_spec"]}' if ch["main_spec"] else "")
    d.text((X, 210), spec, font=_font(30, False), fill=GREY)
    yy = 250
    if ch["guild"]:
        d.text((X, yy), f'<{ch["guild"]}>', font=_font(30), fill=GOLD)
        yy += 40
    d.line([X, yy + 12, W - 40, yy + 12], fill=(120, 90, 40), width=2)
    yy += 30

    rows = []
    caster = (ch["stats"].get("SPELLPOWER") or 0) > (ch["stats"].get("ATTACKPOWER") or 0)
    keys = [("SPELLPOWER", "주문력"), ("ATTACKPOWER", "전투력")] if caster else [("ATTACKPOWER", "전투력"), ("SPELLPOWER", "주문력")]
    keys += [("CRITICALSTRIKE", "치명타"), ("HEALTH", "생명력"), ("MANA", "마나"), ("ARMOR", "방어도"),
             ("STRENGTH", "힘"), ("AGILITY", "민첩"), ("INTELLECT", "지능"), ("STAMINA", "체력"), ("SPIRIT", "정신")]
    for k, lab in keys:
        v = ch["stats"].get(k)
        if not v:
            continue
        dg = 2 if k == "CRITICALSTRIKE" else 0
        txt = f"{v:,.2f}%" if dg else f"{v:,.0f}"
        dv = (v - ps[k]) if k in ps else 0
        rows.append((lab, txt, dv, dg))
    fl, fv, fd = _font(26, False), _font(30), _font(24)
    colw = (W - 40 - X) // 2
    for n, (lab, txt, dv, dg) in enumerate(rows[:12]):
        cx = X + (n % 2) * colw
        cy = yy + (n // 2) * 62
        d.text((cx, cy), lab, font=fl, fill=GREY)
        d.text((cx + 110, cy - 3), txt, font=fv, fill=WHITE)
        if round(dv, dg or 0):
            tw = d.textlength(txt, font=fv)
            d.text((cx + 118 + tw, cy + 2), f"+{dv:,.{dg}f}" if dv > 0 else f"{dv:,.{dg}f}", font=fd,
                   fill=GREEN if dv > 0 else (230, 100, 90))
    if ch["updated"]:
        u = dt.datetime.fromisoformat(ch["updated"].replace("Z", "+00:00")).astimezone(KST)
        d.text((X, H - 46), f"전투정보실 갱신 {u.month}/{u.day} {u:%H:%M}", font=_font(22, False), fill=(130, 120, 110))
    out.convert("RGB").save(path, quality=90)


def previous_record(today):
    files = sorted(p for p in HIST.glob("*.json") if p.stem < today)
    return json.loads(files[-1].read_text(encoding="utf-8")) if files else {}


def build_embed(ch, prev, ilvl_cache):
    p = prev.get(ch["slug"]) or {}
    ps = p.get("stats") or {}
    first_day = not p
    lv_d = (ch["level"] - p["level"]) if p.get("level") else 0

    def val(key, digits=0):
        v = ch["stats"].get(key)
        if v is None:
            return "-"
        return f"**{fmt(v, digits)}**" + delta_txt(v, ps.get(key), digits)

    link = ARMORY + urllib.parse.quote(ch["slug"])
    gear_link = ""
    base = CONFIG.get("pages_url")
    if base and (ROOT / "site" / f'{ch["slug"]}.html').exists():
        gear_link = f'\n🧰 [내 아이템 보기]({base.rstrip("/")}/{urllib.parse.quote(ch["slug"] + ".html")})'
        if (ROOT / "forg" / f'{ch["slug"]}.html').exists():
            gear_link += f' · 🏆 [BiS 장비창 (ForG)]({base.rstrip("/")}/forg/{urllib.parse.quote(ch["slug"] + ".html")})'
    desc = f'### {ch["level"]}레벨' + (f"  🔥 +{lv_d}업! 피가 끓는다" if lv_d > 0 else "")
    desc += f'\n{ch["race"]} {ch["class"]} · 특성 {ch["spec_points"]}' + (f' ({ch["main_spec"]})' if ch["main_spec"] else "")
    if ch["guild"]:
        desc += f'\n🛡️ <{ch["guild"]}>'
    desc += f"\n🔗 [전투정보실에서 보기]({link})" + gear_link
    if not first_day and lv_d <= 0 and not any(
            delta_txt(ch["stats"].get(k), ps.get(k), d) for k, _, d in STATS):
        desc += "\n😤 오늘은 숨 고르는 날"

    fields = []
    ilvls = [ilvl_cache[str(i)] for i in ch["gear_ids"] if str(i) in ilvl_cache]
    if ilvls:
        avg = sum(ilvls) / len(ilvls)
        ch["avg_ilvl"] = round(avg, 2)
        d = delta_txt(avg, p.get("avg_ilvl"), 1).replace("%p", "")
        fields.append({"name": "🎒 평균 템렙", "value": f"**{avg:.1f}**{d}", "inline": True})
    caster = (ch["stats"].get("SPELLPOWER") or 0) > (ch["stats"].get("ATTACKPOWER") or 0)
    main = [("SPELLPOWER", "🔮 주문력"), ("ATTACKPOWER", "⚔️ 전투력")] if caster else [("ATTACKPOWER", "⚔️ 전투력"), ("SPELLPOWER", "🔮 주문력")]
    for key, label in main:
        if ch["stats"].get(key):
            fields.append({"name": label, "value": val(key), "inline": True})
    fields.append({"name": "🎯 치명타", "value": val("CRITICALSTRIKE", 2), "inline": True})
    fields.append({"name": "❤️ 생명력", "value": val("HEALTH"), "inline": True})
    if ch["stats"].get("MANA"):
        fields.append({"name": "💧 마나", "value": val("MANA"), "inline": True})
    fields.append({"name": "🛡️ 방어도", "value": val("ARMOR"), "inline": True})
    attrs = [("STRENGTH", "힘"), ("AGILITY", "민첩"), ("INTELLECT", "지능"), ("STAMINA", "체력"), ("SPIRIT", "정신")]
    parts = [f"{lab} {val(k)}" for k, lab in attrs if ch["stats"].get(k) is not None]
    fields.append({"name": "📜 능력치", "value": " · ".join(parts[:3]) + ("\n" + " · ".join(parts[3:]) if parts[3:] else "") or "-", "inline": False})
    if ch["honor_kills"]:
        fields.append({"name": "🩸 명예 킬", "value": f'**{ch["honor_kills"]:,}**' + delta_txt(ch["honor_kills"], p.get("honor_kills")), "inline": True})

    footer = ""
    if ch["updated"]:
        u = dt.datetime.fromisoformat(ch["updated"].replace("Z", "+00:00")).astimezone(KST)
        footer = f"전투정보실 갱신 {u.month}/{u.day} {u:%H:%M}"
    embed = {
        "title": ch["name"],
        "url": ARMORY + urllib.parse.quote(ch["slug"]),
        "color": CLASS_COLOR.get(ch["class_enum"], 0x888888),
        "description": desc,
        "fields": fields,
        "footer": {"text": footer},
    }
    if ch.get("avatar"):
        embed["thumbnail"] = {"url": ch["avatar"]}
    if ch.get("card_file"):
        # 그림 안에 정보가 다 들어 있으니 카드 글은 짧게
        embed["description"] = (f'**{ch["level"]}레벨**' + (f"  🔥 +{lv_d}업!" if lv_d > 0 else "")
                                + f"\n🔗 [전투정보실에서 보기]({link})" + gear_link)
        embed.pop("fields", None)
        embed.pop("footer", None)
        embed.pop("thumbnail", None)
        embed["image"] = {"url": f"attachment://{ch['card_file']}"}
    elif ch.get("render"):
        embed["image"] = {"url": ch["render"]}
    return embed, lv_d


def publish_cards(chars, cards_dir, now):
    """디스코드 /전투정보실 명령용: 오늘 카드 그림을 site/cards/ 에 두고 목록(index.json)을 만든다.
    GitHub Pages 로 함께 올라가고, Cloudflare Worker(worker/worker.js)가 이 목록을 읽어 답한다."""
    out = ROOT / "site" / "cards"
    try:
        out.mkdir(parents=True, exist_ok=True)
        items = []
        for ch in chars:
            i = CONFIG["characters"].index(ch["slug"]) if ch["slug"] in CONFIG["characters"] else len(items)
            card = None
            if ch.get("card_file") and (cards_dir / ch["card_file"]).exists():
                card = f"cards/c{i}.jpg"
                (ROOT / "site" / card).write_bytes((cards_dir / ch["card_file"]).read_bytes())
            gear = f'{ch["slug"]}.html' if (ROOT / "site" / f'{ch["slug"]}.html').exists() else None
            items.append({"slug": ch["slug"], "name": ch["name"], "level": ch["level"],
                          "class_enum": ch.get("class_enum"), "card": card, "gear": gear,
                          "armory": ARMORY + urllib.parse.quote(ch["slug"])})
        # Worker 가 전투정보실을 바로 읽을 때 평균 템렙을 계산하도록 와우 포에버 아이템 레벨 표를 함께 둔다
        ilvl = {k: v for k, v in (json.loads(ILVL_CACHE.read_text()) if ILVL_CACHE.exists() else {}).items() if not k.startswith("_")}
        ws_path = ROOT / "data" / "wowsims_items.json"
        if ws_path.exists():
            ilvl.update({k: v["ilvl"] for k, v in json.loads(ws_path.read_text(encoding="utf-8")).items() if v.get("ilvl")})
        (out / "ilvl.json").write_text(json.dumps(ilvl, separators=(",", ":")), encoding="utf-8")
        (out / "index.json").write_text(json.dumps(
            {"date": now.strftime("%Y-%m-%d"), "time": now.strftime("%H:%M"), "characters": items},
            ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception as e:
        print(f"명령용 카드 저장 실패: {e}", file=sys.stderr)


def main():
    now = dt.datetime.now(KST)
    today = now.strftime("%Y-%m-%d")
    prev = previous_record(today)
    chars, failed = [], []
    for i, slug in enumerate(CONFIG["characters"]):
        if i:
            time.sleep(2)
        try:
            chars.append(fetch_character(slug))
        except Exception as e:
            print(f"{slug}: {e}", file=sys.stderr)
            failed.append(slug.replace("-", " "))
    cache = item_levels([g for c in chars for g in c["gear_ids"]])
    for ch in chars:
        lv = [cache[str(i)] for i in ch["gear_ids"] if str(i) in cache]
        if lv:
            ch["avg_ilvl"] = round(sum(lv) / len(lv), 2)
    cards_dir = ROOT / "cards"
    cards_dir.mkdir(exist_ok=True)
    for n, ch in enumerate(chars):
        if ch.get("render"):
            try:
                name = f"card{n}.jpg"
                make_card_image(ch, prev, cards_dir / name)
                ch["card_file"] = name
            except Exception as e:
                print(f"카드 그림 실패 {ch['slug']}: {e}", file=sys.stderr)
    publish_cards(chars, cards_dir, now)
    embeds, best = [], None
    for ch in chars:
        e, lv_d = build_embed(ch, prev, cache)
        embeds.append(e)
        if lv_d > 0 and (best is None or lv_d > best[1]):
            best = (ch["name"], lv_d)
    days = "월화수목금토일"[now.weekday()]
    content = f"⚔️ **호드를 위하여! {now.month}월 {now.day}일({days}) 아침 전투 보고**"
    if best:
        content += f"\n🏆 오늘의 용사: **{best[0]}** (+{best[1]}레벨)"
    if failed:
        content += f"\n⚠️ 정찰 실패: {', '.join(failed)}"
    payload = {"username": CONFIG.get("bot_name", "전투정보실 BOT"), "content": content, "embeds": embeds[:10]}

    HIST.mkdir(parents=True, exist_ok=True)
    record = dict(prev) if prev else {}
    record.update({c["slug"]: {k: v for k, v in c.items() if k != "card_file" and not k.startswith("_")} for c in chars})
    if os.environ.get("NO_HISTORY") != "1":  # 한 시간마다 하는 새로고침은 기록을 남기지 않음
        (HIST / f"{today}.json").write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")

    if os.environ.get("DRY_RUN") == "1" or not os.environ.get("DISCORD_WEBHOOK"):
        (ROOT / "preview.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps(payload, ensure_ascii=False, indent=1))
        return
    # 카드 그림을 첨부 파일로 함께 올린다 (multipart)
    boundary = "----wowdaily" + str(int(time.time()))
    parts = [(f'--{boundary}\r\nContent-Disposition: form-data; name="payload_json"\r\n'
              f'Content-Type: application/json\r\n\r\n').encode() + json.dumps(payload).encode() + b"\r\n"]
    for i, ch in enumerate(c for c in chars if c.get("card_file")):
        data = (cards_dir / ch["card_file"]).read_bytes()
        parts.append((f'--{boundary}\r\nContent-Disposition: form-data; name="files[{i}]"; filename="{ch["card_file"]}"\r\n'
                      f'Content-Type: image/jpeg\r\n\r\n').encode() + data + b"\r\n")
    body = b"".join(parts) + f"--{boundary}--\r\n".encode()
    # 웹후크 주소를 줄바꿈(또는 쉼표)으로 여러 개 넣으면 채널마다 올린다
    hooks = [h.strip() for h in os.environ["DISCORD_WEBHOOK"].replace(",", "\n").split("\n") if h.strip()]
    ok = 0
    for n, hook in enumerate(hooks, 1):
        req = urllib.request.Request(
            hook, data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}", "User-Agent": UA}, method="POST")
        try:
            urllib.request.urlopen(req, timeout=60)
            ok += 1
        except Exception as e:  # 한 채널이 실패해도 나머지는 올린다 (주소는 로그에 남기지 않음)
            print(f"channel {n} failed:", type(e).__name__, getattr(e, "code", ""))
    print("posted", len(embeds), "characters to", ok, "of", len(hooks), "channels")
    if not ok:
        sys.exit(1)
    if not chars:
        sys.exit(1)


if __name__ == "__main__":
    main()
