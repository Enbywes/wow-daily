import json
from gear_advice import Api
api = Api()
out = {}
for i in [19528, 10004, 254027, 19520, 21116, 10002, 23169, 249144, 20166, 12260, 273034]:
    it = api.item(i)
    if not it:
        out[i] = None
        continue
    try:
        m = api.get(f"/data/wow/media/item/{i}")
        icon = [a["value"] for a in m.get("assets", []) if a["key"] == "icon"][0]
    except Exception:
        icon = None
    out[i] = {"item": it, "icon": icon}
print("TOOLTIPS " + json.dumps(out, ensure_ascii=False))
