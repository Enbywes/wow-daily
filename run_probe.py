import json, re, collections, base64, gzip
from concurrent.futures import ThreadPoolExecutor
import gear_advice as g
api = g.Api()
out = {}
pool = {}
for cid in (2, 4):
    for it in api.search(**{"required_level": "[25,45]", "item_class.id": str(cid)}):
        pool[it["id"]] = it
ids = [i for i in pool if (pool[i].get("quality") or {}).get("type") not in ("POOR", "COMMON")]
with ThreadPoolExecutor(8) as ex:
    fulls = dict(zip(ids, ex.map(api.item, ids)))
descs = collections.Counter(); unmatched = collections.Counter(); stat_types = collections.Counter()
examples = {}
for i, f in fulls.items():
    if not f: continue
    p = f.get("preview_item") or {}
    for s in p.get("stats") or []:
        stat_types[(s.get("type") or {}).get("type")] += 1
    for sp in p.get("spells") or []:
        d = sp.get("description") or ""
        norm = re.sub(r"\d+", "N", d)
        descs[norm] += 1
        examples.setdefault(norm, [i, f.get("name")])
        if d.startswith("착용 효과") and not any(rx.search(d) for rx, k in g.PCT + g.FLAT):
            unmatched[norm] += 1
out["n"] = len(fulls)
out["stat_types"] = stat_types.most_common()
out["descs"] = [(d, c, examples[d]) for d, c in descs.most_common(80)]
out["unmatched"] = unmatched.most_common(60)
# worn items honeyfist
ch = g.fetch_profile("honeyfist-warlock") if False else None
for iid in (7714,):
    f = api.item(iid); out[f"item{iid}"] = f and (f.get("preview_item") or {}).get("spells")
print("RESULTZ " + base64.b64encode(gzip.compress(json.dumps(out, ensure_ascii=False).encode())).decode())
