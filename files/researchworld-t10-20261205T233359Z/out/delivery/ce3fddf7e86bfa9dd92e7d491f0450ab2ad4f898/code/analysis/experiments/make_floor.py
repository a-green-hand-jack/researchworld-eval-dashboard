"""results/floor.csv: the oracle floor against PPI++ (and PPI) from pool/population functionals, one row per (dataset, estimand, level, n, N),
with the simulated CalPPI/PPI++ ratio of the same cell next to it where the cell was run.

usage: make_floor.py        (reads e2_floor / floor_mean_pool / oracle_quantile, cells.txt, paired.csv, gap_estimate.csv in results/)
Predicted (asymptotic, oracle control g* = E[psi|f] known): floor/PPI++ = sqrt((1 - kappa eta2)/(1 - kappa r2)), kappa = N/(n+N);
r2 = squared correlation of psi with the PPI++ control (f for the mean, 1{f<=t} for a CDF value), eta2 = correlation ratio of psi on f.
calib_gap = 1 - predicted_ratio = the fraction of PPI++'s width that an oracle control could remove (pooling is not a separate term).
Simulated ratio: mean -> ratio of the standard deviations of the CalPPI and PPI++ estimates over the repetitions of the cell (gap_estimate.csv);
quantile -> ratio of mean widths, CalPPI over PPI++, same draws and primary interval rule (paired.csv).
simulated_width_ratio (mean and quantile): ratio of mean reported widths, CalPPI over PPI++, same draws (paired.csv); for the mean it differs from
simulated_ratio by how well each arm's reported se tracks its own spread (se_calibration.csv)."""
import os, sys, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from calppi.paths import RESULTS
from calppi.pools import SYNTH

HERE = os.path.dirname(os.path.abspath(__file__))
cells_run = collections.defaultdict(set)
for l in open(os.path.join(HERE, "cells.txt")):
    s, n, N, *_ = l.split()
    cells_run[s].add((int(n), int(N)))
mean_pool = pd.read_csv(os.path.join(RESULTS, "floor_mean_pool.csv"))
orc = pd.read_csv(os.path.join(RESULTS, "oracle_quantile.csv"))
paired = pd.read_csv(os.path.join(RESULTS, "paired.csv")) if os.path.exists(os.path.join(RESULTS, "paired.csv")) else None
gap = pd.read_csv(os.path.join(RESULTS, "gap_estimate.csv")) if os.path.exists(os.path.join(RESULTS, "gap_estimate.csv")) else None

rows = []
# --- mean, supplied sets (pool functionals; CI = bootstrap over the pool, e2_floor.py)
for r in mean_pool.itertuples():
    rows.append(dict(dataset=r.dataset, real_or_synthetic="real", estimand="mean", q_or_t=np.nan, setting=r.setting, n=np.nan, N=np.nan, kappa=r.kappa,
                     r2=r.r2, eta2=r.eta2, nonlinearity_index=r.nonlinearity_index, predicted_ratio=r.ratio_total, ratio_lo=r.ratio_lo, ratio_hi=r.ratio_hi,
                     ppipp_over_classical=r.ppipp_over_classical, ppi_over_ppipp=np.sqrt(r.var_ppi_rel / r.var_ppipp_rel)))
    s = r.setting
    if s.startswith("n="):
        a, b = s.split(",")
        rows[-1].update(n=int(a[2:]), N=int(b[2:]))
# --- quantiles: pool/population functionals at each (n, N) that was run for that source
for r in orc.itertuples():
    for (n, N) in sorted(cells_run.get(r.source, [])):
        kap = N / (n + N)
        vppi = (r.Vpsi - 2 * r.covpb + r.Vb) / n + r.Vb / N
        vppipp = r.Vpsi * (1 - kap * r.r2_t) / n
        rows.append(dict(dataset=r.source, real_or_synthetic="synthetic" if r.source in SYNTH or r.source.startswith("synth") else "real",
                         estimand="quantile", q_or_t=r.q, setting=f"n={n},N={N}", n=n, N=N, kappa=kap, r2=r.r2_t, eta2=r.eta2_t,
                         nonlinearity_index=(r.eta2_t - r.r2_t) / (1 - r.r2_t), predicted_ratio=np.sqrt((1 - kap * r.eta2_t) / (1 - kap * r.r2_t)),
                         ppipp_over_classical=np.sqrt(1 - kap * r.r2_t), ppi_over_ppipp=np.sqrt(vppi / vppipp)))
