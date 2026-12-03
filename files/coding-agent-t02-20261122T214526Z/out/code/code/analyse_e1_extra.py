"""E1 robustness: threshold sensitivity, per-rep paired slopes, monotonicity of generalization rate in d (P4)."""
import os
import numpy as np, pandas as pd
from scipy import stats as sps
from common import load, RES
from stats import *
from grok import first_cross

OUT = os.path.join(RES, "tables")
df = load("e1_width_data", curves=True)
p = 53
# ---- (1) threshold sensitivity of the slopes (fracs where every width d>=24 generalizes) ----
rows = []
for thr in [0.9, 0.95, 0.99]:
    ttr, tva = [], []
    for _, r in df.iterrows():
        c = r.curves
        ttr.append(first_cross(c["steps"], c["train_acc"], thr)); tva.append(first_cross(c["steps"], c["val_acc"], thr))
    df[f"Ttr_{thr}"] = ttr; df[f"Tva_{thr}"] = tva
    for n in [1404, 1685, 1966]:
        g = df[(df.n_train == n) & (df.d >= 24)]
        ok = g.groupby("d").apply(lambda x: x[f"Tva_{thr}"].notna().all() and x[f"Ttr_{thr}"].notna().all())
        assert ok.all(), (thr, n, ok)
        for nm, col in [("T_train", f"Ttr_{thr}"), ("T_val", f"Tva_{thr}")]:
            groups = {np.log10(d): np.log10(x[col].astype(float)).values for d, x in g.groupby("d")}
            s, lo, hi = strat_boot_slope(groups)
            rows.append(dict(thr=thr, frac=round(n / p**2, 2), response=nm, slope=s, lo=lo, hi=hi, widths="24..256"))
        groups = {np.log10(d): (np.log10(x[f"Tva_{thr}"].astype(float)) - np.log10(x[f"Ttr_{thr}"].astype(float))).values for d, x in g.groupby("d")}
        s, lo, hi = strat_boot_slope(groups)
        rows.append(dict(thr=thr, frac=round(n / p**2, 2), response="rho", slope=s, lo=lo, hi=hi, widths="24..256"))
thr_tab = pd.DataFrame(rows); thr_tab.to_csv(os.path.join(OUT, "e1_threshold_sensitivity.csv"), index=False)
print(thr_tab.round(3).to_string())

# ---- (2) paired per-rep slopes (same split across d): mean over reps of the OLS slope across d>=24, t-interval ----
df["rep_split"] = df.split_seed
rows = []
for n in [1404, 1685, 1966]:
    g = df[(df.n_train == n) & (df.d >= 24)]
    for nm, col in [("T_train", "T_train"), ("T_val", "T_val"), ("rho", "logratio")]:
        sl = []
        for sp, x in g.groupby("split_seed"):
            x = x.sort_values("d")
            y = np.log10(x[col]) if nm != "rho" else x[col]
            sl.append(ols_slope(np.log10(x.d), y))
        sl = np.array(sl); m = sl.mean(); se = sl.std(ddof=1) / np.sqrt(len(sl)); t = sps.t.ppf(.975, len(sl) - 1)
        rows.append(dict(frac=round(n / p**2, 2), response=nm, mean_slope=m, lo=m - t * se, hi=m + t * se, n_splits=len(sl), per_split=str(np.round(sl, 2).tolist())))
# pooled over the three data fractions (12 independent splits): mean of per-split slopes, t-interval
for nm, col in [("T_train", "T_train"), ("T_val", "T_val"), ("rho", "logratio")]:
    sl = []
    for n in [1404, 1685, 1966]:
        g = df[(df.n_train == n) & (df.d >= 24)]
        for sp, x in g.groupby("split_seed"):
            x = x.sort_values("d"); y = np.log10(x[col]) if nm != "rho" else x[col]
            sl.append(ols_slope(np.log10(x.d), y))
    sl = np.array(sl); m = sl.mean(); se = sl.std(ddof=1) / np.sqrt(len(sl)); t = sps.t.ppf(.975, len(sl) - 1)
    rows.append(dict(frac="pooled(.5,.6,.7)", response=nm, mean_slope=m, lo=m - t * se, hi=m + t * se, n_splits=len(sl), per_split=str(np.round(sl, 2).tolist())))
pair = pd.DataFrame(rows); pair.to_csv(os.path.join(OUT, "e1_paired_slopes.csv"), index=False)
print(pair.round(3).to_string())

# ---- (3) generalization rate vs d (P4): Spearman over d >= 16 within frac, and top-two-width comparison ----
rows = []
for n, g in df.groupby("n_train"):
    g = g[g.d >= 16]
    rho_s, pv = (np.nan, np.nan) if g.gen.all() else sps.spearmanr(np.log(g.d), g.gen.astype(float))
    g1, g2 = g[g.d == 128], g[g.d == 256]
    rows.append(dict(frac=round(n / p**2, 2), spearman=rho_s, p=pv, gen_128=int(g1.gen.sum()), gen_256=int(g2.gen.sum()), runs_each=len(g2)))
p4 = pd.DataFrame(rows); p4.to_csv(os.path.join(OUT, "e1_gen_rate_trend.csv"), index=False)
print(p4.round(3).to_string())
# stratified (by frac) test: pooled Spearman after rank-transform within frac via Mantel-Haenszel-style sign test across reps is overkill;
# we report the per-frac values and the number of fracs with positive trend

# ---- (4) near-threshold fraction f=0.4 (n=1123): per-split slopes over the widths at which all 4 seeds generalized, t-interval over the 4 splits
g = df[(df.n_train == 1123)]
full = [d for d, x in g.groupby("d") if x.gen.all()]
rows = []
for nm, col in [("T_train", "T_train"), ("T_val", "T_val"), ("delay", "delay"), ("rho", "logratio")]:
    g2 = g[g.d.isin(full)].assign(delay=lambda x: x.T_val - x.T_train)
    sl = []
    for sp, x in g2.groupby("split_seed"):
        x = x.sort_values("d")
        if len(x) != len(full): continue
        y = np.log10(x[col]) if nm != "rho" else x[col]
        sl.append(ols_slope(np.log10(x.d), y))
    sl = np.array(sl); m = sl.mean(); se = sl.std(ddof=1) / np.sqrt(len(sl)); t = sps.t.ppf(.975, len(sl) - 1)
    rows.append(dict(frac=0.4, widths=str(full), response=nm, mean_slope=m, lo=m - t * se, hi=m + t * se, n_splits=len(sl), per_split=str(np.round(sl, 2).tolist())))
nt = pd.DataFrame(rows); nt.to_csv(os.path.join(OUT, "e1_near_threshold_paired.csv"), index=False); print(nt.round(3).to_string())
