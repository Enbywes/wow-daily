# usage: python3 zonemap.py <TexDir> <basePrefix> <slug>
import numpy as np, glob, json, re, sys, os
from PIL import Image, ImageFilter, ImageDraw
D,P,slug=sys.argv[1],sys.argv[2],sys.argv[3]
T='tex/WorldMap/'+D+'/'
base=Image.new('RGBA',(1024,768))
for i in range(12):
    base.paste(Image.open(T+f'{P}{i+1}.PNG').convert('RGBA'),((i%4)*256,(i//4)*256))
base=base.crop((0,0,1002,668))
def edges(im):
    g=np.asarray(im.convert('L').filter(ImageFilter.GaussianBlur(1.2)),dtype=float)
    gx=np.zeros_like(g);gy=np.zeros_like(g)
    gx[:,1:-1]=g[:,2:]-g[:,:-2];gy[1:-1,:]=g[2:,:]-g[:-2,:]
    return np.hypot(gx,gy)
B=edges(base.convert('RGB'));B=B-B.mean()
H,W=B.shape;S=(H+520,W+520)
FB=np.fft.rfft2(B,s=S);FB2=np.fft.rfft2(B*B,s=S)
groups={}
for f in glob.glob(T+'*.PNG'):
    n=os.path.basename(f)[:-4]
    if n.startswith(P) or 'Highlight' in n: continue
    m=re.match(r'(.*?)(\d+)$',n); groups.setdefault(m.group(1),{})[int(m.group(2))]=f
def assemble(tiles,cols):
    ims=[Image.open(tiles[k]).convert('RGBA') for k in sorted(tiles)]
    rows=[ims[i:i+cols] for i in range(0,len(ims),cols)]
    w=sum(i.size[0] for i in rows[0]); h=sum(r[0].size[1] for r in rows)
    o=Image.new('RGBA',(w,h)); y=0
    for r in rows:
        x=0
        for im in r: o.paste(im,(x,y)); x+=im.size[0]
        y+=r[0].size[1]
    return o
BC=np.asarray(base.convert('RGB').filter(ImageFilter.GaussianBlur(1)),dtype=float)/255
FBc=[np.fft.rfft2(BC[:,:,c],s=S) for c in range(3)]
FBB=np.fft.rfft2((BC**2).sum(2),s=S)
def corr(F,t):
    return np.fft.irfft2(F*np.conj(np.fft.rfft2(t,s=S)),s=S)
def align_c(ov):
    A=np.asarray(ov,dtype=float)/255; m=(A[:,:,3]>0.9).astype(float)
    if m.sum()<50: return None
    TC=np.asarray(ov.convert('RGB').filter(ImageFilter.GaussianBlur(1)),dtype=float)/255
    h,w=m.shape
    if h>H or w>W: return None
    e=corr(FBB,m)-2*sum(corr(FBc[c],TC[:,:,c]*m) for c in range(3))+((TC**2).sum(2)*m).sum()
    e=e[:H-h+1,:W-w+1]/m.sum()
    y,x=np.unravel_index(np.argmin(e),e.shape)
    return float(-e[y,x]),int(x),int(y)
def align_e(ov):
    a=np.asarray(ov)[:,:,3]/255.0; m=(a>0.85).astype(float)
    if m.sum()<50: return None
    Tt=edges(ov.convert('RGB'))*m; Tt=Tt-(Tt.sum()/m.sum())*m
    h,w=Tt.shape
    if h>H or w>W: return None
    num=np.fft.irfft2(FB*np.conj(np.fft.rfft2(Tt,s=S)),s=S)
    den=np.fft.irfft2(FB2*np.conj(np.fft.rfft2(m,s=S)),s=S)
    sc=num[:H-h+1,:W-w+1]/np.sqrt(np.maximum(den[:H-h+1,:W-w+1],1e-6))/np.sqrt((Tt*Tt).sum())
    y,x=np.unravel_index(np.argmax(sc),sc.shape)
    return float(sc[y,x]),int(x),int(y)
def align(ov):
    e=align_e(ov); c=align_c(ov)
    if not e: return None
    ok = (c and abs(e[1]-c[1])<=3 and abs(e[2]-c[2])<=3) or e[0]>=0.6
    return (e[0]+(1 if ok else 0),e[1],e[2])
res={}
for g,tiles in sorted(groups.items()):
    n=len(tiles); opts=[1] if n==1 else ([1,2] if n==2 else [2] if n==4 else [n,1])
    best=None
    for c in opts:
        ov=assemble(tiles,c); r=align(ov)
        if r and (best is None or r[0]>best[0]): best=(r[0],r[1],r[2],c,ov)
    if not best: continue
    res[g]=best
    print(g,'cols',best[3],'xy',best[1],best[2],'size',best[4].size,'score',round(best[0],3))
comp=base.copy()
for g,(s,x,y,c,ov) in res.items():
    if s>=1: comp.alpha_composite(ov,(x,y))
os.makedirs('maps',exist_ok=True)
comp.convert('RGB').save(f'maps/{slug}.png')
dbg=comp.convert('RGB'); d=ImageDraw.Draw(dbg)
for g,(s,x,y,c,ov) in res.items():
    d.rectangle((x,y,x+ov.size[0],y+ov.size[1]),outline=(0,255,0) if s>=1 else (255,0,0)); d.text((x+3,y+3),f'{g} {s:.2f}',fill=(255,255,0))
dbg.save(f'maps/{slug}_dbg.png')
json.dump({g:[x,y,c,round(s,3)] for g,(s,x,y,c,ov) in res.items()},open(f'maps/{slug}_ov.json','w'))
