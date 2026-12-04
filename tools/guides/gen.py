import pickle,json,sys
D='/tmp/claude-0/-home-user/60b2ca17-03fe-5ef6-b26e-be450a618476/scratchpad/q/'
A=pickle.load(open(D+'all.pkl','rb'))
Q,N,O,I,KQ,KN,KO,KI=[A[k] for k in 'Q N O I KQ KN KO KI'.split()]
HORDE=2|16|32|128
def lst(t): return [t[k] for k in sorted(t)] if isinstance(t,dict) else []
def npcname(i): k=KN.get(i); return (k.get(1) if k else None) or (N.get(i) or {}).get(1)
def objname(i): k=KO.get(i); return (k if isinstance(k,str) else (k or {}).get(1) if isinstance(k,dict) else None) or (O.get(i) or {}).get(1)
def itemname(i): k=KI.get(i); return (k.get(1) if isinstance(k,dict) else k) or (I.get(i) or {}).get(1)
def qname(i): k=KQ.get(i); return (k.get(1) if k else None) or Q[i][1]
def qtext(i):
    k=KQ.get(i) or {}; t=k.get(2); t=lst(t) if isinstance(t,dict) else t
    return (t or [''])[0] if t else ''
def run(Z):
    def sn(i):
        sp=((N.get(i) or {}).get(7) or {}).get(Z); return [(p[1],p[2]) for p in lst(sp)] if sp else []
    def so(i):
        sp=((O.get(i) or {}).get(4) or {}).get(Z); return [(p[1],p[2]) for p in lst(sp)] if sp else []
    def thin(pts):
        seen=set();out=[]
        for x,y in pts:
            k=(round(x*2)/2,round(y*2)/2)
            if k not in seen: seen.add(k); out.append([round(x,1),round(y,1)])
        return out
    res={}
    for qid,q in Q.items():
        races=q.get(6) or 0
        if races and not (races & HORDE): continue
        if (q.get(7) and bin(q.get(7)).count('1')<=3) or q.get(18): continue
        if (q.get(24) or 0)&1: continue             # repeatable
        if (q.get(17) or 0)<0: continue              # class/profession/holiday
        lvl=q.get(5) or 0
        if lvl<=0 or lvl>62 or qid in (8828,8670,8861,7810,7838): continue
        st=q.get(2) or {}; en=q.get(3) or {}
        snpc=lst(st.get(1)); sobj=lst(st.get(2)); sitem=lst(st.get(3))
        giv=[p for i in snpc for p in sn(i)][:2]+[p for i in sobj for p in so(i)][:3]
        if snpc and all('H' not in ((N.get(i) or {}).get(13) or '') for i in snpc if (N.get(i) or {}).get(13) is not None) and any((N.get(i) or {}).get(13) for i in snpc): continue
        if not (q.get(17)==Z or giv): continue
        obj=q.get(10) or {}; groups=[]
        for o in lst(obj.get(1)): groups.append({'k':'kill','t':npcname(o[1]),'p':thin(sn(o[1]))})
        for o in lst(obj.get(3)):
            it=I.get(o[1]) or {}; pts=[]; src=[]
            for nid in lst(it.get(2)):
                s=sn(nid)
                if s: pts+=s; src.append(npcname(nid))
            for oid in lst(it.get(3)):
                s=so(oid)
                if s: pts+=s; src.append(objname(oid))
            groups.append({'k':'item','t':itemname(o[1]),'src':src[:4],'p':thin(pts)})
        for o in lst(obj.get(2)): groups.append({'k':'obj','t':objname(o[1]),'p':thin(so(o[1]))})
        for o in lst(obj.get(5)):
            pts=[]
            for nid in lst(o[1]) if isinstance(o.get(1),dict) else []: pts+=sn(nid)
            groups.append({'k':'credit','t':npcname(o.get(2)),'p':thin(pts)})
        te=q.get(9)
        if te:
            pts=[(p[1],p[2]) for z,cs in (te.get(2) or {}).items() if z==Z for p in lst(cs)]
            groups.append({'k':'go','t':te.get(1),'p':thin(pts)})
        tin=[p for i in lst(en.get(1)) for p in sn(i)][:2]+[p for i in lst(en.get(2)) for p in so(i)][:2]
        ender=[npcname(i) for i in lst(en.get(1))]+[objname(i) for i in lst(en.get(2))]
        starter=[npcname(i) for i in snpc]+[objname(i) for i in sobj]+[itemname(i) for i in sitem]
        res[qid]={'id':qid,'ko':qname(qid),'en':q[1],'lvl':lvl,'req':q.get(4),'zone':q.get(17),
          'pre':lst(q.get(12))+lst(q.get(13)),'next':q.get(22),'elite':bool((q.get(23) or 0)&64) ,
          'starter':starter,'ender':ender,'txt':qtext(qid),
          'g':[g for g in groups if g['p']],'gall':[(g['k'],g['t']) for g in groups],
          's':thin(giv),'e':thin(tin)}
    return res
if __name__=='__main__':
    Z=int(sys.argv[1]);slug=sys.argv[2]
    r=run(Z)
    json.dump(r,open(D+f'zone_{slug}.json','w'),ensure_ascii=False)
    for q in sorted(r.values(),key=lambda q:(q['lvl'],q['id'])):
        cl=[]
        for g in q['g']:
            xs=[p[0] for p in g['p']];ys=[p[1] for p in g['p']]
            cl.append(f"{g['t']}@{round(sum(xs)/len(xs))},{round(sum(ys)/len(ys))}({len(xs)})")
        print(q['id'],q['lvl'],q['req'],q['ko'],'|',','.join(map(str,q['starter']))[:20],[(round(p[0]),round(p[1])) for p in q['s'][:1]],'->',','.join(map(str,q['ender']))[:16],'| pre',q['pre'],'|',' ; '.join(cl)[:160], '| other' if q['zone']!=Z else '')
