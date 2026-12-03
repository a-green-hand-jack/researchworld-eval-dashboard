"""Pool the reference-setting replicates: E1 (splits rep 0-3) + E5 (splits rep 30-37) at fracs .5/.6/.7, d in {24,...,256}.
Writes tables/e5_pooled_slopes.csv, e5_pooled_cells.csv."""
import os, sys
import numpy as np, pandas as pd
from scipy import stats as sps
from common import load, RES
from stats import *

OUT = os.path.join(RES, "tables")
e1 = load("e1_width_data"); e5 = load("e5_ref_replicates")
assert len(e5) == 168, len(e5)
for col in ["arch", "lr", "wd", "steps", "p", "op", "layers", "eval_every"]:
    assert e1[col].nunique() == 1 and e5[col].nunique() == 1 and e1[col].iloc[0] == e5[col].iloc[0], col
DS = [24, 32, 48, 64, 96, 128, 256]
a = e1[(e1.d.isin(DS)) & (e1.n_train.isin([1404, 1685, 1966]))].assign(src="E1")
b = e5.assign(src="E5")
al = pd.concat([a, b], ignore_index=True)
assert al.key.is_unique
cnt = al.groupby(["n_train", "d"]).size(); assert (cnt == 12).all() and len(cnt) == 21, cnt
al.assign(frac=al.n_train / 53**2).drop(columns=["key"]).to_csv(os.path.join(OUT, "e5_pooled_runs.csv"), index=False)
print("pooled runs", len(al), " generalizing:", int(al.gen.sum()))

# cell table
rows = []
for (n, d), g in al.groupby(["n_train", "d"]):
    rows.append(dict(frac=round(n / 53**2, 2), d=d, runs=len(g), n_gen=int(g.gen.sum()), Ttrain_med=cens_median(g.T_train), Tval_med=cens_median(g.T_val),
                     rho_med=np.nanmedian(g.logratio) if g.gen.any() else np.nan,
                     rho_q25=np.nanquantile(g.logratio, .25) if g.gen.any() else np.nan, rho_q75=np.nanquantile(g.logratio, .75) if g.gen.any() else np.nan))
cells = pd.DataFrame(rows); cells.to_csv(os.path.join(OUT, "e5_pooled_cells.csv"), index=False); print(cells.round(2).to_string())

# slopes over d in DS: per-split OLS slope (only splits with all 7 widths generalizing), t-interval over splits
def split_slopes(g, resp):
    out = []
    for sp, x in g.groupby("split_seed"):
        x = x.sort_values("d")
        if len(x) != len(DS) or x.T_val.isna().any(): continue
        y = {"T_train": np.log10(x.T_train), "T_val": np.log10(x.T_val), "rho": x.logratio, "delay": np.log10(x.T_val - x.T_train)}[resp]
        out.append(ols_slope(np.log10(x.d), y))
    return np.array(out)

rows = []
for label, sel in [("0.50", [1404]), ("0.60", [1685]), ("0.70", [1966]), ("pooled", [1404, 1685, 1966])]:
    g = al[al.n_train.isin(sel)]
    nspl = g.groupby("n_train").split_seed.nunique().sum()
    for resp in ["T_train", "T_val", "rho", "delay"]:
        sl = split_slopes(g, resp); m = sl.mean(); se = sl.std(ddof=1) / np.sqrt(len(sl)); t = sps.t.ppf(.975, len(sl) - 1)
        rows.append(dict(frac=label, response=resp, mean_slope=m, lo=m - t * se, hi=m + t * se, n_splits_used=len(sl), n_splits=int(nspl), sd_between_splits=sl.std(ddof=1),
                         n_neg=int((sl < 0).sum()), n_pos=int((sl > 0).sum())))
