import json,sys,math
D='/tmp/claude-0/-home-user/60b2ca17-03fe-5ef6-b26e-be450a618476/scratchpad/q/'
slug=sys.argv[1];maxlvl=int(sys.argv[2]) if len(sys.argv)>2 else 60
R=json.load(open(D+f'zone_{slug}.json'))
def cl(pts,r=6):
    c=[]
    for p in pts:
        for k in c:
            if math.hypot(k[0]-p[0],k[1]-p[1])<r: k[2].append(p);k[0]=sum(q[0] for q in k[2])/len(k[2]);k[1]=sum(q[1] for q in k[2])/len(k[2]);break
        else: c.append([p[0],p[1],[p]])
    return max(c,key=lambda k:len(k[2])) if c else None
qs=[q for q in R.values() if q['lvl']<=maxlvl]
for q in qs:
    pts=[p for g in q['g'] for p in g['p']]
    k=cl(pts)
    a=(k[0],k[1]) if k else (q['e'][0] if q['e'] else (q['s'][0] if q['s'] else None))
    q['a']=a
qs=[q for q in qs if q['a']]
# agglomerative: merge nearest groups while dist<thr and level span<=6
G=[[q] for q in qs]
def cen(g): return (sum(q['a'][0] for q in g)/len(g),sum(q['a'][1] for q in g)/len(g))
thr=float(sys.argv[3]) if len(sys.argv)>3 else 9
while True:
    best=None
    for i in range(len(G)):
        for j in range(i+1,len(G)):
            ci,cj=cen(G[i]),cen(G[j]);d=math.hypot(ci[0]-cj[0],ci[1]-cj[1])
            lv=[q['lvl'] for q in G[i]+G[j]]
            if d<thr and max(lv)-min(lv)<=6 and (best is None or d<best[0]): best=(d,i,j)
    if not best: break
    _,i,j=best;G[i]+=G[j];del G[j]
G.sort(key=lambda g:(sum(q['lvl'] for q in g)/len(g)))
for g in G:
    c=cen(g);lv=[q['lvl'] for q in g]
    print(f"== ({round(c[0])},{round(c[1])}) lv{min(lv)}-{max(lv)} n={len(g)}")
    for q in sorted(g,key=lambda q:q['lvl']):
        tg=' ; '.join(f"{t['t']}" for t in q['g'])[:70]
        print(f"  {q['id']} {q['lvl']} {q['ko']} [{','.join(map(str,q['starter']))[:14]}->{','.join(map(str,q['ender']))[:14]}] {tg} pre{q['pre']}")
