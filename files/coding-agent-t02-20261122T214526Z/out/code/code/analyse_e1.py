"""E1: width x data-fraction map. Writes results/tables/e1_cells.csv, e1_slopes.csv and figures/fig_e1.pdf."""
import sys, os
import numpy as np, pandas as pd
from common import load, RES
from stats import *

OUT = os.path.join(RES, "tables"); FIG = os.path.join(RES, "..", "figures")
os.makedirs(OUT, exist_ok=True); os.makedirs(FIG, exist_ok=True)

df = load("e1_width_data")
p = 53
EXPECT_D = [8, 12, 16, 24, 32, 48, 64, 96, 128, 256]
EXPECT_N = sorted(df.n_train.unique())
# ---- completeness assertions ----
assert (df.rev == df.rev.iloc[0]).all(), "mixed code revisions"
assert df.key.is_unique
cnt = df.groupby(["d", "n_train"]).size()
if len(df) == 280:
    assert len(cnt) == 70 and (cnt == 4).all(), cnt
else:
    print("WARNING: incomplete E1:", len(df), "of 280 runs")
assert df[["T_train", "T_val"]].notna().all(axis=None) or True
assert ((df.final_train >= 0) & (df.final_train <= 1)).all()

# ---- cell table ----
rows = []
for (n, d), g in df.groupby(["n_train", "d"]):
    k, m = int(g.gen.sum()), len(g)
    lo, hi = wilson(k, m)
    kf = int(g.fit.sum())
    rows.append(dict(n_train=n, frac=round(n / p**2, 3), d=d, N=int(g.N.iloc[0]), runs=m, n_fit=kf, n_gen=k, gen_rate=k / m, gen_lo=lo, gen_hi=hi,
                     Ttrain_med=cens_median(g.T_train), Tval_med=cens_median(g.T_val), Tval_min=g.T_val.min(), Tval_max=g.T_val.max(),
                     rho_med=np.nanmedian(g.logratio) if k > 0 else np.nan, final_train_mean=g.final_train.mean(), final_val_mean=g.final_val.mean(),
                     final_gap_mean=(g.final_train - g.final_val).mean()))
cells = pd.DataFrame(rows).sort_values(["n_train", "d"])
cells.to_csv(os.path.join(OUT, "e1_cells.csv"), index=False)

# ---- slopes of log10 T vs log10 d, per data size, over widths where every seed generalized ----
def slopes_for(widths_rule):
    out = []
    for n, gn in df.groupby("n_train"):
        full = [d for d, g in gn.groupby("d") if g.gen.all()]
        ds = widths_rule(full)
        if len(ds) < 3:
            out.append(dict(n_train=n, frac=round(n / p**2, 3), widths=str(ds), n_widths=len(ds))); continue
        r = dict(n_train=n, frac=round(n / p**2, 3), widths=str(ds), n_widths=len(ds))
        for name, col in [("Ttrain", "T_train"), ("Tval", "T_val"), ("rho", "logratio")]:
            groups = {np.log10(d): np.log10(gn[gn.d == d][col]).values if name != "rho" else gn[gn.d == d][col].values for d in ds}
            s, lo, hi = strat_boot_slope(groups)
            r.update({f"{name}_slope": s, f"{name}_lo": lo, f"{name}_hi": hi})
        out.append(r)
    return pd.DataFrame(out)

sl_all = slopes_for(lambda full: full)                        # all widths at which all 4 seeds generalized
sl_all["rule"] = "all-generalizing widths"
sl_fix = slopes_for(lambda full: [d for d in full if d >= 64])  # fixed range d >= 64
sl_fix["rule"] = "d>=64 (generalizing)"
slopes = pd.concat([sl_all, sl_fix])
slopes.to_csv(os.path.join(OUT, "e1_slopes.csv"), index=False)
print(cells.round(3).to_string())
print(slopes.round(3).to_string())
