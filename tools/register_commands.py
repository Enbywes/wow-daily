"""디스코드에 /전투정보실, /가이드, /전문기술, /도움말 명령을 등록한다 (처음 한 번, 캐릭터가 바뀌면 다시).

GitHub Actions '디스코드 명령 등록' 워크플로가 돌린다.
환경 변수 (GitHub Secrets): DISCORD_BOT_TOKEN. 앱 ID는 config.json 의 discord_app_id (공개 값)
"""
import json
import os
import urllib.request
from pathlib import Path

CONFIG = json.loads((Path(__file__).resolve().parent.parent / "config.json").read_text(encoding="utf-8"))
app_id = (os.environ.get("DISCORD_APP_ID") or str(CONFIG.get("discord_app_id", ""))).strip()
token = (os.environ.get("DISCORD_BOT_TOKEN") or "").strip()
if not token or not app_id:
    print("DISCORD_BOT_TOKEN(GitHub Secrets)이 아직 없어서 명령 등록은 건너뜀")
    raise SystemExit(0)

choices = [{"name": s.replace("-", " "), "value": s} for s in CONFIG["characters"]][:25]
commands = [{
    "name": "전투정보실",
    "description": "친구들 캐릭터 카드와 '내 아이템 보기' 링크를 보여 줘요",
    "type": 1,
    "options": [{
        "type": 3, "name": "캐릭터", "description": "한 명만 보려면 고르세요 (비우면 모두)",
        "required": False, "choices": choices,
    }],
}, {
    "name": "가이드",
    "description": "지역 퀘스트 가이드 링크를 보여 줘요",
    "type": 1,
    "options": [{
        "type": 3, "name": "지역", "description": "지역 이름이나 레벨 (비우면 목록 전체)",
        "required": False, "autocomplete": True,
    }],
}, {
    "name": "전문기술",
    "description": "전문기술로 만들 좋은 아이템 페이지를 보여 줘요",
    "type": 1,
}, {
    "name": "도움말",
    "description": "호드 전령 명령어와 지역 가이드 목록을 보여 줘요",
    "type": 1,
}]
req = urllib.request.Request(
    f"https://discord.com/api/v10/applications/{app_id}/commands",
    data=json.dumps(commands).encode(), method="PUT",
    headers={"Authorization": f"Bot {token}", "Content-Type": "application/json",
             "User-Agent": "DiscordBot (https://github.com/Enbywes/wow-daily, 1.0)"})
with urllib.request.urlopen(req, timeout=30) as r:
    print("등록 완료:", [c["name"] for c in json.load(r)])
