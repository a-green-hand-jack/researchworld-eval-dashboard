"""E4 summary: raw arrays results/raw/e4/*.npz -> results/e4_spectrum.csv (one row per predictor, learner, cell) and
results/e4_verdict.csv (C3 statistics, DESIGN v2-C).
Columns of e4_spectrum.csv: name, pool, predictor, distortion, kind, learner, n, N, R, primary (1 = primary cell of the pool),
ratio_measured = mean_r(w_pool_L / w_ppipp) (paired, rep is the unit; z-layer), ci99_lo/hi, coverage_pool, coverage_ppipp (Wilson 95% lo),
valid, valid_ppipp, width_claim_ok, ratio_vs_free (+ci99, valid_ppipp_free, ratio_predicted_oracle_vs_free: the same against unclipped PPI++, which separates the clip fix from the recalibration gain), ratio_predicted_oracle (= e4_predictions.csv:predicted_ratio_vs_ppipp, population ratio before the
cost of learning), ratio_predicted_learned (includes the first-order cost of learning; both predictions committed before any E4 interval
run: commit 95ce531), vr_over_sigma2, predicted_before_run.
Predictions exist for L in {spline, add}; iso and affine rows have none (affine is the control: expected ratio ~1).
Usage: python3 scripts/summarize_e4.py [RAWDIR]"""
import sys, os, glob, csv
import numpy as np, pandas as pd
from scipy import stats
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from summarize_e3 import wilson, Z99

raw = sys.argv[1] if len(sys.argv) > 1 else "results/raw/e4"
cells = pd.read_csv("results/e4_cells.csv"); pred = pd.read_csv("results/e4_predictions.csv"); pr = pd.read_csv("results/e4_predictors.csv")
meta = pr.set_index("name")
PRED_COMMIT = "95ce531"


def kind(pool, dist):
    if dist == "affine": return "control_affine"
    if dist in ("exp", "tanh", "cube"): return "distorted"
    return "shifted" if pool.endswith("_shift") else "well_specified"


rows = []
for fn in sorted(glob.glob(f"{raw}/e4_*.npz")):
    z = np.load(fn); names = list(z["names"]); n, N = int(z["n"]), int(z["N"]); truth = float(z["truth"])
    ds = os.path.basename(fn)[3:].split(f"_{n}_{N}_")[0]  # predictor name without e4_
    R = z["theta"].shape[0]; ip = names.index("ppipp"); ifr = names.index("ppipp_free")
    lo, hi = z["lo_z"], z["hi_z"]; w = hi - lo; cov = (lo <= truth) & (truth <= hi)
    clo_p = wilson(cov[:, ip].sum(), R)[0]; clo_f = wilson(cov[:, ifr].sum(), R)[0]
    for j, m in enumerate(names):
        if not m.startswith("pool_"): continue
        L = m[5:]; ratio = w[:, j] / w[:, ip]; se = ratio.std(ddof=1) / np.sqrt(R)
        rf = w[:, j] / w[:, ifr]; sef = rf.std(ddof=1) / np.sqrt(R)
        k = cov[:, j].sum(); clo = wilson(k, R)[0]
        pool_name, pred_name, dist = meta.loc[ds, "pool"], meta.loc[ds, "predictor"], meta.loc[ds, "distortion"]
        p = pred[(pred.name == ds) & (pred.learner == L) & (pred.n == n) & (pred.N == N)]
        rows.append(dict(name=ds, pool=pool_name, predictor=pred_name, distortion=dist, kind=kind(pool_name, dist), learner=L, n=n, N=N, R=R,
                         ratio_measured=ratio.mean(), ci99_lo=ratio.mean() - Z99 * se, ci99_hi=ratio.mean() + Z99 * se,
                         ratio_vs_free=rf.mean(), ci99_lo_vs_free=rf.mean() - Z99 * sef, ci99_hi_vs_free=rf.mean() + Z99 * sef,
                         valid_ppipp_free=int(clo_f >= 0.94), ratio_predicted_oracle_vs_free=float(p.predicted_ratio_vs_free.iloc[0]) if len(p) else np.nan,
                         coverage_pool=k / R, cov_lo_pool=clo, coverage_ppipp=cov[:, ip].mean(), cov_lo_ppipp=clo_p,
                         valid=int(clo >= 0.94), valid_ppipp=int(clo_p >= 0.94), width_claim_ok=int(clo >= 0.94 and clo_p >= 0.94),
                         ratio_predicted_oracle=float(p.predicted_ratio_vs_ppipp.iloc[0]) if len(p) else np.nan,
                         ratio_predicted_learned=float(p.ratio_learned_pred.iloc[0]) if len(p) else np.nan,
                         vr_over_sigma2=float(meta.loc[ds, "Vr_over_sigma2_add3" if L == "add" else "Vr_over_sigma2_spline3"]),
                         predicted_before_run=PRED_COMMIT if len(p) else ""))
