# 지역 가이드 만드는 도구

가시덤불 골짜기 가이드(`guides/stranglethorn-horde.html`)를 만든 스크립트입니다. 다른 지역도 같은 방식으로 만들 수 있어요.

1. `load.py`: QuestieDB(github.com/Questie/QuestieDB)의 `data/Forever/*` 와 `l10n/Classic/*/koKR.lua`를 읽어 pickle로 저장 (pip install lupa 필요)
2. `stv.py`: 그 지역(zoneID 33) 호드 퀘스트 목록
3. `spots.py`: 퀘스트마다 몹·물건·목표 좌표 → spots.json
4. 지도 그림: github.com/Gethe/wow-ui-textures 의 `forever` 가지 `WorldMap/<지역>/` 타일 4x3을 이어 1002x668로 자르고, `align.py`로 구역 그림(오버레이) 자리를 맞춤
5. `build.py`: 템플릿에 spots.json과 지도 그림을 넣어 페이지 완성

경로는 만든 사람 작업 폴더 기준이라 다시 쓸 때 맞춰 고쳐야 해요.

## 여러 지역 한 번에 (2026-12, 호드 1~27 지역부터)

1. `gen.py <지역ID> <slug>`: 그 지역 호드 퀘스트를 `zone_<slug>.json`으로 (몹·물건 위치, 주는 사람·받는 사람, 목표 글)
2. `draft.py <slug> [최고레벨]`: 목표 위치가 가까운 퀘스트끼리 묶음 초안을 출력 (사람이 보고 묶음을 정함)
3. `zonemap.py <텍스처폴더> <타일이름> <slug>`: 지역 지도 타일을 이어 붙이고, 자리가 확실한 구역 그림만 얹음. 멀고어처럼 포에버에서 지도가 바뀐 곳은 `Mulgore_C60` 폴더를 씀
4. `zones/<slug>.py`: 사람이 정한 묶음(제목·레벨·팁·퀘스트 순서와 설명), 거점, 시작 안내
5. `zbuild.py <slug>`: `zone_template.html`에 넣어 `guides/<slug>-horde.html`을 만들고, `guides/index.json`에 넣을 한 줄을 만듦

`guides/index.json`은 첫 화면의 가이드 목록과 디스코드 봇 `/가이드`가 같이 읽어요.
