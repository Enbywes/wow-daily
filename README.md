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

## 디스코드 `/전투정보실` 명령

아침을 기다리지 않고 디스코드에서 `/전투정보실`(캐릭터 고르기 가능)을 치면 오늘 아침 카드와 링크로 답한다.
`/가이드 듀로타`처럼 지역 이름(또는 레벨 숫자)을 치면 지역 가이드 링크와 "지도 열기" 버튼으로 답한다. 목록은 Pages 의 `guides/index.json`.

- 매일 실행이 카드 그림을 `site/cards/` 에 두고 GitHub Pages 로 함께 올림 (`cards/index.json`)
- 답하는 쪽: `worker/worker.js` 를 Cloudflare Workers(무료)에 붙여 넣음. 누가 명령을 칠 때만 깨어남
  - Cloudflare 변수: `DISCORD_PUBLIC_KEY` (디스코드 개발자 페이지의 PUBLIC KEY)
  - 디스코드 개발자 페이지 → General Information → Interactions Endpoint URL 에 Worker 주소
- 명령 등록: Actions 탭 → `디스코드 명령 등록` → Run workflow (Secrets `DISCORD_APP_ID`, `DISCORD_BOT_TOKEN` 필요)
