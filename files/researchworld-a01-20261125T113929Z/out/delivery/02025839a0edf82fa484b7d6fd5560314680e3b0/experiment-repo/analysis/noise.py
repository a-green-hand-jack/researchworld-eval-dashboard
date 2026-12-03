"""C6 noise: (i) how often is the status-quo first place statistically distinguishable; (ii) cost of a 'noise-aware' first place
(target aggregate must exceed the best rival by z_0.95 * sd of the difference under reported/binomial SEs), mean rule. Score space."""
import numpy as np, pandas as pd
from common import *
from src import solvers as V

Z95 = 1.6449


class NoisyInst(V.Inst):
    margin = 0.0

    def threshold(self, rule):
        return super().threshold(rule) + self.margin


def run(bn, B=400):
    b = board(bn); ar = arena(bn)
    w = np.array(ar.w) if ar.w is not None else np.full(ar.n, 1 / ar.n)
    rng = np.random.default_rng(SEED)
    top = ar.order[:20]
    firsts = np.zeros(20)
    # rank stability among the top-20 only (others cannot reach first by noise in our draws; checked on top-100 below)
    cand = ar.order[:100]
    for _ in range(B):
        S2 = np.clip(b.S[cand] + rng.standard_normal((len(cand), ar.n)) * b.se[cand], 0, 1)
        a = S2 @ w
        win = int(np.argmax(a))
        if win < 20:
            firsts[win] += 1
    p_first = firsts / B
    out = dict(board=bn, p_first_leader=float(p_first[0]), n_models_p_first_gt_5pct=int(np.sum(p_first > 0.05)),
               n_models_p_first_gt_1pct=int(np.sum(p_first > 0.01)))
    # leader vs runner-up difference significance
    l1, l2 = ar.order[0], ar.order[1]
    sd = np.sqrt(np.sum(w ** 2 * (b.se[l1] ** 2 + b.se[l2] ** 2)))
    out.update(z_leader_vs_runnerup=float((ar.official[l1] - ar.official[l2]) / sd))
    # noise-aware cost
    rows = []
    for t in ar.order[:100]:
        t = int(t)
        inst0 = V.Inst(ar.S, t, ar.sigma, np.ones(ar.n), gamma=2.0, space="score", r=1, cache=ar.cache)
        c0 = V.solve_mean(inst0, w)["cost"]
        m = inst0.threshold(("wm", tuple(w)))
        # rival at the threshold
        a = ar.agg(("wm", tuple(w))); a = np.where(np.arange(ar.M) == t, -np.inf, a); rv = int(np.argmax(a))
        sdd = np.sqrt(np.sum(w ** 2 * (b.se[t] ** 2 + b.se[rv] ** 2)))
        inst1 = NoisyInst(ar.S, t, ar.sigma, np.ones(ar.n), gamma=2.0, space="score", r=1, cache=ar.cache); inst1.margin = Z95 * sdd
        c1 = V.solve_mean(inst1, w)["cost"]
        rows.append(dict(target=t, status_rank=int(ar.status_rank[t]), cost=c0, cost_noise_aware=c1, margin=Z95 * sdd))
    df = pd.DataFrame(rows)
    out.update(median_cost=float(df.cost.median()), median_cost_noise_aware=float(df.cost_noise_aware.median()),
               median_ratio=float((df.cost_noise_aware / df.cost.clip(lower=1e-12)).median()), median_margin=float(df.margin.median()))
    return out, df


if __name__ == "__main__":
    res = []
    for bn in ("oll", "helm"):
        o, df = run(bn); res.append(o); df.to_csv(f"{ROOT}/results/tables/noise_{bn}.csv", index=False)
    r = pd.DataFrame(res); r.to_csv(f"{ROOT}/results/tables/noise_summary.csv", index=False); print(r.T)
