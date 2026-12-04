import re
S='/tmp/claude-0/-home-user/60b2ca17-03fe-5ef6-b26e-be450a618476/scratchpad/'
t=open(S+'v2_template.html',encoding='utf-8').read()
t=re.sub(r';--base:url\(__BASEL__\)\}','}',t)
t=t.replace("@media(prefers-color-scheme:dark){:root:not([data-theme=light]){--base:url(__BASED__)}}\n","")
t=t.replace(":root[data-theme=light]{color-scheme:light;--base:url(__BASEL__)}",":root[data-theme=light]{color-scheme:light}").replace(":root[data-theme=dark]{color-scheme:dark;--base:url(__BASED__)}",":root[data-theme=dark]{color-scheme:dark}")
t=t.replace(".fig{position:relative;height:min(74vh,760px);border-radius:10px;overflow:hidden;background:var(--base) center/100% 100% no-repeat}\n@media(max-width:899px){.fig{height:44vh}}",
 ".fig{position:relative;aspect-ratio:601/668;width:min(100%,calc(80vh*601/668));margin:0 auto;border-radius:10px;overflow:hidden;background:#2b2418}\n@media(max-width:899px){.fig{width:min(100%,calc(50vh*601/668))}}")
t=t.replace("자료: QuestieDB 와우 포에버 데이터(GPLv3)의 몹·물건 위치, 레벨, 퀘스트 주는 사람. 지도 땅 모양도 이 위치들로 그린 것이라 실제 게임 지도와 조금 달라요.","자료: 몹·물건 위치, 레벨, 퀘스트 주는 사람은 QuestieDB 와우 포에버 데이터(GPLv3). 지도 그림은 와우 포에버 게임 지도(© Blizzard Entertainment)를 이어 붙인 것이에요.")
t=t.replace('data-n="0" aria-pressed="true">시작</button>','data-n="0" aria-pressed="true">전체 보기</button>')
t=t.replace("const X0=8,Y0=0,VW=56,VH=96;","")
open(S+'v2_template.html','w',encoding='utf-8').write(t)
assert '__BASE' not in t and 'var(--base)' not in t, 'leftover'
o=t.replace("__SPOTS__",open(S+'q/spots.json').read()).replace("__MAP__",open(S+'map_uri.txt').read())
open(S+'stv_guide_v2.html','w',encoding='utf-8').write(o)
print('ok')
