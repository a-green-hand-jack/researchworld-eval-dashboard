"""Tables for the P3 adaptivity test from the raw runs of p3_adapt.py.
tables/p3_delta.csv: per (proc, n, psi, phi, rho, rounds): K, reported/fresh/delta means with the replication interval (`*_mc_lo/hi`: normal interval over the
  independent worlds; every replication draws a NEW world (questions and search), so this interval already contains question sampling; there is no
  pool-level interval in this arm), the sd of delta, and for chain rows the components:
    selection_rs   = Delta of the matched-K random-search control (proc 'rs', phi = 0 cell)
    ratchet        = Delta(chain, phi = 0) - Delta(rs)           (adaptive hill climb on exchangeable noise only)
    failure_cond   = Delta(chain, phi, rho) - Delta(chain, phi = 0)   (excess of failure-conditioned proposals over the noise-only chain)
  each with an independent-samples normal interval.
tables/p3_protocols.csv: per (n, psi, phi, rho, rounds, protocol): coverage (+ Wilson interval and the MC SE of the coverage), bias = mean(est - target), rmse,
  mean interval width, mean fresh target, n_reps. R2 = search on half of S, report on the other half; its target is the fresh accuracy of ITS delivered config.
Usage: p3_summary.py OUTDIR REPS.parquet PROTOCOLS.parquet   (the packed files of p3_pack.py: results/cases/p3_adapt_reps.parquet, p3_adapt_protocols.parquet)"""
import sys, numpy as np, pandas as pd
from scipy.stats import norm
out = sys.argv[1]
R = pd.read_parquet(sys.argv[2]); P = pd.read_parquet(sys.argv[3])
for c in ["phi", "rho", "psi"]: R[c] = R[c].astype(float).round(6); P[c] = P[c].astype(float).round(6)     # float32 -> the decimal grid values
for c in ["reported", "fresh", "delta"]: R[c] = R[c].astype(float)
R["proc"] = R["proc"].astype(str); P["proc"] = P["proc"].astype(str); P["protocol"] = P["protocol"].astype(str)
P = P.merge(R[R.proc == "chain"][["n", "phi", "rho", "psi", "rep", "rounds", "K", "fresh"]], on=["n", "phi", "rho", "psi", "rep", "rounds"], how="left")
P["target"] = P.target.fillna(P.fresh).astype(float); P["lo"] = P.est - P.hw; P["hi"] = P.est + P.hw     # target = fresh accuracy of the delivered config (R2: of its own)
K_ = ["proc", "n", "psi", "phi", "rho", "rounds"]


def mci(x):
    m = x.mean(); se = x.std(ddof=1) / np.sqrt(len(x)); return m, m - 1.96 * se, m + 1.96 * se, se


rows = []
for k, g in R.groupby(K_):
    m, lo, hi, se = mci(g.delta); rm, rlo, rhi, _ = mci(g.reported); fm, flo, fhi, _ = mci(g.fresh)
    rows.append(dict(zip(K_, k), K=int(g.K.iloc[0]), n_reps=len(g), reported=rm, reported_mc_lo=rlo, reported_mc_hi=rhi, fresh=fm, fresh_mc_lo=flo, fresh_mc_hi=fhi,
                     delta_mean=m, delta_mc_lo=lo, delta_mc_hi=hi, delta_se=se, delta_sd=g.delta.std(ddof=1)))
T = pd.DataFrame(rows)
rs = T[T.proc == "rs"].set_index(["n", "psi", "rounds"])
ch0 = T[(T.proc == "chain") & (T.phi == 0)].set_index(["n", "psi", "rounds"])
for col in ["selection_rs", "ratchet", "failure_cond"]: T[col] = np.nan; T[col + "_mc_lo"] = np.nan; T[col + "_mc_hi"] = np.nan


def put(i, col, v, se): T.loc[i, [col, col + "_mc_lo", col + "_mc_hi"]] = [v, v - 1.96 * se, v + 1.96 * se]


for i, r in T[T.proc == "chain"].iterrows():
    key = (r.n, r.psi, r.rounds)
    if key in rs.index and key in ch0.index:
        a, b = rs.loc[key], ch0.loc[key]
        put(i, "selection_rs", a.delta_mean, a.delta_se)
        put(i, "ratchet", b.delta_mean - a.delta_mean, np.hypot(a.delta_se, b.delta_se))
        put(i, "failure_cond", r.delta_mean - b.delta_mean, np.hypot(r.delta_se, b.delta_se))
T.to_csv(out + "/p3_delta.csv", index=False)

P["err"] = P.est - P.target; P["cov"] = ((P.lo <= P.target) & (P.target <= P.hi)).astype(float); P["w"] = P.hi - P.lo
rows = []
for k, g in P.groupby(["n", "psi", "phi", "rho", "rounds", "protocol"]):
    c = g["cov"].mean(); n = len(g); z = 1.96
    wl = (c + z * z / (2 * n) - z * np.sqrt(c * (1 - c) / n + z * z / (4 * n * n))) / (1 + z * z / n)
    wh = (c + z * z / (2 * n) + z * np.sqrt(c * (1 - c) / n + z * z / (4 * n * n))) / (1 + z * z / n)
    b, blo, bhi, _ = mci(g.err)
    mse, mlo, mhi, _ = mci(g.err ** 2)
    rows.append(dict(zip(["n", "psi", "phi", "rho", "rounds", "protocol"], k), K=int(g.K.iloc[0]), n_reps=n, coverage=c, cov_mc_lo=wl, cov_mc_hi=wh, cov_mc_se=np.sqrt(c * (1 - c) / n),
                     bias=b, bias_mc_lo=blo, bias_mc_hi=bhi, rmse=np.sqrt(mse), rmse_mc_lo=np.sqrt(max(mlo, 0)), rmse_mc_hi=np.sqrt(mhi), width=g.w.mean(), fresh_delivered=g.target.mean()))
pd.DataFrame(rows).to_csv(out + "/p3_protocols.csv", index=False)
print("p3_delta", len(T), "p3_protocols", len(rows))
