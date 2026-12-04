import pickle
D='/tmp/claude-0/-home-user/60b2ca17-03fe-5ef6-b26e-be450a618476/scratchpad/q/'
A=pickle.load(open(D+'all.pkl','rb'))
Q,N,O,I,KQ,KN,KO,KI=[A[k] for k in 'Q N O I KQ KN KO KI'.split()]
ZONE=33
HORDE=2|16|32|128
def g(t,i): return t.get(i) if isinstance(t,dict) else None
def lst(t): return [t[k] for k in sorted(t)] if isinstance(t,dict) else []
def npcname(i): k=KN.get(i); return (k.get(1) if k else None) or (N.get(i) or {}).get(1)
def objname(i): k=KO.get(i); return k if isinstance(k,str) else ((k or {}).get(1) if isinstance(k,dict) else None) or (O.get(i) or {}).get(1)
def itemname(i): k=KI.get(i); return (k.get(1) if isinstance(k,dict) else k) or (I.get(i) or {}).get(1)
def qname(i):
    k=KQ.get(i); return (k.get(1) if k else None) or Q[i][1]
def npcpos(i):
    n=N.get(i); 
    if not n: return None
    sp=n.get(7) or {}
    if ZONE in sp: c=lst(sp[ZONE]); return [(round(p[1]),round(p[2])) for p in c]
    return None
def starters(q):
    s=q.get(2) or {}
    out=[]
    for i in lst(s.get(1)): out.append(('npc',i,npcname(i),npcpos(i),(N.get(i) or {}).get(13)))
    for i in lst(s.get(2)): out.append(('obj',i,objname(i),None,None))
    for i in lst(s.get(3)): out.append(('item',i,itemname(i),None,None))
    return out
def enders(q):
    s=q.get(3) or {}
    return [('npc',i,npcname(i),npcpos(i)) for i in lst(s.get(1))]+[('obj',i,objname(i),None) for i in lst(s.get(2))]
res=[]
for qid,q in Q.items():
    races=q.get(6) or 0
    if races and not (races & HORDE): continue
    st=starters(q)
    inzone = q.get(17)==ZONE or any(s[3] for s in st) 
    if not inzone: continue
    hostileStart=[s for s in st if s[0]=='npc' and s[4] and 'H' not in s[4]]
    if st and len(hostileStart)==len(st): continue
    res.append(qid)
import json
rows=[]
for qid in sorted(res, key=lambda i:(Q[i].get(5) or 0,i)):
    q=Q[qid]
    obj=q.get(10) or {}
    objs=[]
    for o in lst(obj.get(1)): objs.append('kill:'+str(npcname(o[1]))+':'+str((N.get(o[1]) or {}).get(4))+'-'+str((N.get(o[1]) or {}).get(5)))
    for o in lst(obj.get(2)): objs.append('obj:'+str(objname(o[1])))
    for o in lst(obj.get(3)): objs.append('item:'+str(itemname(o[1])))
    for o in lst(obj.get(5)): objs.append('credit:'+str(npcname(o[2])))
    rows.append(dict(id=qid,en=q[1],ko=qname(qid),req=q.get(4),lvl=q.get(5),races=q.get(6),cls=q.get(7),zone=q.get(17),
      st=[(s[0],s[2],s[3][:1] if s[3] else None) for s in starters(q)], en_=[(e[0],e[2],e[3][:1] if e[3] else None) for e in enders(q)],
      pre=lst(q.get(12))+lst(q.get(13)), nxt=q.get(22), skill=q.get(18), flags=q.get(24), objs=objs))
json.dump(rows,open(D+'stv.json','w'),ensure_ascii=False,indent=0)
for r in rows: print(r['id'],r['lvl'],r['req'],r['ko'],'|',r['en'],'|',r['st'],'->',r['en_'],'| pre',r['pre'],'| cls',r['cls'],r['skill'],'|',r['objs'])
