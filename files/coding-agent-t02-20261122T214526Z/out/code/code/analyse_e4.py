"""E4: scope checks. Writes tables/e4_cells.csv, e4_summary.csv (slopes vs log d per condition & fraction)."""
import os
import numpy as np, pandas as pd
from common import load, RES
from stats import *

OUT = os.path.join(RES, "tables")
df = load("e4_scope")
df["op"] = df.op.fillna("add")
if len(df) != 150: print("WARNING incomplete E4:", len(df), "of 150")
assert df.key.is_unique and (df.rev == df.rev.iloc[0]).all()
df["cond"] = np.select([df.arch == "mlp", (df.arch == "tf") & (df.layers == 2), (df.p == 97), df.op == "sub", df.op == "mul", df.op == "quad"],
                       ["MLP (1 hidden layer)", "transformer, 2 layers", "transformer, p=97", "transformer, a-b", "transformer, a*b", "transformer, a^2+ab+b^2"], "x")
assert (df.cond != "x").all()
rows = []
for (cond, n, d), g in df.groupby(["cond", "n_train", "d"]):
    p = int(g.p.iloc[0])
    rows.append(dict(cond=cond, p=p, frac=round(n / p**2, 2), d=d, N=int(g.N.iloc[0]), runs=len(g), n_fit=int(g.fit.sum()), n_gen=int(g.gen.sum()),
                     Ttrain_med=cens_median(g.T_train), Tval_med=cens_median(g.T_val), rho_med=np.nanmedian(g.logratio) if g.gen.any() else np.nan,
                     final_val_mean=g.final_val.mean()))
cells = pd.DataFrame(rows); cells.to_csv(os.path.join(OUT, "e4_cells.csv"), index=False)
print(cells.round(2).to_string())
from scipy import stats as sps
def split_slope_ci(g, full, col, kind):
    """per-split OLS slope across `full` widths (same split at every width); mean and 95% t-interval over splits"""
    sl = []
    for sp, x in g[g.d.isin(full)].groupby("split_seed"):
        x = x.sort_values("d")
        if len(x) != len(full): continue
        y = np.log10(x[col]) if kind != "rho" else x[col]
        sl.append(ols_slope(np.log10(x.d), y))
    sl = np.array(sl); m = sl.mean(); se = sl.std(ddof=1) / np.sqrt(len(sl)); t = sps.t.ppf(.975, len(sl) - 1)
    return m, m - t * se, m + t * se, len(sl)

rows = []
for (cond, n), g in df.groupby(["cond", "n_train"]):
    p = int(g.p.iloc[0]); full = [d for d, x in g.groupby("d") if x.gen.all()]
    r = dict(cond=cond, p=p, frac=round(n / p**2, 2), n_widths_total=g.d.nunique(), n_widths_all_gen=len(full), widths=str(full), runs=len(g), n_gen=int(g.gen.sum()))
    if len(full) >= 3:
        for nm, col in [("Ttrain", "T_train"), ("Tval", "T_val"), ("rho", "logratio")]:
            m, lo, hi, ns = split_slope_ci(g, full, col, "rho" if nm == "rho" else "log")
            r.update({f"{nm}_slope": m, f"{nm}_lo": lo, f"{nm}_hi": hi, "n_splits": ns})
    rows.append(r)
summ = pd.DataFrame(rows); summ.to_csv(os.path.join(OUT, "e4_summary.csv"), index=False)
print(summ.round(3).to_string())
