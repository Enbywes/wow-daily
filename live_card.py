"""디스코드 /전투정보실 을 누르면 Worker 가 이 스크립트를 GitHub Actions 로 돌린다 ('전투정보실 그림 카드' 워크플로).

전투정보실을 새로 읽어 아침 보고와 같은 그림 카드를 만들고, Worker 가 먼저 올려 둔 글을 그림 카드로 바꾼다.
디스코드 상호작용 토큰은 15분 동안만 쓸 수 있고, 그 메시지 하나만 고칠 수 있다.

환경 변수
  DISCORD_APP_ID, DISCORD_INTERACTION_TOKEN  Worker 가 넘겨 줌
  CHARACTER                                  한 명만 (비우면 config.json 의 모두)
"""
import datetime as dt
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import wow_daily as w
from gear_card import make_gear_image

ROOT = Path(__file__).resolve().parent


def morning_record(today):
    """비교 기준: 오늘 아침 보고 기록 (없으면 가장 최근 기록)."""
    files = sorted(p for p in w.HIST.glob("*.json") if p.stem <= today)
    if not files:
        return {}, ""
    label = "오늘 아침" if files[-1].stem == today else f"{int(files[-1].stem[5:7])}/{int(files[-1].stem[8:])} 아침"
    return json.loads(files[-1].read_text(encoding="utf-8")), label


def main():
    now = dt.datetime.now(w.KST)
    want = (os.environ.get("CHARACTER") or "").strip()
    slugs = [s for s in w.CONFIG["characters"] if not want or s == want] or [want]
    prev, label = morning_record(now.strftime("%Y-%m-%d"))
    chars, failed = [], []
    for i, slug in enumerate(slugs):
        if i:
            time.sleep(1)
        try:
            chars.append(w.fetch_character(slug))
        except Exception as e:
            print(f"{slug}: {e}", file=sys.stderr)
            failed.append(slug.replace("-", " "))
    cache = w.item_levels([g for c in chars for g in c["gear_ids"]])
    cards = ROOT / "cards"
    cards.mkdir(exist_ok=True)
    for n, ch in enumerate(chars):
        lv = [cache[str(i)] for i in ch["gear_ids"] if str(i) in cache]
        if lv:
            ch["avg_ilvl"] = round(sum(lv) / len(lv), 2)
        if ch.get("render"):
            try:
                w.make_card_image(ch, prev, cards / f"card{n}.jpg")
                ch["card_file"] = f"card{n}.jpg"
            except Exception as e:
                print(f"카드 그림 실패 {ch['slug']}: {e}", file=sys.stderr)
        try:
            make_gear_image(ch, cards / f"gear{n}.jpg")
            ch["gear_file"] = f"gear{n}.jpg"
        except Exception as e:
            print(f"장비 그림 실패 {ch['slug']}: {e}", file=sys.stderr)
    embeds = []
    for ch in chars:
        e = w.build_embed(ch, prev, cache)[0]
        base = (w.CONFIG.get("pages_url") or "").rstrip("/")
        if base and "내 아이템 보기" not in e.get("description", ""):  # 이 실행은 사이트를 만들지 않아 링크를 직접 단다
            e["description"] += f'\n🧰 [내 아이템 보기]({base}/{urllib.parse.quote(ch["slug"] + ".html")})'
            if (w.ROOT / "forg" / f'{ch["slug"]}.html').exists():
                e["description"] += f' · 🏆 [BiS 장비창 (ForG)]({base}/forg/{urllib.parse.quote(ch["slug"] + ".html")})'
        embeds.append(e)
        if ch.get("gear_file"):  # 착용 장비 그림 (능력치 WoWSims 포에버, 효과 설명 전투정보실)
            embeds.append({"color": e["color"], "image": {"url": f"attachment://{ch['gear_file']}"}})
    content = f"📯 **호드 전령** 정찰 보고 · 방금 전투정보실에서 읽음 ({now:%H:%M})"
    if label:
        content += f"\n초록·빨간 숫자는 {label} 보고보다 바뀐 만큼이에요."
    if failed:
        content += f"\n⚠️ 못 읽음: {', '.join(failed)}"
    files = [c[k] for c in chars for k in ("card_file", "gear_file") if c.get(k)]
    payload = {"content": content, "embeds": embeds[:10], "components": [],
               "attachments": [{"id": i, "filename": f} for i, f in enumerate(files)]}

    app, token = os.environ.get("DISCORD_APP_ID", "").strip(), os.environ.get("DISCORD_INTERACTION_TOKEN", "").strip()
    if not app or not token:
        (ROOT / "preview.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps(payload, ensure_ascii=False, indent=1))
        return
    boundary = "----wowlive" + str(int(time.time()))
    parts = [(f'--{boundary}\r\nContent-Disposition: form-data; name="payload_json"\r\n'
              f'Content-Type: application/json\r\n\r\n').encode() + json.dumps(payload).encode() + b"\r\n"]
    for i, f in enumerate(files):
        parts.append((f'--{boundary}\r\nContent-Disposition: form-data; name="files[{i}]"; filename="{f}"\r\n'
                      f'Content-Type: image/jpeg\r\n\r\n').encode() + (cards / f).read_bytes() + b"\r\n")
    body = b"".join(parts) + f"--{boundary}--\r\n".encode()
    req = urllib.request.Request(
        f"https://discord.com/api/v10/webhooks/{app}/{token}/messages/@original", data=body, method="PATCH",
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}", "User-Agent": w.UA})
    try:
        urllib.request.urlopen(req, timeout=60)
        print("그림 카드로 바꿈:", len(files), "장")
    except Exception as e:  # 토큰은 로그에 남기지 않음
        print("디스코드 글 고치기 실패:", type(e).__name__, getattr(e, "code", ""))
        sys.exit(1)


if __name__ == "__main__":
    main()
