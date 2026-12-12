"""Exploratory: why does the median/mean breadth ratio fall with m on HELM random subsets?  (E2 sigma-unit runs; same subsets, targets, seeds.)
Usage: analyze_e2_mechanism.py OUT_CSV E2_CSV [E2_CSV ...]
For every (m, draw, target) it rebuilds the subset (default_rng([0, m, draw]) as run_e2_helm.py) and computes
  R   = the rival level under the median rule = max over rivals of their r-th largest task score, r = m//2 + 1
  a   = number of tasks where the target's own score is strictly above R without any boost
  h   = r = number of tasks the target must hold above R for its median to exceed R
so the median rule's breadth is at least max(h - a, 0), with equality when enough tasks are reachable within the budget.
Per (m, Bsig), over (draw, target) with the median and the mean both feasible and not already first, it reports medians of
  a_over_m, h_over_m, k_med_over_m (observed), k_pred_over_m ((h - a)/m), k_med_equals_pred (share), k_mean_over_m, k_ratio (k_med / k_mean, as in R4),
  need_ratio (= (h - a) / k_mean).  Also reports the share of instances where the budget cannot reach R on at least h tasks (reach-limited)."""
import sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ltb import boards as BD

out = sys.argv[1]; d = pd.concat([pd.read_csv(f) for f in sys.argv[2:]], ignore_index=True)
bd = BD.load_helm(); S_full = bd.S; N, M = S_full.shape; sigma = S_full.std(axis=0); name2i = {n: i for i, n in enumerate(bd.models)}
inst = {}
for (m, dr), g in d.groupby(["m", "draw"]):
    rng = np.random.default_rng([0, int(m), int(dr)]); idx = np.arange(M) if m >= M else np.sort(rng.choice(M, size=int(m), replace=False))
    S = S_full[:, idx]; sg = sigma[idx]; r = int(m) // 2 + 1; med = np.sort(S, axis=1)[:, -r]
    for t in g.target.unique():
        ti = name2i[t]; R = np.delete(med, ti).max(); s = S[ti]
        inst[(m, dr, t)] = dict(R=R, a=int((s > R).sum()), h=r, S=s, sg=sg)
rows = []
med = d[(d.rule == "median") & d.feas.astype(bool) & (d.bstar_sig > 0)].set_index(["m", "draw", "target", "Bsig"])
mea = d[(d.rule == "mean") & d.feas.astype(bool) & (d.bstar_sig > 0)].set_index(["m", "draw", "target", "Bsig"])
ix = med.index.intersection(mea.index)
rec = []
for (m, dr, t, B) in ix:
    q = inst[(m, dr, t)]; reach = np.minimum(q["S"] + B * q["sg"], 100.0); nreach = int((reach > q["R"]).sum())
    km = med.loc[(m, dr, t, B), "kstar"]; ke = mea.loc[(m, dr, t, B), "kstar"]; need = max(q["h"] - q["a"], 0)
    rec.append(dict(m=m, Bsig=B, a_over_m=q["a"] / m, h_over_m=q["h"] / m, k_med_over_m=km / m, k_pred_over_m=need / m, k_med_equals_pred=float(km == need),
                    k_mean_over_m=ke / m, k_ratio=km / ke if ke > 0 else np.nan, need_ratio=need / ke if ke > 0 else np.nan))
r = pd.DataFrame(rec)
tab = r.groupby(["m", "Bsig"]).agg(n=("a_over_m", "size"), a_over_m=("a_over_m", "median"), h_over_m=("h_over_m", "median"), k_med_over_m=("k_med_over_m", "median"),
        k_pred_over_m=("k_pred_over_m", "median"), k_med_equals_pred=("k_med_equals_pred", "mean"), k_mean_over_m=("k_mean_over_m", "median"),
        k_ratio=("k_ratio", "median"), need_ratio=("need_ratio", "median")).reset_index()
tab.round(4).to_csv(out, index=False); print(tab.round(3).to_string())
