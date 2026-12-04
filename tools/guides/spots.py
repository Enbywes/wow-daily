exec(open('stv.py').read().split('res=[]')[0])
import json
IDS=[583,185,190,575,201,605,186,191,194,581,189,596,582,338,195,568,577,213,1182,187,188,569,629,628,192,570,193,208,196,572,197,600,606,571,349,621,609,584,209,598,585,586,589,613,591,617,573,595,587,576,604,608,8551,594,630,348,624]
def sn(i):
    sp=((N.get(i) or {}).get(7) or {}).get(ZONE); return [(p[1],p[2]) for p in lst(sp)] if sp else []
def so(i):
    sp=((O.get(i) or {}).get(4) or {}).get(ZONE); return [(p[1],p[2]) for p in lst(sp)] if sp else []
def thin(pts):
    seen=set();out=[]
    for x,y in pts:
        k=(round(x*2)/2,round(y*2)/2)
        if k not in seen: seen.add(k); out.append([round(x,1),round(y,1)])
    return out
res={}
for qid in IDS:
    q=Q[qid]; obj=q.get(10) or {}; groups=[]
    for o in lst(obj.get(1)):
        groups.append({'k':'kill','t':npcname(o[1]),'p':thin(sn(o[1]))})
    for o in lst(obj.get(3)):
        it=I.get(o[1]) or {}; pts=[]; src=[]
        for nid in lst(it.get(2)):
            s=sn(nid)
            if s: pts+=s; src.append(npcname(nid))
        for oid in lst(it.get(3)):
            s=so(oid)
            if s: pts+=s; src.append(objname(oid))
        groups.append({'k':'item','t':itemname(o[1]),'src':src[:4],'p':thin(pts)})
    for o in lst(obj.get(2)):
        groups.append({'k':'obj','t':objname(o[1]),'p':thin(so(o[1]))})
    te=q.get(9)
    if te:
        pts=[(p[1],p[2]) for z,cs in (te.get(2) or {}).items() if z==ZONE for p in lst(cs)]
        groups.append({'k':'go','t':te.get(1),'p':thin(pts)})
    st=q.get(2) or {}; en=q.get(3) or {}
    giv=[p for i in lst(st.get(1)) for p in sn(i)][:2]+[p for i in lst(st.get(2)) for p in so(i)][:3]
    tin=[p for i in lst(en.get(1)) for p in sn(i)][:2]+[p for i in lst(en.get(2)) for p in so(i)][:2]
    res[qid]={'g':[g for g in groups if g['p']],'s':thin(giv),'e':thin(tin)}
    print(qid,qname(qid),[(g['t'],len(g['p'])) for g in res[qid]['g']],res[qid]['s'],res[qid]['e'])
json.dump(res,open(D+'spots.json','w'),ensure_ascii=False,separators=(',',':'))
