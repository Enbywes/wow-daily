# 지역 가이드 만드는 도구

가시덤불 골짜기 가이드(`guides/stranglethorn-horde.html`)를 만든 스크립트입니다. 다른 지역도 같은 방식으로 만들 수 있어요.

1. `load.py`: QuestieDB(github.com/Questie/QuestieDB)의 `data/Forever/*` 와 `l10n/Classic/*/koKR.lua`를 읽어 pickle로 저장 (pip install lupa 필요)
2. `stv.py`: 그 지역(zoneID 33) 호드 퀘스트 목록
3. `spots.py`: 퀘스트마다 몹·물건·목표 좌표 → spots.json
4. 지도 그림: github.com/Gethe/wow-ui-textures 의 `forever` 가지 `WorldMap/<지역>/` 타일 4x3을 이어 1002x668로 자르고, `align.py`로 구역 그림(오버레이) 자리를 맞춤
5. `build.py`: 템플릿에 spots.json과 지도 그림을 넣어 페이지 완성

경로는 만든 사람 작업 폴더 기준이라 다시 쓸 때 맞춰 고쳐야 해요.
