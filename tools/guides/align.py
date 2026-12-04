import numpy as np, glob, json
from PIL import Image, ImageFilter
D='tex/WorldMap/Stranglethorn/'
def edges(im):
    g=np.asarray(im.convert('L').filter(ImageFilter.GaussianBlur(1.2)),dtype=float)
    gx=np.zeros_like(g);gy=np.zeros_like(g)
    gx[:,1:-1]=g[:,2:]-g[:,:-2];gy[1:-1,:]=g[2:,:]-g[:-2,:]
    return np.hypot(gx,gy)
base=Image.open('stv_map.png').convert('RGB')
B=edges(base);B=B-B.mean()
H,W=B.shape
FB=np.fft.rfft2(B,s=(H+256,W+256));FB2=np.fft.rfft2(B*B,s=(H+256,W+256))
res={}
for f in sorted(glob.glob(D+'*1.PNG')):
    n=f.split('/')[-1][:-5]
    if n=='Stranglethorn': continue
    ov=Image.open(f).convert('RGBA')
    a=np.asarray(ov)[:,:,3]/255.0
    m=(a>0.85).astype(float)
    # shrink mask to avoid border fade
    T=edges(ov.convert('RGB'))*m; T=T-(T.sum()/m.sum())*m
    h,w=T.shape
    num=np.fft.irfft2(FB*np.conj(np.fft.rfft2(T,s=(H+256,W+256))),s=(H+256,W+256))
    den=np.fft.irfft2(FB2*np.conj(np.fft.rfft2(m,s=(H+256,W+256))),s=(H+256,W+256))
    sc=num[:H-h+1,:W-w+1]/np.sqrt(np.maximum(den[:H-h+1,:W-w+1],1e-6))
    y,x=np.unravel_index(np.argmax(sc),sc.shape)
    srt=np.sort(sc.ravel())[::-1]
    res[n]=[int(x),int(y),w,h]
    print(n,x,y,w,h,'center%',round((x+w/2)/10.02,1),round((y+h/2)/6.68,1),'score',round(srt[0],1))
json.dump(res,open('overlay_pos.json','w'))
