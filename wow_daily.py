"""매일 아침 와우 포에버(KR) 친구 캐릭터 정보를 디스코드에 올린다.

공식 전투정보실 캐릭터 페이지(robots.txt 허용 경로)를 하루 한 번 캐릭터당 1번만 읽고,
data/history/ 에 저장한 전날 기록과 비교해 오른 값을 보여 준다.

환경 변수
  DISCORD_WEBHOOK          디스코드 웹후크 주소 (GitHub Secrets)
  BLIZZARD_CLIENT_ID/SECRET 있으면 아이템 레벨을 더한다 (선택)
  DRY_RUN=1                 디스코드에 올리지 않고 preview.json 만 만든다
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
        "gear_ids": [v["id"] for v in gear.values() if isinstance(v, dict) and v.get("id")],
        "avatar": ((c.get("media") or {}).get("avatar") or c.get("avatar") or {}).get("url"),
        "render": (((c.get("render") or {}).get("foreground") or {}).get("url")
                   or ((c.get("media") or {}).get("main-raw") or {}).get("url")),
    }


def item_levels(ids):
    """API 키가 있으면 아이템 레벨을 구한다. 한 번 구한 값은 저장해 둔다."""
    cid, sec = os.environ.get("BLIZZARD_CLIENT_ID"), os.environ.get("BLIZZARD_CLIENT_SECRET")
    if not cid or not sec:
        return {}
    cache = json.loads(ILVL_CACHE.read_text()) if ILVL_CACHE.exists() else {}
    need = [i for i in ids if str(i) not in cache]
    if need:
        try:
            import base64
            req = urllib.request.Request(
                "https://oauth.battle.net/token", data=b"grant_type=client_credentials",
                headers={"Authorization": "Basic " + base64.b64encode(f"{cid}:{sec}".encode()).decode(), "User-Agent": UA})
            token = json.loads(urllib.request.urlopen(req, timeout=30).read())["access_token"]
            for i in need:
                try:
                    j = json.loads(http_get(
                        f"https://kr.api.blizzard.com/data/wow/item/{i}?namespace=static-forever-kr&locale=ko_KR",
                        {"Authorization": f"Bearer {token}"}))
                    if j.get("level"):
                        cache[str(i)] = j["level"]
                except Exception as e:  # 일부 아이템은 404가 난다는 보고가 있음
                    print(f"item {i}: {e}", file=sys.stderr)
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

    desc = f'### {ch["level"]}레벨' + (f"  🔥 +{lv_d}업! 피가 끓는다" if lv_d > 0 else "")
    desc += f'\n{ch["race"]} {ch["class"]} · 특성 {ch["spec_points"]}' + (f' ({ch["main_spec"]})' if ch["main_spec"] else "")
    if ch["guild"]:
        desc += f'\n🛡️ <{ch["guild"]}>'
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
    if ch.get("render") and CONFIG.get("show_full_render", True):
        embed["image"] = {"url": ch["render"]}
    return embed, lv_d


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
    record.update({c["slug"]: c for c in chars})
    (HIST / f"{today}.json").write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")

    if os.environ.get("DRY_RUN") == "1" or not os.environ.get("DISCORD_WEBHOOK"):
        (ROOT / "preview.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps(payload, ensure_ascii=False, indent=1))
        return
    req = urllib.request.Request(
        os.environ["DISCORD_WEBHOOK"], data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "User-Agent": UA}, method="POST")
    urllib.request.urlopen(req, timeout=30)
    print("posted", len(embeds), "characters")
    if not chars:
        sys.exit(1)


if __name__ == "__main__":
    main()
