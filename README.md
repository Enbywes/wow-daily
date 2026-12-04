# wow-daily

와우 포에버(한국) 친구 캐릭터 정보를 매일 아침 디스코드 '일반' 채널에 올리는 개인용 봇.

- 출처: 블리자드 공식 전투정보실 캐릭터 페이지 (하루 한 번, 캐릭터당 1번만 읽음)
- 실행: GitHub Actions `아침 전투정보실` 워크플로, 매일 한국 시간 8시 무렵
- 캐릭터 목록: `config.json` 의 `characters` (띄어쓰기는 `-` 로)
- 기록: `data/history/날짜.json` — 전날과 비교해 오른 레벨·능력치를 보여 줌
- 비밀 값(저장소 Settings → Secrets → Actions):
  - `DISCORD_WEBHOOK` 디스코드 웹후크 주소
  - `BLIZZARD_CLIENT_ID`, `BLIZZARD_CLIENT_SECRET` (선택) 있으면 평균 아이템 레벨을 더함
- 손으로 돌리기: Actions 탭 → 아침 전투정보실 → Run workflow (dry_run 을 켜면 올리지 않음)
