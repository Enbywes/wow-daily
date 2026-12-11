# wow-daily

와우 포에버(한국) 친구 캐릭터 정보를 매일 아침 디스코드 '일반' 채널에 올리는 개인용 봇.

- 출처: 블리자드 공식 전투정보실 캐릭터 페이지 (아침 보고는 하루 한 번, 그 밖엔 누가 /전투정보실 을 부를 때만)
- 실행: GitHub Actions `아침 전투정보실` 워크플로, 매일 한국 시간 8시 무렵
- 캐릭터 목록: `config.json` 의 `characters` (띄어쓰기는 `-` 로)
- 기록: `data/history/날짜.json` — 전날과 비교해 오른 레벨·능력치를 보여 줌
- 비밀 값(저장소 Settings → Secrets → Actions):
  - `DISCORD_WEBHOOK` 디스코드 웹후크 주소
  - `BLIZZARD_CLIENT_ID`, `BLIZZARD_CLIENT_SECRET` (선택) 있으면 평균 아이템 레벨을 더함
- 손으로 돌리기: Actions 탭 → 아침 전투정보실 → Run workflow (dry_run 을 켜면 올리지 않음)

## 디스코드 `/전투정보실` 명령

아침을 기다리지 않고 디스코드에서 `/전투정보실`(캐릭터 고르기 가능)을 치면 그 자리에서 공식 전투정보실을 새로 읽어 레벨·템렙·능력치(오늘 아침 보고 대비)와 캐릭터 그림으로 답한다. 전투정보실을 못 읽으면 한 시간마다 만든 카드 그림으로 대신 답한다. 블리자드 쪽 정보 자체는 보통 게임에서 나간 뒤에 바뀐다.
`/가이드 듀로타`처럼 지역 이름(또는 레벨 숫자)을 치면 지역 가이드 링크와 "지도 열기" 버튼으로 답한다. 목록은 Pages 의 `guides/index.json`.

- 매일 실행이 카드 그림을 `site/cards/` 에 두고 GitHub Pages 로 함께 올림 (`cards/index.json`)
- 답하는 쪽: `worker/worker.js` (Cloudflare Workers 무료, Worker 이름 `horde-herald`). 누가 명령을 칠 때만 깨어남
  - Cloudflare 변수: `DISCORD_PUBLIC_KEY` (디스코드 개발자 페이지의 PUBLIC KEY, Cloudflare 화면에서 한 번 넣음)
  - 디스코드 개발자 페이지 → 일반 정보 → 인터랙션 엔드포인트 URL 에 Worker 주소
- 저절로 되는 것: main 에 봇 코드가 합쳐지면 Actions `디스코드 봇 올리기`가 Worker 배포와 명령 등록을 함
  - GitHub Secrets: `DISCORD_BOT_TOKEN`, `CLOUDFLARE_API_TOKEN` (Workers 편집 권한). 앱 ID는 `config.json` 의 `discord_app_id`
- main 에 무엇이든 합쳐지면 `아침 전투정보실`이 디스코드에 올리지 않는 시험 모드로 돌아 사이트를 다시 만듦