s = pd.DataFrame(rows)
keys = s[["name", "learner", "n", "N"]].apply(tuple, axis=1)
assert not keys.duplicated().any(), "duplicate (name, learner, n, N)"
# primary cell per pool: (1000,10000) where the pool allows it (M >= 44000), else (300,3000); wine_in only has (100,300)
have = cells.assign(pool=cells.dataset.str[3:].map(lambda x: meta.loc[x, "pool"]))
prim = {}
for pool, g in have.groupby("pool"):
    for nn, NN in ((1000, 10000), (300, 3000), (100, 300)):
        if ((g.n == nn) & (g.N == NN)).any(): prim[pool] = (nn, NN); break
s["primary"] = [int(prim.get(r.pool) == (r.n, r.N)) for r in s.itertuples()]
s.to_csv("results/e4_spectrum.csv", index=False)

# ---- C3 verdict (DESIGN v2-C): primary cell, predictors valid in both arms
out = []
rng = np.random.default_rng(20261208)
for L in ("spline", "add"):
    g = s[(s.primary == 1) & (s.learner == L) & (s.width_claim_ok == 1) & s.ratio_predicted_oracle.notna() & (s.kind != "control_affine")]
    if len(g) < 5: out.append(dict(learner=L, statistic="n_predictors_valid", value=len(g))); continue
    x, y = np.log(g.ratio_predicted_oracle.values), np.log(g.ratio_measured.values)
    r = np.corrcoef(x, y)[0, 1]
    bs = [np.corrcoef(x[i], y[i])[0, 1] for i in (rng.integers(0, len(g), len(g)) for _ in range(2000))]
    xl = np.log(g.ratio_predicted_learned.values); rl = np.corrcoef(xl, y)[0, 1]
    out += [dict(learner=L, statistic="n_predictors_valid", value=len(g)),
            dict(learner=L, statistic="pearson_r_log_oracle", value=r, lo=np.nanpercentile(bs, 2.5), hi=np.nanpercentile(bs, 97.5)),
            dict(learner=L, statistic="pearson_r_log_learned", value=rl),
            dict(learner=L, statistic="mean_offset_measured_minus_oracle", value=float(np.mean(g.ratio_measured - g.ratio_predicted_oracle))),
            dict(learner=L, statistic="mean_offset_measured_minus_learned", value=float(np.mean(g.ratio_measured - g.ratio_predicted_learned))),
            dict(learner=L, statistic="C3a_falsified_r_below_0.9", value=int(r < 0.9)),
            dict(learner=L, statistic="C3b_gain_from_nothing(pred>=0.99, measured<=0.95)", value=int(((g.ratio_predicted_oracle >= 0.99) & (g.ratio_measured <= 0.95)).sum())),
            dict(learner=L, statistic="vs_unclipped_PPI++: mean_offset_measured_minus_oracle", value=float(np.mean(g.ratio_vs_free - g.ratio_predicted_oracle_vs_free))),
            dict(learner=L, statistic="vs_unclipped_PPI++: predictors with measured ratio<=0.95 (valid both arms)", value=int(((g.ratio_vs_free <= 0.95) & (g.valid_ppipp_free == 1)).sum())),
            dict(learner=L, statistic="predicted<=0.90_not_realised(measured>0.95)", value=int(((g.ratio_predicted_oracle <= 0.90) & (g.ratio_measured > 0.95)).sum()))]
pd.DataFrame(out).to_csv("results/e4_verdict.csv", index=False)
print(len(s), "spectrum rows"); print(pd.DataFrame(out).to_string())