# --- mean, synthetic scenarios (exact moments)
from calppi.pools import get_source
for s in sorted(k for k in cells_run if k.startswith("synth") and not k.startswith("synthq")):
    mo = get_source(s).moments(None)
    for (n, N) in sorted(cells_run[s]):
        kap = N / (n + N)
        rows.append(dict(dataset=s, real_or_synthetic="synthetic", estimand="mean", q_or_t=np.nan, setting=f"n={n},N={N}", n=n, N=N, kappa=kap, r2=mo["r2"],
                         eta2=mo["eta2"], nonlinearity_index=(mo["eta2"] - mo["r2"]) / (1 - mo["r2"]),
                         predicted_ratio=np.sqrt((1 - kap * mo["eta2"]) / (1 - kap * mo["r2"])), ppipp_over_classical=np.sqrt(1 - kap * mo["r2"])))
df = pd.DataFrame(rows)
df["calib_gap"] = 1 - df.predicted_ratio
df["pool_part"] = np.nan
for c in ("simulated_ratio", "simulated_lo", "simulated_hi", "simulated_reps", "simulated_width_ratio", "simulated_width_lo", "simulated_width_hi"):
    df[c] = np.nan
if paired is not None and len(paired):
    P = paired[(paired.method == "calppi") & (paired.ref_method == "ppi++") & (paired.estimand == "quantile") & (paired.interval == "inversion_rearranged_nullvar")]
    P = P.set_index(["dataset", "q_or_t", "n", "N"])
    for i, r in df[df.estimand == "quantile"].iterrows():
        k = (r.dataset, r.q_or_t, r.n, r.N)
        m = P[(P.index.get_level_values(0) == k[0]) & np.isclose(P.index.get_level_values(1), k[1]) & (P.index.get_level_values(2) == k[2]) & (P.index.get_level_values(3) == k[3])]
        if len(m):
            m = m.iloc[0]
            df.loc[i, ["simulated_ratio", "simulated_lo", "simulated_hi", "simulated_reps"]] = [m.ratio_of_means, m.ratio_lo, m.ratio_hi, m.n_reps]
            df.loc[i, ["simulated_width_ratio", "simulated_width_lo", "simulated_width_hi"]] = [m.ratio_of_means, m.ratio_lo, m.ratio_hi]
if paired is not None and len(paired):
    PM = paired[(paired.method == "calppi") & (paired.ref_method == "ppi++") & (paired.estimand == "mean")].set_index(["dataset", "n", "N"])
    for i, r in df[(df.estimand == "mean") & df.n.notna()].iterrows():
        if (r.dataset, r.n, r.N) in PM.index:
            m = PM.loc[(r.dataset, r.n, r.N)]
            df.loc[i, ["simulated_width_ratio", "simulated_width_lo", "simulated_width_hi"]] = [m.ratio_of_means, m.ratio_lo, m.ratio_hi]
if gap is not None and len(gap):
    G = gap[(gap.method == "calppi") & (gap.ref_method == "ppi++")].set_index(["dataset", "n", "N"])
    for i, r in df[(df.estimand == "mean") & df.n.notna()].iterrows():
        if (r.dataset, r.n, r.N) in G.index:
            g = G.loc[(r.dataset, r.n, r.N)]
            df.loc[i, ["simulated_ratio", "simulated_lo", "simulated_hi", "simulated_reps"]] = [g.realised_sd_ratio, g.realised_sd_lo, g.realised_sd_hi, g.n_reps]
df.to_csv(os.path.join(RESULTS, "floor.csv"), index=False)
print("floor.csv", len(df), "rows;", int(df.simulated_ratio.notna().sum()), "with a simulated ratio")
