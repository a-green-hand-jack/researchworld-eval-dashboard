"""Aggregate E1, E3, E7, E9 raw files into results/*.csv (mean and 95% t-CI over replicates)."""
import glob, os, sys
import numpy as np, pandas as pd
from scipy import stats
raw, outp = "results/raw", "results"


def ci(x):
    x = np.asarray(x, float); x = x[np.isfinite(x)]
    if len(x) < 3: return np.nan
    return stats.t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x))


def agg(df, keys, cols):
    g = df.groupby(keys)
    out = g[cols].mean()
    h = g[cols].agg(ci)
    h.columns = [c + "_ci" for c in cols]
    r = out.join(h); r["R"] = g.size()
    return r.reset_index()

# ---- E1
fs = sorted(glob.glob(f"{raw}/e1_*_summary.csv"))
if fs:
    e1 = pd.concat([pd.read_csv(f) for f in fs])
    ncell = len(e1); e1["bonf_reject"] = e1.ks_p < 0.05 / ncell
    e1.to_csv(f"{outp}/e1_summary.csv", index=False)
    print("E1 cells", ncell, "KS rejections (uncorrected 0.05):", int((e1.ks_p < 0.05).sum()), " Bonferroni:", int(e1.bonf_reject.sum()))
# ---- E3
if os.path.exists(f"{raw}/e3_zero.csv.gz"):
    e3 = pd.read_csv(f"{raw}/e3_zero.csv.gz")
    a = agg(e3, ["tau", "delta", "method"], ["cov", "exc_all", "exc_min", "ws", "logvol", "vol_ok", "zero_frac"])
    a.to_csv(f"{outp}/e3_zero_audit.csv", index=False)
    rng_ = a.groupby(["tau", "method"]).agg(zero_frac=("zero_frac", "mean"), exc_min_range=("exc_min", lambda s: s.max() - s.min()),
                                              logvol_range=("logvol", lambda s: s.max() - s.min())).reset_index()
    rng_.to_csv(f"{outp}/e3_delta_range.csv", index=False)
# ---- E7
fs = sorted(glob.glob(f"{raw}/e7_*.csv.gz"))
if fs:
    e7 = pd.concat([pd.read_csv(f) for f in fs])
    a = agg(e7, ["family", "n_cal", "method"], ["cov", "exc_all", "exc_min", "ws"])
    v = e7.groupby(["family", "n_cal", "method"])["cov"].var().rename("cov_var").reset_index()
    a.merge(v).to_csv(f"{outp}/e7_smalln.csv", index=False)
# ---- E9
if os.path.exists(f"{raw}/e9_gap_vs_dispersion.csv.gz"):
    e9 = pd.read_csv(f"{raw}/e9_gap_vs_dispersion.csv.gz")
    agg(e9, ["family", "K", "par", "method"], ["cov", "exc_all", "exc_min", "exc_x", "exc_ent", "gap_all", "zero_frac"]).to_csv(f"{outp}/e9_gap_vs_dispersion.csv", index=False)
if os.path.exists(f"{raw}/e9_formula.csv"):
    f = pd.read_csv(f"{raw}/e9_formula.csv")
    f["err"] = f.cov_formula - f.cov_exact
    s = f.groupby(["K", "sigma"]).agg(max_abs_err=("err", lambda x: np.abs(x).max()), rmse=("err", lambda x: np.sqrt((x ** 2).mean())),
                                      gap_exact=("cov_exact", lambda x: np.abs(x - 0.9).max()), gap_formula=("cov_formula", lambda x: np.abs(x - 0.9).max())).reset_index()
    s.to_csv(f"{outp}/e9_formula_summary.csv", index=False)
    print(s.round(4).to_string())

# ---- E8 sensitivity: per (family, variant) excess gap of every method; H7-style contrast pw - oracle-best fixed
fs = sorted(glob.glob(f"{raw}/e8_*.csv.gz"))
if fs:
    e8 = pd.concat([pd.read_csv(f) for f in fs])
    agg(e8, ["family", "variant", "method"], ["cov", "exc_all", "exc_min", "ws", "gamma_hat"]).to_csv(f"{outp}/e8_sensitivity.csv", index=False)
    rows = []
    for (fam, var), g in e8.groupby(["family", "variant"]):
        w = g.pivot_table(index="rep", columns="method", values="exc_all")
        best = w[["euc", "hel", "ait"]].mean().idxmin()
        d = w["pw"] - w[best]
        rows.append(dict(family=fam, variant=var, best_fixed=best, diff=d.mean(), diff_ci=ci(d), gamma_hat=g[g.method == "pw"].gamma_hat.mean(),
                         **{f"gap_{m}": w[m].mean() for m in ("euc", "hel", "ait", "pw", "pw_pm1", "pw_c05", "pw_c25", "pwM", "g0.1", "g0.25", "g0.75")}))
    pd.DataFrame(rows).to_csv(f"{outp}/e8_h7_contrast.csv", index=False)
    print(pd.DataFrame(rows).round(3).to_string())

# ---- E9b: zero-replacement delta vs Aitchison gap at LN K=10 (oracle predictor)
f = f"{raw}/e9b_ln_delta.csv.gz"
if os.path.exists(f):
    d9 = pd.read_csv(f)
    t = agg(d9[d9.method.isin(["euc", "hel", "ait"])], ["delta", "method"], ["cov", "exc_all", "gap_all"])
    t.to_csv(f"{outp}/e9b_ln_delta.csv", index=False)
    print(t.round(4).to_string())

# ---- E6 track B (CIFAR-10 softmax label sets), mean and 95% t-CI over splits
f = f"{raw}/e6_trackB.csv"
if os.path.exists(f):
    e6 = pd.read_csv(f)
    cols = ["cov", "size", "empty", "ws", "exc_all", "exc_cls", "exc_ent", "exc_min", "cov_s1", "cov_s2", "cov_s3p", "cov_class_min", "cov_class_max"]
    t = agg(e6, ["method"], cols)
    idf = pd.read_csv(f"{raw}/e6_trackB_identity.csv")
    t["p4_identity_all_identical"] = bool(idf.identical.all()); t["p4_max_frac_differ"] = float(idf.frac_differ.max()); t["n_splits"] = len(idf)
    t.to_csv(f"{outp}/e6_track_b.csv", index=False)
    print(t[["method", "cov", "size", "exc_all", "exc_cls", "exc_ent", "cov_s1", "cov_s2", "R"]].round(3).to_string())

# ---- E5 CIFAR-10H: decomposition (copied) and conformal evaluation per (predictor, N, method) over splits
for nm in ("decomposition", "decomp_bins"):
    f = f"{raw}/e5_{nm}.csv"
    if os.path.exists(f): pd.read_csv(f).to_csv(f"{outp}/e5_{nm}.csv", index=False)
f = f"{raw}/e5_conformal.csv.gz"
if os.path.exists(f):
    e5 = pd.read_csv(f)
    cols = [c for c in ["cov", "ws", "exc_all", "exc_min", "exc_ent", "exc_cls", "exc_x", "logvol", "beta_hat", "gamma_hat"] if c in e5]
    t = agg(e5, ["predictor", "N", "method"], cols); t.to_csv(f"{outp}/e5_conformal.csv", index=False)
    print(t[t.method.isin(["euc", "hel", "ait", "pw", "euc_mond"])][["predictor", "N", "method", "cov", "exc_all", "exc_all_ci", "gamma_hat", "R"]].round(3).to_string())
