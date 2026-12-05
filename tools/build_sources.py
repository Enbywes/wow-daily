"""QuestieDB(포에버) 자료로 '아이템을 어디서 구하는지' 표를 만든다.

QuestieDB: https://github.com/Questie/QuestieDB (GPLv3). 이 스크립트가 만든 data/item_sources.json 은
QuestieDB 자료에서 나온 것이므로 GPLv3 조건을 따르고, 출처를 밝힌다(NOTICE.md).

쓰는 법: python3 tools/build_sources.py <QuestieDB 폴더>
읽는 파일은 원본 자료(data/Forever/*.lua, l10n/Forever/*/koKR.lua)뿐이고, 그 안의 코드는 실행하지 않는다.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HORDE_RACES, ALLIANCE_RACES = 2 | 16 | 32 | 128, 1 | 4 | 8 | 64

# 자주 나오는 지역(AreaTable id) 한국어 이름. 없는 곳은 비워 둔다.
ZONES = {
    1: "던 모로", 3: "황야의 땅", 4: "저주받은 땅", 8: "슬픔의 늪", 10: "그늘숲", 11: "저습지", 12: "엘윈 숲",
    14: "듀로타", 15: "먼지진흙 습지대", 16: "아즈샤라", 17: "불모의 땅", 28: "서부 역병지대", 33: "가시덤불 골짜기",
    36: "알터랙 산맥", 38: "모단 호수", 40: "서부 몰락지대", 41: "죽음의 고개", 44: "붉은마루 산맥", 45: "아라시 고원",
    46: "불타는 평원", 47: "동부 내륙지", 51: "이글거리는 협곡", 85: "티리스팔 숲", 130: "은빛소나무 숲",
    139: "동부 역병지대", 141: "텔드랏실", 148: "어둠해안", 215: "멀고어", 267: "힐스브래드 구릉지",
    331: "잿빛 골짜기", 357: "페랄라스", 361: "악령의 숲", 400: "버섯구름 봉우리", 405: "잊혀진 땅",
    406: "돌발톱 산맥", 440: "타나리스", 490: "운고로 분화구", 493: "달의 숲", 618: "여명의 설원", 1377: "실리더스",
    1497: "언더시티", 1519: "스톰윈드", 1537: "아이언포지", 1637: "오그리마", 1638: "썬더 블러프", 1657: "다르나서스",
    # 던전
    1581: "죽음의 폐광", 718: "통곡의 동굴", 2437: "성난불길 협곡", 209: "그림자송곳니 성채", 719: "검은심연 나락",
    717: "스톰윈드 지하감옥", 721: "놈리건", 491: "가시덩굴 우리", 796: "붉은십자군 수도원", 722: "가시덩굴 구릉",
    1337: "울다만", 1176: "줄파락", 2100: "마라우돈", 1477: "아탈학카르 신전", 1584: "검은바위 나락",
    1583: "검은바위 첨탑", 2557: "혈투의 전장", 2057: "스칼로맨스", 2017: "스트라솔름",
}


DUNGEONS = {1581, 718, 2437, 209, 719, 717, 721, 491, 796, 722, 1337, 1176, 2100, 1477, 1584, 1583, 2557, 2057, 2017}


class Lua:
    """Lua 표 글자를 파이썬 값으로 읽는다(자료만, 코드는 실행 안 함)."""
    TOK = re.compile(r"""\s*(?:(\[)|(\])|(\{)|(\})|(=)|(,)|(-?\d+(?:\.\d+)?(?:e-?\d+)?)|(nil|true|false)|'((?:\\.|[^'\\])*)'|"((?:\\.|[^"\\])*)"|([A-Za-z_]\w*))""")

    def __init__(self, s):
        self.toks = []
        pos = 0
        while pos < len(s):
            m = self.TOK.match(s, pos)
            if not m or m.end() == pos:
                if s[pos:].strip() == "":
                    break
                raise ValueError(s[pos:pos + 40])
            pos = m.end()
            g = m.groups()
            if g[0]: self.toks.append(("[",))
            elif g[1]: self.toks.append(("]",))
            elif g[2]: self.toks.append(("{",))
            elif g[3]: self.toks.append(("}",))
            elif g[4]: self.toks.append(("=",))
            elif g[5]: self.toks.append((",",))
            elif g[6] is not None: self.toks.append(("v", float(g[6]) if any(c in g[6] for c in ".e") else int(g[6])))
            elif g[7]: self.toks.append(("v", {"nil": None, "true": True, "false": False}[g[7]]))
            elif g[8] is not None: self.toks.append(("v", re.sub(r"\\(.)", r"\1", g[8])))
            elif g[9] is not None: self.toks.append(("v", re.sub(r"\\(.)", r"\1", g[9])))
            else: self.toks.append(("n", g[10]))
        self.i = 0

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else ("eof",)

    def value(self):
        t = self.toks[self.i]; self.i += 1
        if t[0] == "v":
            return t[1]
        if t[0] != "{":
            raise ValueError(t)
        arr, d = [], {}
        while self.peek()[0] != "}":
            if self.peek()[0] == "[":
                self.i += 1; k = self.value(); self.i += 1  # ]
                self.i += 1  # =
                d[k] = self.value()
            elif self.peek()[0] == "n" and self.toks[self.i + 1][0] == "=":
                k = self.toks[self.i][1]; self.i += 2; d[k] = self.value()
            else:
                arr.append(self.value())
            if self.peek()[0] == ",":
                self.i += 1
        self.i += 1
        if d and arr:
            d.update({i + 1: v for i, v in enumerate(arr)})
            return d
        return d if d else arr


