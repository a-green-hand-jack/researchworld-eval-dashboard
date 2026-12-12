"""E8 summary: shap.SamplingExplainer (live, run as published) against the table-engine arms on the same cell, instances and cost unit.
Cost = model rows passed per run (SamplingExplainer: counted; table arms: coalitions x m, m = 30 background rows).  Per cell and sample budget:
mean r1/r3/r5 over the first 30 instances with an instance-bootstrap 95% CI, rows, sec; and, per cell, the same read-outs of kshap_default, kshap_l1off,
covert_lee at x1 and perm at perm500 on the same 30 instances.  Writes results/e8_sampling_summary.csv.
usage: PYTHONPATH=. python3 scripts/summarize_e8.py"""
import glob, numpy as np, pandas as pd
rng = np.random.default_rng(0); M_BG = 30
def ci(v, B=2000):
    v = np.asarray(v, float); b = v[rng.integers(0, len(v), (B, len(v)))].mean(1); return np.percentile(b, [2.5, 97.5])
rows = []
for f in sorted(glob.glob("results/e8_sampling_*_s0.csv")):
    S = pd.read_csv(f); cell = S.cell.iloc[0]; nI = S.inst.nunique()
    S = S[S.inst < nI]
    T = pd.read_csv(f"results/tidy_{cell}_R20.csv"); T = T[T.inst < nI]
    for ns, G in S.groupby("nsamples"):
        r = dict(cell=cell, method="SamplingExplainer", setting=f"nsamples={ns}" + (" (shipped auto)" if ns == 1000 else ""), n_inst=G.inst.nunique(), rows=G.rows_per_run.mean(), sec=G.sec_per_run.mean())
        for k in (1, 3, 5):
            lo, hi = ci(G[f"r{k}"]); r.update({f"r{k}": G[f"r{k}"].mean(), f"r{k}_lo": lo, f"r{k}_hi": hi})
        rows.append(r)
    for arm, b in (("kshap_default", "x1"), ("kshap_l1off", "x1"), ("covert_lee", "x1"), ("perm", "perm500")):
        G = T[(T.arm == arm) & (T.budget == b)]
        r = dict(cell=cell, method=arm, setting=b, n_inst=G.inst.nunique(), rows=G.groupby("k").N.mean().iloc[0] * M_BG, sec=G.sec.mean())
        for k in (1, 3, 5):
            g = G[G.k == k].r; lo, hi = ci(g); r.update({f"r{k}": g.mean(), f"r{k}_lo": lo, f"r{k}_hi": hi})
        rows.append(r)
P = pd.DataFrame(rows); P.to_csv("results/e8_sampling_summary.csv", index=False)
pd.set_option("display.width", 200); print(P[["cell", "method", "setting", "n_inst", "rows", "r3", "r3_lo", "r3_hi"]].round(3).to_string())
