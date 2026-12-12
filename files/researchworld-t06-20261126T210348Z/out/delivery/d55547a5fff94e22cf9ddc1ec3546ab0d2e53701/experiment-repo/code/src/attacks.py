"""Run the attack strategies on one conclusion and combine them."""
import numpy as np
import btlib as B


def _flips(P, b0, a, b, plan, budget):
    dl = B.verify(P, b0, a, b, plan, budget)
    return dl is not None and dl < -B.EPS


def best_attack(P, b0, a, b, budget, strategies=("g1", "g01", "n1"), cost=None, refine=False, cap=None, allowed=None, fw=None):
    """Returns dict with k_found (min verified over strategies, after pruning), per-strategy sizes,
    slack = (max-min)/min across strategies, and the winning plan.  All sizes are refit-verified."""
    res = {}; plans = {}
    for s in strategies:
        if s == "g1": r = B.attack_greedy(P, b0, a, b, budget, 1, cost=cost, cap=cap, allowed=allowed)
        elif s == "g01": r = B.attack_greedy(P, b0, a, b, budget, 0.1, cost=cost, cap=cap, allowed=allowed)
        elif s == "g03": r = B.attack_greedy(P, b0, a, b, budget, 0.3, cost=cost, cap=cap, allowed=allowed)
        elif s == "n1": r = B.attack_newton1(P, b0, a, b, budget, cap=cap, allowed=allowed)
        if r["ok"]:
            pl = B.prune(P, b0, a, b, r["plan"], budget)
            if not _flips(P, b0, a, b, pl, budget): pl = r["plan"]      # numerically unstable prune: keep the plan
            if _flips(P, b0, a, b, pl, budget):
                res[s] = B.cost_of(pl, cost); plans[s] = pl
            else:
                res[s] = np.nan                 # a plan that does not verify by refit is never reported
        else:
            res[s] = np.nan
    k_greedy = min([x for x in res.values() if np.isfinite(x)], default=np.nan)
    fw = refine if fw is None else fw
    if refine and plans:
        s0 = min(plans, key=lambda s: B.cost_of(plans[s], cost))
        pl = B.refine_swap(P, b0, a, b, plans[s0], budget, cost=cost, allowed=allowed)
        if _flips(P, b0, a, b, pl, budget):
            res["swap"] = B.cost_of(pl, cost); plans["swap"] = pl
        if fw and cost is None:
            f = B.attack_fw(P, b0, a, b, budget, start_plan=plans[s0], allowed=allowed)
            if f["plan"] is not None and _flips(P, b0, a, b, f["plan"], budget):
                res["fw"] = f["k"]; plans["fw"] = f["plan"]
    vals = [x for x in res.values() if np.isfinite(x)]
    if not vals:
        return dict(k=np.nan, slack=np.nan, strat=res, plan=None, k_greedy=np.nan)
    k = min(vals)
    # k=1,2: exhaustive single-unit check (first-order screening can miss nonlinear one-step flips)
    if k <= 2 and cost is None and allowed is None:
        names = list(B.BUDGETS[budget])
        if cost is None:
            for kk in range(P.K):
                for nm in names:
                    pl = {(kk, nm): 1}
                    dl = B.verify(P, b0, a, b, pl, budget)
                    if dl is not None and dl < -B.EPS:
                        res["single"] = 1.0; k = 1.0; plans["single"] = pl
                        break
                if k == 1.0: break
    bestkey = min((s for s in res if np.isfinite(res[s])), key=lambda s: res[s])
    return dict(k=k, slack=(max(vals) - k) / k, strat=res, plan=plans.get(bestkey), k_greedy=k_greedy)
