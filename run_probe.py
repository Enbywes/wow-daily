import json, base64, gzip
import gear_advice as g
api = g.Api(); H = {"Authorization": f"Bearer {api.token}"}
def get(p, ns="static-forever-kr"):
    try: return json.loads(g.http_get(f"{g.API}{p}?namespace={ns}&locale=ko_KR", H))
    except Exception as e: return {"ERR": str(e)[:60]}
out = {}
for sid, did in [(18182,135452),(18174,135456),(437032,0),(1310949,0),(18288,0)]:
    out[f"spell {sid}"] = get(f"/data/wow/spell/{sid}")
    out[f"media {sid}"] = get(f"/data/wow/media/spell/{sid}")
    if did: out[f"talent {did}"] = get(f"/data/wow/talent/{did}")
out["talent-tree index"] = get("/data/wow/talent-tree/index")
out["talent index"] = get("/data/wow/talent/index")
print("RESULTZ " + base64.b64encode(gzip.compress(json.dumps(out, ensure_ascii=False).encode())).decode())
