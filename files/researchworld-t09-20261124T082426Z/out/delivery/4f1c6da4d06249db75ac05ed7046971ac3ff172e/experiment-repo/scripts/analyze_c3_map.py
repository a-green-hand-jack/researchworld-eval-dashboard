"""C3 map (grids e12, e13): regression vs relaxed-exposure Hajek vs DM, paired bootstrap on the same draws.
e12: theta x p x d x kappa (step response).  Hajek delta in {0,.1,.25,.5,.75}; 'declared' = smallest delta with >= 50 expected
units per arm (netgate.summ.declared_delta, needs n, d, p only); 'oracle' = the delta with the smallest RMSE in the cell (uses the truth).
Errors are normalised by the outcome scale beta + gamma.  'win' = the 95% paired-bootstrap CI of RMSE(REG-L) - RMSE(competitor) is below 0.
Writes results/summary/c3_map.csv (e12, one row per cell x competitor), c3_map_summary.csv (win/tie/loss counts by theta), c3_map_grid.csv (one row per
theta x p x d x kappa: REG-L's outcome against DM / declared / oracle Hajek and the normalised RMSEs), c2_gamma_beta.csv (e13).
e13: fraction of the spillover recovered = (tau_hat - beta) / gamma = 1 + bias / gamma (DM: 0, a correct slope: 1)."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from netgate.summ import declared_delta  # noqa: E402

B = 400
rng = np.random.default_rng(0)
DELTAS = [0.0, 0.1, 0.25, 0.5, 0.75]
col = {0.0: "HAJEK", **{d: f"HAJEK-r{d:g}" for d in DELTAS[1:]}}


def paired(se2, names, ref, j, idx):
    diff = np.sqrt(np.nanmean(se2[:, names.index(ref)][idx], 1)) - np.sqrt(np.nanmean(se2[:, j][idx], 1))
    lo, hi = np.quantile(diff, [0.025, 0.975])
    return lo, hi, ("win" if hi < 0 else ("loss" if lo > 0 else "tie"))


def cell_rows(g, keys, deltas, scale, ests):
    d, p = keys["d"], keys["p"]
    err = {e: g[e] - g["tau"] for e in ests if e in g}
    for dl in deltas:
        err[f"H{dl:g}"] = g[col[dl]] - g["tau"]
    E = pd.DataFrame(err); names = list(E.columns)
    rm = np.sqrt((E ** 2).mean())
    dd = declared_delta(d, p, deltas=tuple(deltas)) if 0.0 in deltas else declared_delta(d, p, deltas=tuple(deltas))
    do = deltas[int(np.argmin([rm[f"H{x:g}"] for x in deltas]))]
    E["H-declared"] = E[f"H{dd:g}"]; E["H-oracle"] = E[f"H{do:g}"]
    names = list(E.columns); se2 = E.to_numpy() ** 2
    idx = rng.integers(0, len(g), (B, len(g)))
    out = []
    for j, nm in enumerate(names):
        if nm == "REG-L":
            continue
        lo, hi, oc = paired(se2, names, "REG-L", j, idx)
        out.append(dict(**keys, competitor=nm, rmse_norm_regL=float(np.sqrt(np.nanmean(se2[:, names.index("REG-L")])) / scale),
                        rmse_norm_comp=float(np.sqrt(np.nanmean(se2[:, j])) / scale), diff_norm_lo=lo / scale, diff_norm_hi=hi / scale,
                        outcome=oc, delta_declared=dd, delta_oracle=do, n_rep=len(g)))
    return out


# ---- e12: theta x delta ----
a = pd.read_parquet("results/raw/e12.parquet")
rows = []
for (th, p, d, kap), g in a.groupby(["out.theta", "design.p", "graph.d", "out.kappa"]):
    rows += cell_rows(g, dict(theta=th, p=p, d=d, kappa=kap), DELTAS, 2.0, ["REG-L", "REG-Q", "REG-O", "DM"])
m = pd.DataFrame(rows)
m["theta_rel"] = m.theta - (1 - m.delta_declared)        # step location relative to the lower edge of the relaxed treated exposure
m.to_csv("results/summary/c3_map.csv", index=False)
s = m[m.competitor.isin(["DM", "H-declared", "H-oracle", "REG-Q"])]
t1 = s.groupby(["competitor", "theta", "outcome"]).size().unstack(fill_value=0)
print(t1)
t2 = s.groupby(["competitor", "kappa", "outcome"]).size().unstack(fill_value=0)
print(t2)
w = m[m.competitor.isin(["DM", "H-declared", "H-oracle"])]
grid = w.pivot_table(index=["theta", "p", "d", "kappa"], columns="competitor", values="outcome", aggfunc="first").add_prefix("regL_vs_")
grid = grid.join(w[w.competitor == "DM"].set_index(["theta", "p", "d", "kappa"])[["rmse_norm_regL", "rmse_norm_comp"]].rename(columns={"rmse_norm_comp": "rmse_norm_DM"}))
for nm in ("H-declared", "H-oracle"):
    grid = grid.join(w[w.competitor == nm].set_index(["theta", "p", "d", "kappa"])[["rmse_norm_comp", "delta_declared" if nm == "H-declared" else "delta_oracle"]]
                     .rename(columns={"rmse_norm_comp": "rmse_norm_" + nm}))
grid.reset_index().to_csv("results/summary/c3_map_grid.csv", index=False)
t1.reset_index().assign(by="theta").to_csv("results/summary/c3_map_summary.csv", index=False)

# ---- e13: gamma / beta ----
b = pd.read_parquet("results/raw/e13.parquet")
rows = []
for (tag, gam, p, d), g in b.groupby(["tag", "out.gamma", "design.p", "graph.d"]):
    for e in ["DM", "REG-L", "REG-Q", "REG-O", "HAJEK-r0.25", "HAJEK-r0.5"]:
        err = (g[e] - g["tau"]).to_numpy()
        bias = float(np.nanmean(err)); rm = float(np.sqrt(np.nanmean(err ** 2)))
        rows.append(dict(mechanism=tag, gamma=gam, beta=2 - gam, ratio=gam / (2 - gam), p=p, d=d, est=e, bias=bias,
                         bias_se=float(np.nanstd(err, ddof=1) / np.sqrt(len(err))), rmse_norm=rm / 2.0,
                         frac_spill_recovered=1 + bias / gam, n_rep=len(g)))
c = pd.DataFrame(rows)
# paired comparison REG-L vs DM and vs relaxed Hajek (delta 0.25) per cell
pr = []
for (tag, gam, p, d), g in b.groupby(["tag", "out.gamma", "design.p", "graph.d"]):
    E = pd.DataFrame({e: g[e] - g["tau"] for e in ["REG-L", "DM", "HAJEK-r0.25", "HAJEK-r0.5"]}); names = list(E.columns); se2 = E.to_numpy() ** 2
    idx = rng.integers(0, len(g), (B, len(g)))
    for j, nm in enumerate(names):
        if nm != "REG-L":
            lo, hi, oc = paired(se2, names, "REG-L", j, idx)
            pr.append(dict(mechanism=tag, gamma=gam, p=p, d=d, competitor=nm, diff_norm_lo=lo / 2, diff_norm_hi=hi / 2, outcome=oc))
pr = pd.DataFrame(pr)
c = c.merge(pr.rename(columns={"competitor": "est", "outcome": "regL_vs_est", "diff_norm_lo": "regL_minus_est_lo", "diff_norm_hi": "regL_minus_est_hi"}),
            on=["mechanism", "gamma", "p", "d", "est"], how="left")
c.to_csv("results/summary/c2_gamma_beta.csv", index=False)
print(c[c.est.isin(["REG-L", "DM"])].pivot_table(index=["mechanism", "p", "d"], columns=["ratio", "est"], values="frac_spill_recovered").round(2))
print(pr.groupby(["competitor", "gamma", "outcome"]).size().unstack(fill_value=0))