def rows(path):
    """'[id] = {...},' 줄마다 (id, 목록) 을 돌려준다."""
    out = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        m = re.match(r"\[(\d+)\] = (\{.*\}),?\s*$", line)
        if m:
            try:
                out[int(m.group(1))] = Lua(m.group(2)).value()
            except Exception:
                pass
    return out


def schema(path, var):
    """자료 파일 머리의 itemKeys 같은 이름표(이름 → 칸 번호)."""
    txt = Path(path).read_text(encoding="utf-8")
    m = re.search(var + r" = \{(.*?)\n\}", txt, re.S)
    return {k: int(v) for k, v in re.findall(r"\['(\w+)'\] = (\d+)", m.group(1))}


def overlay(base, path, keys):
    """보정 파일(생성된 포에버 기본값·추적 기록·손 보정)을 원본 위에 얹는다. *_add 는 덧붙이기."""
    if not Path(path).exists():
        return
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    i = 0
    start = re.compile(r"^\s{8}\[(\d+)\] = \{")
    while i < len(lines):
        m = start.match(lines[i])
        if not m:
            i += 1
            continue
        eid, body, depth = int(m.group(1)), [], 0
        j = i
        while j < len(lines):
            ln = re.sub(r"\s--.*$", "", lines[j]) if "'" not in lines[j] and '"' not in lines[j] else lines[j]
            if j == i:
                ln = ln[ln.index("{"):]
                ln = re.sub(r"--.*$", "", ln)
            body.append(ln)
            depth += ln.count("{") - ln.count("}")
            j += 1
            if depth <= 0:
                break
        i = j
        txt = "\n".join(body).rstrip().rstrip(",")
        txt = re.sub(r"\[\w+Keys\.(\w+)\]", lambda mm: '["' + mm.group(1) + '"]', txt)
        try:
            fix = Lua(txt).value()
        except Exception:
            continue
        if not isinstance(fix, dict):
            continue
        row = base.get(eid)
        row = dict(enumerate(row, 1)) if isinstance(row, list) else dict(row or {})
        for k, v in fix.items():
            add = isinstance(k, str) and k.endswith("_add")
            name = k[:-4] if add else k
            if name not in keys:
                continue
            n = keys[name]
            if add:
                old = row.get(n) or []
                old = list(old.values()) if isinstance(old, dict) else list(old)
                newv = list(v.values()) if isinstance(v, dict) else list(v or [])
                row[n] = old + [x for x in newv if x not in old]
            else:
                row[n] = v
        base[eid] = row


def col(row, n):
    """Lua 배열의 n번째(1부터) 값. 빈 칸(nil)이 섞여 있어도 된다."""
    if isinstance(row, dict):
        return row.get(n)
    return row[n - 1] if len(row) >= n else None


