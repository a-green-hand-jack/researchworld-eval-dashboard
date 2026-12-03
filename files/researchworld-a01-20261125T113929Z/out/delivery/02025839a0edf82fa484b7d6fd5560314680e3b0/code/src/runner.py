"""Run all (rule, gamma, space, r) solves for one target and verify each by full re-ranking."""
import time
import numpy as np

from . import rules as R, solvers as V, ordinal as O
from .arena import Arena, breadth

GAMMAS = [1.0, 1.25, 1.5, 2.0, 3.0, 4.0]
RANKS = [1, 3, 10]
CARD_SCORE = ["official", "mean", "geomean", "pm-1", "min", "median", "q_top", "q_low", "max", "pm0.5", "pm2"]
CARD_LOGIT = ["official", "mean", "median", "q_top", "q_low", "min", "max"]
ORDINAL = ["borda", "copeland"]


def solve_rule(ar, inst, name, rule):
    kind = rule[0]
    if name == "borda":
        return O.solve_borda(inst, time_limit=300)
    if name == "copeland":
        return O.solve_copeland(inst, time_limit=300)
    if inst.space == "logit" and kind in ("wm", "pm") and not (kind == "pm" and np.isneginf(rule[1])):
        return V.solve_lagrangian(inst, rule)
    return V.solve(inst, rule)


def run_target(ar: Arena, t, gammas=GAMMAS, ranks=RANKS, spaces=("score", "logit"), ordinal=True, extra_pm2=True, cardinal=True, only_rules=None):
    rows, deltas = [], {}
    base = dict(board=ar.b.name, target=t, status_rank=int(ar.status_rank[t]), ceiling=ar.ceiling,
                sigma_def=ar.sigma_def, topN=ar.topN)
    for space in spaces:
        names = ((CARD_SCORE if space == "score" else CARD_LOGIT) if cardinal else []) + (ORDINAL if ordinal else [])
        for name in names:
            if name not in ar.rules or (only_rules is not None and name not in only_rules):
                continue
            rule = ar.rules[name]
            for gm in gammas:
                if space == "logit" and gm not in (1.0, 2.0):
                    continue
                for r in ranks:
                    inst = ar.inst(t, gm, space, r)
                    t0 = time.time(); c0 = time.process_time()
                    try:
                        res = solve_rule(ar, inst, name, rule)
                    except Exception as e:           # recorded, never silent
                        rows.append(dict(base, rule=name, gamma=gm, space=space, r=r, cost=np.nan, error=repr(e)))
                        continue
                    ok, rk = V.verify(inst, rule if name not in ORDINAL else (name,), res) if res["feasible"] else (True, None)
                    sig = inst.sigma
                    d = res["delta"]
                    if space == "logit":
                        d = V.phi(res["x"], "logit") - inst.ph_s
                    tch, neff, k80 = breadth(d, sig, gm)
                    rows.append(dict(base, rule=name, gamma=gm, space=space, r=r, cost=res["cost"],
                                     feasible=bool(res["feasible"]), verified=bool(ok), rank_after=rk,
                                     sum_delta=float(np.sum(res["delta"])), max_delta=float(np.max(res["delta"])),
                                     touched=tch, n_eff=neff, k80=k80, cost_lo=res.get("cost_lo", np.nan),
                                     mip_gap=res.get("mip_gap") if res.get("mip_gap") is not None else res.get("gap", np.nan),
                                     seconds=time.time() - t0, cpu_seconds=time.process_time() - c0, error=""))
                    deltas[(name, gm, space, r)] = res["delta"].astype(np.float32)
    return rows, deltas
