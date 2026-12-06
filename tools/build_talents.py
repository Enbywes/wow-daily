"""특성 나무 자료 → data/talents.json

칸 배치(줄·칸·최대 점수·선행 특성): WoWSims Forever (https://github.com/wowsims/forever, MIT) ui/sim/talents/trees/<직업>.json
한국어 이름·점수별 설명·아이콘: 블리자드 Battle.net API (static-forever-kr, talent·spell·media)

쓰는 법: BLIZZARD_CLIENT_ID/SECRET 를 넣고 python3 tools/build_talents.py
"""
import json
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import gear_advice as g  # noqa: E402

RAW = "https://raw.githubusercontent.com/wowsims/forever/master/ui/sim/talents/trees/{}.json"
CLASSES = ["warrior", "paladin", "hunter", "rogue", "priest", "shaman", "mage", "warlock", "druid"]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "talents.json")


def main():
    api = g.Api()

    def safe(path):
        try:
            return api.get(path)
        except Exception:
            return {}

    out = {}
    for cls in CLASSES:
        trees = json.loads(urllib.request.urlopen(RAW.format(cls), timeout=60).read())
        flat = [t for tr in trees for t in tr["talents"]]

        def info(t):
            tal = safe(f"/data/wow/talent/{t['definitionId']}")
            sp = safe(f"/data/wow/spell/{t['spellId']}")
            md = safe(f"/data/wow/media/spell/{t['spellId']}")
            icon = next((a["value"] for a in md.get("assets", []) if a.get("key") == "icon"), None)
            return {"name": sp.get("name") or (tal.get("spell") or {}).get("name") or t["fancyName"],
                    "ranks": [r.get("description", "") for r in tal.get("rank_descriptions") or []] or [sp.get("description", "")],
                    "icon": icon}
        with ThreadPoolExecutor(8) as ex:
            infos = list(ex.map(info, flat))
        meta = {t["definitionId"]: i for t, i in zip(flat, infos)}
        out[cls.upper()] = [{"name_en": tr["name"], "talents": [
            {"id": t["definitionId"], "row": t["location"]["rowIdx"], "col": t["location"]["colIdx"], "max": t["maxPoints"],
             "pre": [t["prereqLocation"]["rowIdx"], t["prereqLocation"]["colIdx"]] if t.get("prereqLocation") else None,
             "en": t["fancyName"], **meta[t["definitionId"]]} for t in tr["talents"]]} for tr in trees]
        print(cls, sum(len(tr["talents"]) for tr in trees), "talents", file=sys.stderr)
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
