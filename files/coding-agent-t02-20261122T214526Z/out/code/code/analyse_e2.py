"""E2: lr x wd x width factorial (frac .5) and lr-scaled variants. Writes tables/e2_*.csv, figures/fig_e2.pdf."""
import os
import numpy as np, pandas as pd
from common import load, RES
from stats import *

OUT = os.path.join(RES, "tables"); FIG = os.path.join(RES, "..", "figures")
df = load("e2_lr_wd")
EXPECT = 114
if len(df) != EXPECT: print("WARNING incomplete E2:", len(df), "of", EXPECT)
assert df.key.is_unique and (df.rev == df.rev.iloc[0]).all()
df["llr"] = np.log10(df.lr); df["lwd"] = np.log10(df.wd); df["ld"] = np.log10(df.d)
df["lTtr"] = np.log10(df.T_train); df["lTva"] = np.log10(df.T_val)

LRS, WDS, DS = [5e-4, 1e-3, 2e-3], [0.5, 1.0, 2.0], [32, 64, 128, 256]
fact = df[df.lr.isin(LRS) & df.wd.isin(WDS)].copy()
print("factorial runs", len(fact), "expected 108; fit:", fact.fit.sum(), "gen:", fact.gen.sum())
cens = fact.groupby(["d", "lr", "wd"]).agg(runs=("key", "size"), n_gen=("gen", "sum"), n_fit=("fit", "sum"))
cens.to_csv(os.path.join(OUT, "e2_cells_gen.csv"))
print(cens[cens.n_gen < cens.runs])

def regress(d, ycol, xcols=("llr", "lwd", "ld"), n_boot=3000, seed=1):
    """OLS of ycol on xcols. Interval: bootstrap that resamples whole SPLITS (clusters of runs that share a split seed;
    initialization seeds are also shared across the (lr, wd) cells of a (d, split)), 3 clusters -> few distinct resamples.
    Also returns the (anti-conservative) interval from resampling runs within (d, lr, wd) cells."""
    d = d[d[ycol].notna()].reset_index(drop=True)
    X = np.column_stack([np.ones(len(d))] + [d[c].values for c in xcols]); y = d[ycol].values
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    rng = np.random.RandomState(seed)
    clusters = [np.where(d.split_seed.values == sp)[0] for sp in sorted(d.split_seed.unique())]
    bs = []
    for _ in range(n_boot):
        pick = rng.randint(0, len(clusters), len(clusters))
        idx = np.concatenate([clusters[k] for k in pick])
        try:
            bs.append(np.linalg.lstsq(X[idx], y[idx], rcond=None)[0])
        except np.linalg.LinAlgError:
            continue
    bs = np.array(bs)
    cells = [np.array(v) for v in d.groupby(["d", "lr", "wd"]).indices.values()]
    bc = []
    for _ in range(n_boot):
        idx = np.concatenate([g[rng.randint(0, len(g), len(g))] for g in cells])
        bc.append(np.linalg.lstsq(X[idx], y[idx], rcond=None)[0])
    bc = np.array(bc)
    res = ((y - X @ beta) ** 2).sum()
    return (beta, np.quantile(bs, .025, axis=0), np.quantile(bs, .975, axis=0), len(d), np.sqrt(res / (len(d) - X.shape[1])),
            np.quantile(bc, .025, axis=0), np.quantile(bc, .975, axis=0), len(clusters))

rows = []
for name, ycol in [("T_train", "lTtr"), ("T_val", "lTva"), ("rho", None)]:
    dd = fact.copy()
    if ycol is None:
        dd["rho"] = dd.lTva - dd.lTtr; ycol = "rho"
    b, lo, hi, n, sd, clo, chi, ncl = regress(dd, ycol)
    for i, nm in enumerate(["intercept", "lr", "wd", "d"]):
        rows.append(dict(response=name, coef=nm, est=b[i], lo=lo[i], hi=hi[i], run_lo=clo[i], run_hi=chi[i], n_runs=n, n_splits=ncl, resid_sd=sd))
reg = pd.DataFrame(rows); reg.to_csv(os.path.join(OUT, "e2_regression.csv"), index=False)
print(reg.round(3).to_string())
# also: regression on log10(lr*wd) and log10(lr) separately (is only the product relevant?)
fact["lprod"] = fact.llr + fact.lwd
rows = []
for name, ycol in [("T_train", "lTtr"), ("T_val", "lTva")]:
    b, lo, hi, n, sd, _, _, _ = regress(fact, ycol, xcols=("llr", "lprod", "ld"))
    for i, nm in enumerate(["intercept", "lr (at fixed lr*wd)", "lr*wd", "d"]):
        rows.append(dict(response=name, coef=nm, est=b[i], lo=lo[i], hi=hi[i], n_runs=n))
regp = pd.DataFrame(rows); regp.to_csv(os.path.join(OUT, "e2_regression_prod.csv"), index=False)
print(regp.round(3).to_string())

