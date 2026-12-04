import re, json, sys, pickle
from lupa import LuaRuntime
D='/tmp/claude-0/-home-user/60b2ca17-03fe-5ef6-b26e-be450a618476/scratchpad/q/qdb/'
lua=LuaRuntime(unpack_returned_tuples=True)
def body(path, marker):
    s=open(path,encoding='utf-8').read()
    i=s.index(marker); j=s.index('[[',i)+2; k=s.rindex(']]')
    return s[j:k]
def conv(o):
    if lua.eval('type')(o)=='table':
        keys=list(o.keys())
        return {k:conv(o[k]) for k in keys}
    return o
def load(path, marker):
    t=lua.execute(body(path,marker))
    return t
Q=load(D+'data/Forever/foreverQuestDB.lua','QuestieDB.questData')
N=load(D+'data/Forever/foreverNpcDB.lua','QuestieDB.npcData')
O=load(D+'data/Forever/foreverObjectDB.lua','QuestieDB.objectData')
I=load(D+'data/Forever/foreverItemDB.lua','QuestieDB.itemData')
KQ=load(D+'l10n/Classic/lookupQuests/koKR.lua','l10n.questLookup')
KN=load(D+'l10n/Classic/lookupNpcs/koKR.lua','l10n.npcNameLookup')
KO=load(D+'l10n/Classic/lookupObjects/koKR.lua','l10n.objectLookup')
KI=load(D+'l10n/Classic/lookupItems/koKR.lua','l10n.itemLookup')
out={}
for name,t in [('Q',Q),('N',N),('O',O),('I',I),('KQ',KQ),('KN',KN),('KO',KO),('KI',KI)]:
    out[name]={k:conv(v) for k,v in t.items()}
    print(name,len(out[name]))
pickle.dump(out,open(D+'../all.pkl','wb'))
