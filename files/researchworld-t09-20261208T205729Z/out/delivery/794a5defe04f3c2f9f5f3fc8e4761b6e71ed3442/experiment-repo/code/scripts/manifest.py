"""Per-cell manifest of the delivered result set: results/summary/cell_manifest.csv.
Columns: exp, cell, G, R, rows (replications kept), dropped (= G*R - rows: assignments with no treated or no control unit, replication
not run), nan_<estimator> (kept replications whose estimator is undefined, e.g. Hajek with ESS<10), n, nc, share_treated_mean."""
import glob, os, pandas as pd
rows = []
for f in sorted(glob.glob("results/raw/*/*.csv.gz")):
    d = pd.read_csv(f); exp = f.split("/")[2]
    G = int(d.G.iloc[0]) if "G" in d else d.gi.nunique(); R = int(d.R.iloc[0]) if "R" in d else d.groupby("gi").rep.max().max() + 1
    r = dict(exp=exp, cell=os.path.basename(f)[:-7], G=G, R=R, rows=len(d), dropped=G * R - len(d), n=d.n.iloc[0], nc=d.nc.iloc[0], share_treated_mean=d.share_treated.mean())
    for e in ["ols_frac", "ols_cnt", "ols_deg", "ols_quad", "oracle", "dim", "hajek_full", "hajek_thr", "lasso", "gbm"]:
        if e in d: r[f"nan_{e}"] = int(d[e].isna().sum())
    rows.append(r)
m = pd.DataFrame(rows); m.to_csv("results/summary/cell_manifest.csv", index=False)
print(m.groupby("exp").agg(cells=("cell", "size"), reps=("rows", "sum"), dropped=("dropped", "sum")).to_string())