# ---- scaling variants (reference width 64; lr_ref = 1e-3, wd_ref = 1) ----
def series(kind):
    out = {}
    for d in DS:
        if kind == "const": lr, wd = 1e-3, 1.0
        elif kind == "lr/d": lr, wd = 1e-3 * 64 / d, 1.0
        else: lr, wd = 1e-3 * 64 / d, 1.0 * d / 64
        g = df[(df.d == d) & np.isclose(df.lr, lr) & np.isclose(df.wd, wd)]
        out[d] = g
    return out
from scipy import stats as sps
srows = []
for kind in ["const", "lr/d", "lr/d, wd*d"]:
    s_ = series(kind)
    for d, g in s_.items():
        srows.append(dict(kind=kind, d=d, runs=len(g), n_fit=int(g.fit.sum()), n_gen=int(g.gen.sum()), Ttrain_med=cens_median(g.T_train), Tval_med=cens_median(g.T_val), rho_med=np.nanmedian(g.logratio) if g.gen.any() else np.nan))
    allr = pd.concat([g.assign(d_=d) for d, g in s_.items()])
    for nm, col in [("T_train", "T_train"), ("T_val", "T_val"), ("delay", "delay"), ("rho", "logratio")]:
        allr["delay"] = allr.T_val - allr.T_train
        sl = []
        for sp, x in allr.groupby("split_seed"):
            x = x.sort_values("d")
            if len(x) != len(DS) or x[col].isna().any(): continue
            y = np.log10(x[col]) if nm != "rho" else x[col]
            sl.append(ols_slope(np.log10(x.d), y))
        sl = np.array(sl); m = sl.mean(); se = sl.std(ddof=1) / np.sqrt(len(sl)); t = sps.t.ppf(.975, len(sl) - 1)
        srows.append(dict(kind=kind, d=-1, response=nm, slope=m, lo=m - t * se, hi=m + t * se, n_splits=len(sl), per_split=str(np.round(sl, 2).tolist())))
sv = pd.DataFrame(srows); sv.to_csv(os.path.join(OUT, "e2_scaling.csv"), index=False)
print(sv.round(3).to_string())

# ---- extra 1: censoring check: impute not-generalized runs at the step cap (a lower bound on T_val) ----
imp = fact.copy(); imp.loc[imp.T_val.isna(), "T_val"] = 40000.0; imp["lTva"] = np.log10(imp.T_val)
b, lo, hi, n, sd, _, _, _ = regress(imp, "lTva")
cens_chk = pd.DataFrame([dict(coef=nm, est=b[i], lo=lo[i], hi=hi[i], n_runs=n, n_imputed=int(fact.T_val.isna().sum())) for i, nm in enumerate(["intercept", "lr", "wd", "d"])])
cens_chk.to_csv(os.path.join(OUT, "e2_regression_Tval_imputed.csv"), index=False); print(cens_chk.round(3).to_string())

# ---- extra 2: pooled replicate of the reference condition (frac .5, lr 1e-3, wd 1) from E1 (splits 0-3) and E2 (splits 10-12) ----
e1 = load("e1_width_data")
ref1 = e1[(e1.n_train == 1404) & e1.d.isin(DS)]
ref2 = df[(df.lr == 1e-3) & (df.wd == 1.0)]
e5 = load("e5_ref_replicates"); ref3 = e5[(e5.n_train == 1404) & e5.d.isin(DS)]
ref = pd.concat([ref1.assign(src="E1"), ref2.assign(src="E2"), ref3.assign(src="E5")])
from scipy import stats as sps
rows = []
ref = ref.assign(delay=ref.T_val - ref.T_train)
for nm, col in [("T_train", "T_train"), ("T_val", "T_val"), ("delay", "delay"), ("rho", "logratio")]:
    sl = []
    for sp, x in ref.groupby("split_seed"):
        x = x.sort_values("d")
        if x[col].isna().any() or len(x) != 4: continue
        y = np.log10(x[col]) if nm not in ("rho",) else x[col]
        sl.append(ols_slope(np.log10(x.d), y))
    sl = np.array(sl); m = sl.mean(); se = sl.std(ddof=1) / np.sqrt(len(sl)); t = sps.t.ppf(.975, len(sl) - 1)
    rows.append(dict(response=nm, mean_slope=m, lo=m - t * se, hi=m + t * se, n_splits=len(sl), n_splits_total=ref.split_seed.nunique(), per_split=str(np.round(sl, 2).tolist())))
pooled = pd.DataFrame(rows); pooled.to_csv(os.path.join(OUT, "e2_pooled_reference_slopes.csv"), index=False); print(pooled.round(3).to_string())

# ---- extra 3 (post hoc, defined after seeing E1/E5): the delay in steps, log10(T_val - T_train) ----
fact["ldelay"] = np.log10(fact.T_val - fact.T_train)
b, lo, hi, n, sd, clo, chi, ncl = regress(fact, "ldelay")
rd = pd.DataFrame([dict(response="delay_steps", coef=nm, est=b[i], lo=lo[i], hi=hi[i], run_lo=clo[i], run_hi=chi[i], n_runs=n, n_splits=ncl, resid_sd=sd) for i, nm in enumerate(["intercept", "lr", "wd", "d"])])
rd.to_csv(os.path.join(OUT, "e2_regression_delay.csv"), index=False); print(rd.round(3).to_string())
