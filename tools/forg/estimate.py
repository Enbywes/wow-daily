"""ForG 5위 밖 아이템의 'BiS 대비 %' 추정.

ForG는 칸마다 1~5위의 점수만 보여 준다. 같은 직업·특성·레벨 페이지에 보이는 후보들의
(WoWSims 포에버 능력치 → ForG 점수)를 음수 없는 최소제곱으로 맞춰 능력치별 가중치를 얻고,
그 가중치로 지금 낀 템의 점수를 어림한다. 같은 가중치로 계산한 1위 점수와 나눠 %를 내므로
가중치가 조금 틀려도 둘이 같이 틀려 어느 정도 상쇄된다. 발동 효과(장신구 등)는 못 셈.
"""
import statistics

WEAPON = {"2h", "1h", "main", "off"}


def features(st, slot):
    """능력치 dict → 특징 dict. 무기 초당 공격력은 근접/원거리를 따로 셈."""
    f = {}
    for k, v in (st or {}).items():
        if "초당 공격력" in k or k == "dps":
            f["dps_ranged" if slot == "ranged" else "dps_melee"] = v
        else:
            f[k] = v
    return f


def nnls(rows, ys, keys, iters=400, ridge=1e-3):
    """음수 없는 최소제곱(좌표 하강). rows: 특징 dict 목록."""
    w = {k: 0.0 for k in keys}
    X = [[r.get(k, 0.0) for k in keys] for r in rows]
    n = len(keys)
    col2 = [sum(x[j] ** 2 for x in X) + ridge for j in range(n)]
    pred = [0.0] * len(X)
    wl = [0.0] * n
    for _ in range(iters):
        for j in range(n):
            if col2[j] <= ridge:
                continue
            g = sum(X[i][j] * (ys[i] - pred[i]) for i in range(len(X)))
            new = max(0.0, wl[j] + g / col2[j])
            d = new - wl[j]
            if d:
                for i in range(len(X)):
                    pred[i] += d * X[i][j]
                wl[j] = new
    for j, k in enumerate(keys):
        w[k] = wl[j]
    return w


def score(w, f):
    return sum(w.get(k, 0.0) * v for k, v in f.items())


class Model:
    def __init__(self, forg, stats_of):
        """forg: load_forg 결과, stats_of(id, slot) → 능력치 dict 또는 None"""
        self.rows, self.ys, self.meta = [], [], []
        for slot, v in forg.items():
            if slot == "trinket":
                continue
            for c in v["cands"]:
                if not c.get("score") or not c.get("id"):
                    continue
                st = stats_of(c["id"], slot)
                if not st:
                    continue
                self.rows.append(features(st, slot))
                self.ys.append(c["score"])
                self.meta.append((slot, c["id"]))
        self.keys = sorted({k for r in self.rows for k in r})
        self.w = nnls(self.rows, self.ys, self.keys) if self.rows else {}

    def check(self):
        """빼고 맞추기(leave-one-out)로 % 오차 중앙값."""
        errs = []
        for i in range(len(self.rows)):
            rows = self.rows[:i] + self.rows[i + 1:]
            ys = self.ys[:i] + self.ys[i + 1:]
            w = nnls(rows, ys, self.keys, iters=150)
            p = score(w, self.rows[i])
            if self.ys[i] > 0:
                errs.append(abs(p - self.ys[i]) / self.ys[i] * 100)
        return (statistics.median(errs) if errs else None), len(errs)

    def pct(self, cur_st, top_id, top_score, slot, stats_of, cap):
        """지금 템의 BiS 대비 % 추정. cap: 5위 %(5위 밖이므로 그보다 낮음)."""
        if not cur_st or not self.w:
            return None
        pc = score(self.w, features(cur_st, slot))
        tst = stats_of(top_id, slot)
        pt = score(self.w, features(tst, slot)) if tst else 0
        if pt <= 0:
            pt = top_score
        if pt <= 0:
            return None
        v = pc / pt * 100
        if cap is not None:
            v = min(v, cap - 1)
        return max(0, round(v))
