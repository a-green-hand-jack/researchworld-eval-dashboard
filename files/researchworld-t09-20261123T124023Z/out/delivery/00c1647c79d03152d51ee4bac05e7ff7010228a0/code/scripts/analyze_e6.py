"""C5 / Table 1: mechanism x method map (grid e6). RMSE of each estimator against the exact GATE, split into bias and sd, with bootstrap CIs, and the sign-error rate.
python3 scripts/analyze_e6.py [raw.parquet] -> results/summary/e6_cells.csv (cell x estimator), e6_table.csv (mechanism x graph family x estimator, cells pooled)
Cell = (graph kind, graph parameters, mechanism tag, design p). Bootstrap: replicates resampled with replacement within each cell (B=1000, seed 0); a pooled row averages the cell MSEs of its
cells (equal weight per cell) before the square root, and its bootstrap resamples within every cell it pools. Sign error: share of replicates whose estimate has the opposite sign to the
GATE (an estimate of exactly 0 counts as an error); the GATE of every e6 cell is positive."""
import sys
import numpy as np
import pandas as pd

src = sys.argv[1] if len(sys.argv) > 1 else "results/raw/e6.parquet"
raw = pd.read_parquet(src)
EST = [c for c in ["DM", "HAJEK", "HAJEK-r0.25", "HT", "REG-L", "REG-Lc", "REG-Q", "REG-G", "REG-O", "REG-GBM", "REG-GCN"] if c in raw.columns]
KEY = [c for c in ["graph.kind", "graph.n", "graph.d", "graph.q", "graph.kw.mu", "tag", "design.p", "design.kind"] if c in raw.columns]
for c in KEY:
    if raw[c].dtype.kind in "fi":
        raw[c] = raw[c].fillna(-1.0)  # real graphs have no d / n key: NaN keys would be dropped by groupby
raw["graph"] = raw["graph.kind"]
if "HT" in raw.columns:  # HT is undefined when no unit reaches an extreme exposure (the grid stores 0 then)
    raw.loc[(raw["n_exp1"] == 0) | (raw["n_exp0"] == 0), "HT"] = np.nan
B = 1000
rng = np.random.default_rng(0)


def cell_rows():
    rows = []
    for k, g in raw.groupby(KEY, dropna=False):
        tau = g["tau"].to_numpy()
        for m in EST:
            e = g[m].to_numpy(dtype=float)
            ok = np.isfinite(e)
            if ok.sum() < 5:
                continue
            err = (e - tau)[ok]
            bias = err.mean(); sd = err.std(ddof=1)
            idx = rng.integers(0, len(err), (B, len(err)))
            bs = err[idx]
            rm = np.sqrt((bs ** 2).mean(1))
            rows.append(dict(zip(KEY, k), est=m, n=int(ok.sum()), n_nan=int((~ok).sum()), tau=tau.mean(), bias=bias, sd=sd, rmse=np.sqrt(bias ** 2 + sd ** 2 * (len(err) - 1) / len(err)),
                             rmse_lo=np.quantile(rm, .025), rmse_hi=np.quantile(rm, .975), bias_se=sd / np.sqrt(len(err)),
                             sign_err=float((np.sign(e[ok]) != np.sign(tau[ok])).mean())))
    return pd.DataFrame(rows)


cells = cell_rows()
cells["graph"] = cells["graph.kind"]
cells.to_csv("results/summary/e6_cells.csv", index=False)

# pooled table: mechanism x graph family x estimator
rows = []
for (gr, tg, m), sub in cells.groupby(["graph", "tag", "est"]):
    # point estimates from the cell moments
    bias2 = (sub["bias"] ** 2).mean(); var = (sub["sd"] ** 2 * (sub["n"] - 1) / sub["n"]).mean()  # same RMSE definition as e6_cells.csv (sd with ddof=1 rescaled)
    # bootstrap within every pooled cell
    bs_tot = np.zeros(B); bs_b = np.zeros(B); bs_v = np.zeros(B)
    for _, r in sub.iterrows():
        g = raw
        for c in KEY:
            g = g[g[c] == r[c]]  # keys were sentinel-filled above, so == is safe
        e = g[m].to_numpy(dtype=float); tau = g["tau"].to_numpy(); ok = np.isfinite(e); err = (e - tau)[ok]
        idx = rng.integers(0, len(err), (B, len(err))); bs = err[idx]
        mu = bs.mean(1); v = bs.var(1, ddof=1)
        bs_b += mu ** 2 / len(sub); bs_v += v * (len(err) - 1) / len(err) / len(sub); bs_tot += (mu ** 2 + v * (len(err) - 1) / len(err)) / len(sub)
    rows.append(dict(graph=gr, tag=tg, est=m, n_cells=len(sub), bias_rms=np.sqrt(bias2), sd_rms=np.sqrt(var), rmse=np.sqrt(bias2 + var),
                     rmse_lo=np.quantile(np.sqrt(bs_tot), .025), rmse_hi=np.quantile(np.sqrt(bs_tot), .975),
                     bias_rms_lo=np.quantile(np.sqrt(bs_b), .025), bias_rms_hi=np.quantile(np.sqrt(bs_b), .975),
                     sd_rms_lo=np.quantile(np.sqrt(bs_v), .025), sd_rms_hi=np.quantile(np.sqrt(bs_v), .975),
                     sign_err=(sub["sign_err"] * sub["n"]).sum() / sub["n"].sum(), n_nan=int(sub["n_nan"].sum())))
tab = pd.DataFrame(rows)
tab["rank_in_row"] = tab.groupby(["graph", "tag"])["rmse"].rank()
tab.to_csv("results/summary/e6_table.csv", index=False)
print(len(cells), "cell x estimator rows;", len(tab), "table rows")

# exposure counts: HT is undefined and HAJEK / HAJEK-r* fall back to the plain arm mean (= DM) for an arm with no exposed unit
ex = raw.assign(empty_arm=(raw["n_exp1"] == 0) | (raw["n_exp0"] == 0)).groupby(["graph", "tag"]).agg(
    n_exp1=("n_exp1", "mean"), n_exp0=("n_exp0", "mean"), share_empty_arm=("empty_arm", "mean")).reset_index()
ex.to_csv("results/summary/e6_exposure.csv", index=False)
