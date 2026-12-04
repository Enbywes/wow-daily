# usage: python3 tools/zbuild.py <slug>   (reads tools/zones/<slug>.py, q/zone_<slug>.json, maps/<slug>.png)
import json, sys, io, base64, importlib.util, re, html
from PIL import Image
S='/tmp/claude-0/-home-user/60b2ca17-03fe-5ef6-b26e-be450a618476/scratchpad/'
OUT='/home/user/wow-daily/guides/'
slug=sys.argv[1]
spec=importlib.util.spec_from_file_location('z',S+f'tools/zones/{slug}.py'); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); Z=m.Z
D=json.load(open(S+f'q/zone_{slug}.json',encoding='utf-8'))
def short(t,n=64):
    t=re.sub(r'\s+',' ',t or '').strip()
    return t if len(t)<=n else t[:n].rstrip()+'…'
B=[];used=set()
for i,b in enumerate(Z['bundles']):
    qs=[]
    for e in b['q']:
        e=e if isinstance(e,(list,tuple)) else (e,)
        qid=e[0]; q=D.get(str(qid))
        assert q, f'{slug}: quest {qid} not in zone data'
        used.add(qid)
        desc=e[1] if len(e)>1 and e[1] else ((q['starter'][0]+' · ' if q['starter'] else '')+short(q['txt']))
        row=[qid,q['ko'] or q['en'],q['lvl'],desc]
        if len(e)>2 and e[2]: row.append(e[2])
        qs.append(row)
    nb={'n':i+1,'v':b['v'],'c':b['c'],'t':b['t'],'lv':b['lv'],'sub':b['sub'],'tip':b['tip'],'q':qs}
    if b.get('x'): nb['x']=1
    if b.get('pin'): nb['pin']=b['pin']
    B.append(nb)
missing=[q for q in D.values() if q['id'] not in used and q['id'] not in Z.get('skip',[]) and q['lvl']<=Z.get('maxlvl',60)]
if missing: print('NOT USED:',', '.join(f"{q['id']} {q['ko']}({q['lvl']})" for q in sorted(missing,key=lambda q:q['lvl'])))
sp={str(q):{'g':[{'k':g['k'],'t':g['t'],'p':g['p']} for g in D[str(q)]['g']],'s':D[str(q)]['s'],'e':D[str(q)]['e']} for q in used}
# crop from points
pts=[(p[0]*10.02,p[1]*6.68) for v in sp.values() for g in v['g'] for p in g['p']]+[(p[0]*10.02,p[1]*6.68) for v in sp.values() for p in v['s']+v['e']]+[(h[1]*10.02,h[2]*6.68) for h in Z['hubs']]
if 'crop' in Z: x0,y0,x1,y1=Z['crop']
else:
    xs=sorted(p[0] for p in pts); ys=sorted(p[1] for p in pts); k=max(1,len(xs)//200)
    x0,x1,y0,y1=xs[k]-60,xs[-k-1]+60,ys[k]-60,ys[-k-1]+60
    w,h=x1-x0,y1-y0
    if w/h>1.4: d=(w/1.4-h)/2; y0-=d; y1+=d
    if w/h<0.8: d=(h*0.8-w)/2; x0-=d; x1+=d
    x0,y0=max(0,x0),max(0,y0); x1,y1=min(1002,x1),min(668,y1)
x0,y0,x1,y1=map(round,(x0,y0,x1,y1)); W,H=x1-x0,y1-y0
im=Image.open(S+f'maps/{slug}.png').convert('RGB').crop((x0,y0,x1,y1))
sc=min(2,1400/max(W,H)); im=im.resize((round(W*sc),round(H*sc)),Image.LANCZOS)
buf=io.BytesIO(); im.save(buf,'WEBP',quality=78); uri='data:image/webp;base64,'+base64.b64encode(buf.getvalue()).decode()
zone={'name':Z['name'],'key':slug+'-horde-v1','crop':[x0,y0,W,H],'B':B,'VIS':Z['vis'],'HUB':Z['hubs'],'intro':Z['intro'],'tags':Z.get('tags',{}),'sp':sp}
t=open(S+'zone_template.html',encoding='utf-8').read()
facts=''.join(f'<div class="fact"><b>{a}</b><span>{b}</span></div>' for a,b in Z['facts'])
foot=''
if Z.get('links'): foot='<b>다른 지역으로 이어지는 퀘스트</b>\n <ul>'+''.join(f'<li>{l}</li>' for l in Z['links'])+'</ul>\n'
o=(t.replace('__TITLE__',Z['name']+' 동선').replace('__H1__',Z['name']+'<br>호드 퀘스트 동선').replace('__FACTS__',facts).replace('__FOOT__',foot)
   .replace('__AR__',f'{W}/{H}').replace('__HERO__',Z['hero']).replace('__ZONE__',json.dumps(zone,ensure_ascii=False,separators=(',',':'))).replace('__MAP__',uri))
assert '__' not in re.sub(r'__proto__','',o.replace(uri,'')) or print([m for m in re.findall(r'__[A-Z]+__',o)])
open(OUT+f'{slug}-horde.html','w',encoding='utf-8').write(o)
lv=[q[2] for b in B if not b.get('x') for q in b['q']]
print(slug,'bundles',len([b for b in B if not b.get('x')]),'quests',sum(len(b['q']) for b in B),'crop',[x0,y0,W,H],'kb',len(o)//1024,'lv',min(lv),max(lv))
json.dump({'id':slug+'-horde','name':Z['name'],'side':'호드','min':Z['range'][0],'max':Z['range'][1],'bundles':len([b for b in B if not b.get('x')]),'file':slug+'-horde.html'},open(S+f'maps/{slug}_index.json','w'),ensure_ascii=False)