def main(qdb):
    q = Path(qdb)
    items = rows(q / "data/Forever/foreverItemDB.lua")
    npcs = rows(q / "data/Forever/foreverNpcDB.lua")
    quests = rows(q / "data/Forever/foreverQuestDB.lua")
    objs = rows(q / "data/Forever/foreverObjectDB.lua")
    ko_npc = rows(q / "l10n/Forever/lookupNpcs/koKR.lua")
    ko_quest = rows(q / "l10n/Forever/lookupQuests/koKR.lua")
    ko_obj = rows(q / "l10n/Forever/lookupObjects/koKR.lua") if (q / "l10n/Forever/lookupObjects/koKR.lua").exists() else {}
    C = q / "src/corrections/Forever"
    for name, table, var in (("Item", items, "itemKeys"), ("Npc", npcs, "npcKeys"), ("Quest", quests, "questKeys")):
        keys = schema(q / f"data/Forever/forever{name}DB.lua", "QuestieDB." + var)
        for f in (C / f"generated/foreverBase{name}.lua", C / f"traces/forever{name}Traces.lua",
                  C / f"forever{'NPC' if name == 'Npc' else name}Fixes.lua"):
            overlay(table, f, keys)
    print("items", len(items), "npcs", len(npcs), "quests", len(quests), file=sys.stderr)

    def npc_info(nid):
        n = npcs.get(nid)
        if not n:
            return None
        name = col(ko_npc.get(nid) or [], 1) or col(n, 1)
        zone = col(n, 9) or 0
        if not zone and isinstance(col(n, 7), dict) and col(n, 7):
            zone = next(iter(col(n, 7)))
        spawns = col(n, 7) if isinstance(col(n, 7), dict) else {}
        pts = spawns.get(zone) or next(iter(spawns.values()), None) if spawns else None
        xy = None
        if isinstance(pts, dict):
            pts = list(pts.values())
        if pts:
            p0 = pts[0]
            if isinstance(p0, dict):
                p0 = list(p0.values())
            if isinstance(p0, (list, tuple)) and len(p0) >= 2 and p0[0] is not None and p0[0] >= 0:
                xy = [round(p0[0]), round(p0[1])]
        lo, hi = col(n, 4), col(n, 5)
        lvl = (f"{lo}" if lo == hi else f"{lo}~{hi}") if lo else ""
        return {"name": name, "zone": ZONES.get(zone, ""), "dungeon": zone in DUNGEONS, "rank": col(n, 6) or 0,
                "side": col(n, 13) or "", "lvl": lvl, "xy": xy}

    out = {}
    for iid, it in items.items():
        cls = col(it, 12)
        # 무기·방어구, 그리고 재봉·대장·기계·가죽·연금·마법부여 제조법
        if cls not in (2, 4) and not (cls == 9 and col(it, 13) in (1, 2, 3, 4, 6, 8)):
            continue
        src = []
        drops = col(it, 2) or []
        if isinstance(drops, dict):
            drops = list(drops.values())
        if drops:
            infos = [x for x in (npc_info(n) for n in drops) if x]
            if len(infos) > 6:
                zones = {}
                for x in infos:
                    if x["zone"]:
                        zones[x["zone"]] = zones.get(x["zone"], 0) + 1
                top = [z for z, _ in sorted(zones.items(), key=lambda kv: -kv[1])[:2]]
                src.append({"t": "world", "n": len(infos), "zone": " · ".join(top),
                            "dungeon": all(x["dungeon"] for x in infos)})
            else:
                for x in infos[:3]:
                    src.append({"t": "drop", "name": x["name"], "zone": x["zone"], "boss": x["rank"] in (1, 2, 3, 4),
                                "dungeon": x["dungeon"], "rare": x["rank"] in (2, 4), "lvl": x["lvl"], "xy": x["xy"]})
        vend = col(it, 14) or []
        if isinstance(vend, dict):
            vend = list(vend.values())
        for nid in vend[:4]:
            x = npc_info(nid)
            if x:
                src.append({"t": "vendor", "name": x["name"], "zone": x["zone"], "side": x["side"], "xy": x["xy"]})
        qr = col(it, 6) or []
        if isinstance(qr, dict):
            qr = list(qr.values())
        for qid in qr[:3]:
            qq = quests.get(qid)
            if not qq:
                continue
            races = col(qq, 6) or 0
            side = "AH" if not races else ("H" if races & HORDE_RACES and not races & ALLIANCE_RACES else
                                           "A" if races & ALLIANCE_RACES and not races & HORDE_RACES else "AH")
            zone = col(qq, 17) or 0
            ko = ko_quest.get(qid) or []
            text = col(ko, 2) or col(qq, 8) or []
            if isinstance(text, dict):
                text = list(text.values())
            if isinstance(text, str):
                text = [text]
            starts = col(qq, 2) or []
            if isinstance(starts, dict):
                starts = list(starts.values())
            giver = None
            npc_start = (starts[0] if starts else None) or []
            if isinstance(npc_start, dict):
                npc_start = list(npc_start.values())
            if npc_start:
                g = npc_info(npc_start[0])
                if g:
                    giver = {"name": g["name"], "zone": g["zone"], "xy": g["xy"]}
            src.append({"t": "quest", "id": qid, "name": col(ko, 1) or col(qq, 1),
                        "zone": ZONES.get(zone, "") if zone > 0 else "", "side": side,
                        "qlvl": col(qq, 5), "rlvl": col(qq, 4), "giver": giver,
                        "text": " ".join(t for t in text if isinstance(t, str))[:300]})
        od = col(it, 3) or []
        if isinstance(od, dict):
            od = list(od.values())
        if od and not src:
            src.append({"t": "object", "n": len(od)})
        if src:
            out[iid] = src
    dest = ROOT / "data" / "item_sources.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("wrote", dest, len(out), "items", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1])
