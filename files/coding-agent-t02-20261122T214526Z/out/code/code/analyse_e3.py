"""E3: random-label memorization capacity vs true-label fit boundary. Writes tables/e3_*.csv and figures/fig_e3.pdf."""
import os
import numpy as np, pandas as pd
from common import load, RES
from stats import *

OUT = os.path.join(RES, "tables"); FIG = os.path.join(RES, "..", "figures")
r = load("e3_capacity")
t = load("e1_width_data")
p = 53
assert (r.labels == "random").all()
assert len(r) == 120, len(r)
cnt = r.groupby(["d", "n_train"]).size(); assert (cnt == 5).all() and len(cnt) == 24
# null check: held-out accuracy on random labels must sit at chance (1/p)
null_val = r.final_val.mean()
print("random-label held-out acc mean %.4f (chance %.4f), max %.4f" % (null_val, 1 / p, r.final_val.max()))
assert r.final_val.max() < 0.06 and abs(null_val - 1 / p) < 0.005

def cell(g): return dict(runs=len(g), fit_rate=g.fit.mean(), Ttrain_med=cens_median(g.T_train), final_train=g.final_train.mean())
cr = pd.DataFrame([dict(kind="random", d=d, n_train=n, **cell(g)) for (d, n), g in r.groupby(["d", "n_train"])])
ct = pd.DataFrame([dict(kind="true", d=d, n_train=n, **cell(g)) for (d, n), g in t.groupby(["d", "n_train"]) if d in (8, 12, 16, 24)])
tab = pd.concat([cr, ct]).sort_values(["kind", "d", "n_train"])
tab.to_csv(os.path.join(OUT, "e3_fit_rates.csv"), index=False)
print(tab.pivot_table(index=["kind", "d"], columns="n_train", values="fit_rate").round(2).to_string())

# bracket of the 50%-fit boundary in parameters, per n and kind: the boundary lies in (N_lo, N_hi] where N_hi is the first grid width with
# fit rate >= 0.5 after which all larger grid widths also have rate >= 0.5, and N_lo is the next smaller grid width (0 if none).
DS = [8, 12, 16, 24]
Nof = {d: int(r[r.d == d].N.iloc[0]) for d in DS}
rows = []
for n in [702, 1123, 1404, 1966]:
    for kind in ["random", "true"]:
        rate = {d: tab[(tab.kind == kind) & (tab.d == d) & (tab.n_train == n)].fit_rate.iloc[0] for d in DS}
        hi = next((d for d in DS if all(rate[e] >= 0.5 for e in DS if e >= d)), None)
        lo = max(DS) if hi is None else max([e for e in DS if e < hi], default=None)
        rows.append(dict(kind=kind, n_train=n, rates=str([round(rate[d], 2) for d in DS]),
                         d_hi=hi, N_hi=Nof[hi] if hi else np.inf, N_lo=Nof[lo] if lo else 0))
br = pd.DataFrame(rows)
br.to_csv(os.path.join(OUT, "e3_brackets.csv"), index=False)
print(br.to_string())
rows = []
for n in [702, 1123, 1404, 1966]:
    a = br[(br.kind == "random") & (br.n_train == n)].iloc[0]; b = br[(br.kind == "true") & (br.n_train == n)].iloc[0]
    rows.append(dict(n_train=n, ratio_min=a.N_lo / b.N_hi, ratio_max=a.N_hi / b.N_lo if b.N_lo > 0 else np.inf))
ratio = pd.DataFrame(rows); ratio.to_csv(os.path.join(OUT, "e3_ratio_bounds.csv"), index=False)
print(ratio.to_string())

# ---- gate check: cells (n, d) below the random-label capacity (random-label fit rate < 0.5) versus above it: do true-label runs fit and delay?
rows = []
for n in [702, 1123, 1404, 1966]:
    for d in [8, 12, 16, 24]:
        gr = r[(r.n_train == n) & (r.d == d)]; gt = t[(t.n_train == n) & (t.d == d)]
        rows.append(dict(n_train=n, d=d, N=int(gt.N.iloc[0]), rand_fit=gr.fit.mean(), true_fit=gt.fit.mean(), true_gen=gt.gen.mean(),
                         true_Ttrain=cens_median(gt.T_train), true_Tval=cens_median(gt.T_val), true_rho_med=np.nanmedian(gt.logratio) if gt.gen.any() else np.nan,
                         below_capacity=bool(gr.fit.mean() < 0.5)))
gate = pd.DataFrame(rows); gate.to_csv(os.path.join(OUT, "e3_gate.csv"), index=False)
print(gate.round(2).to_string())

# ---- derived quantities used in the text: random-label capacity per parameter, bracket-implied log-log slopes
rows = []
for d in [12, 16, 24]:
    g = tab[(tab.kind == "random") & (tab.d == d)].sort_values("n_train")
    ok = g[g.fit_rate >= 0.5]; bad = g[(g.fit_rate < 0.5) & (g.n_train > ok.n_train.max())]
    lo, hi = int(ok.n_train.max()), int(bad.n_train.min())
    rows.append(dict(d=d, N=Nof[d], n_fit_max=lo, n_fail_min=hi, per_param_lo=lo / Nof[d], per_param_hi=hi / Nof[d],
                     bits_lo=lo / Nof[d] * np.log2(53), bits_hi=hi / Nof[d] * np.log2(53)))
cap = pd.DataFrame(rows); cap.to_csv(os.path.join(OUT, "e3_capacity_per_param.csv"), index=False); print(cap.round(3).to_string())
n1, n2 = 702, 1966
rows = []
for kind in ["random", "true"]:
    b1 = br[(br.kind == kind) & (br.n_train == n1)].iloc[0]; b2 = br[(br.kind == kind) & (br.n_train == n2)].iloc[0]
    lo = max(0.0, np.log(b2.N_lo / b1.N_hi)) / np.log(n2 / n1) if b2.N_lo > 0 else 0.0
    hi = np.log(b2.N_hi / b1.N_lo) / np.log(n2 / n1) if np.isfinite(b2.N_hi) and b1.N_lo > 0 else np.inf
    rows.append(dict(kind=kind, n1=n1, n2=n2, slope_lo=lo, slope_hi=hi))
sl = pd.DataFrame(rows); sl.to_csv(os.path.join(OUT, "e3_bracket_slopes.csv"), index=False); print(sl.round(2).to_string())
