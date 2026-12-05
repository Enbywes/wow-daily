import gzip, base64, json, re, collections
import gear_advice as g
api = g.Api()
r = g.run(api)
un = collections.Counter(); old = 0; merged = 0
for i, it in api.cache.items():
    if not it: continue
    if it.get("_ns"): old += 1
    for sp in (it.get("preview_item") or {}).get("spells") or []:
        d = sp.get("description") or ""
        if d.startswith("착용 효과") and not g._power_key(d) and re.search("주문|치유|마나|전투력", d):
            un[re.sub(r"\d+", "N", d)] += 1
meta = {"old": old, "cache": len(api.cache), "unmatched": un.most_common(40)}
print("RESULTZ " + base64.b64encode(gzip.compress(json.dumps({"r": r, "meta": meta}, ensure_ascii=False).encode(), 9)).decode())