sl_t = pd.DataFrame(rows); sl_t.to_csv(os.path.join(OUT, "e5_pooled_slopes.csv"), index=False); print(sl_t.round(3).to_string())
# generalization failures within cap (cells with censored T_val)
print("non-generalizing runs in pooled set:", int((~al.gen).sum()))
# split-bootstrap (resample splits with replacement) as a cross-check of the t interval, pooled
rng = np.random.RandomState(3)
g = al[al.n_train.isin([1404, 1685, 1966])]
sl = {r: split_slopes(g, r) for r in ["T_train", "T_val", "rho", "delay"]}
bs = {r: [np.mean(sl[r][rng.randint(0, len(sl[r]), len(sl[r]))]) for _ in range(4000)] for r in sl}
bt = pd.DataFrame([dict(response=r, mean=sl[r].mean(), lo=np.quantile(bs[r], .025), hi=np.quantile(bs[r], .975)) for r in sl])
bt.to_csv(os.path.join(OUT, "e5_pooled_split_bootstrap.csv"), index=False); print(bt.round(3).to_string())


# ---- sensitivity 1: other accuracy thresholds, re-scored from the stored curves (pooled E1+E5, same per-split slope definition)
from grok import first_cross
e1c = load("e1_width_data", curves=True); e5c = load("e5_ref_replicates", curves=True)
alc = pd.concat([e1c[(e1c.d.isin(DS)) & (e1c.n_train.isin([1404, 1685, 1966]))], e5c], ignore_index=True)
rows = []
for thr in [0.9, 0.95, 0.99]:
    tt, tv = [], []
    for _, r in alc.iterrows():
        c = r.curves
        tt.append(first_cross(c["steps"], c["train_acc"], thr)); tv.append(first_cross(c["steps"], c["val_acc"], thr))
    a = alc.assign(T_train=pd.to_numeric(pd.Series(tt), errors="coerce").values, T_val=pd.to_numeric(pd.Series(tv), errors="coerce").values)
    a["logratio"] = np.log10(a.T_val / a.T_train)
    for resp in ["T_train", "T_val", "delay", "rho"]:
        sl = []
        for (n, sp), x in a.groupby(["n_train", "split_seed"]):
            x = x.sort_values("d")
            if len(x) != len(DS) or x.T_val.isna().any() or x.T_train.isna().any(): continue
            y = {"T_train": np.log10(x.T_train), "T_val": np.log10(x.T_val), "rho": x.logratio, "delay": np.log10(x.T_val - x.T_train)}[resp]
            sl.append(ols_slope(np.log10(x.d), y))
        sl = np.array(sl); m = sl.mean(); se = sl.std(ddof=1) / np.sqrt(len(sl)); t = sps.t.ppf(.975, len(sl) - 1)
        rows.append(dict(thr=thr, response=resp, mean_slope=m, lo=m - t * se, hi=m + t * se, n_splits_used=len(sl)))
thr_t = pd.DataFrame(rows); thr_t.to_csv(os.path.join(OUT, "e5_pooled_threshold_sensitivity.csv"), index=False); print(thr_t.round(3).to_string())

# ---- sensitivity 2: width range (drop d=24, which has 3 heads; use only d>=96)
rows = []
for label, dsub in [("d=24..256", DS), ("d=32..256 (4 heads)", [32, 48, 64, 96, 128, 256]), ("d=96..256", [96, 128, 256])]:
    for resp in ["T_train", "T_val", "delay", "rho"]:
        sl = []
        for (n, sp), x in al[al.n_train.isin([1404, 1685, 1966])].groupby(["n_train", "split_seed"]):
            x = x[x.d.isin(dsub)].sort_values("d")
            if len(x) != len(dsub) or x.T_val.isna().any(): continue
            y = {"T_train": np.log10(x.T_train), "T_val": np.log10(x.T_val), "rho": x.logratio, "delay": np.log10(x.T_val - x.T_train)}[resp]
            sl.append(ols_slope(np.log10(x.d), y))
        sl = np.array(sl); m = sl.mean(); se = sl.std(ddof=1) / np.sqrt(len(sl)); t = sps.t.ppf(.975, len(sl) - 1)
        rows.append(dict(widths=label, response=resp, mean_slope=m, lo=m - t * se, hi=m + t * se, n_splits_used=len(sl)))
rng_t = pd.DataFrame(rows); rng_t.to_csv(os.path.join(OUT, "e5_pooled_width_range.csv"), index=False); print(rng_t.round(3).to_string())
