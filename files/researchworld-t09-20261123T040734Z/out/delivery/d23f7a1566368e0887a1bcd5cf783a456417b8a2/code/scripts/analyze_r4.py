"""Review items on the diagnostics (idea-repo#7, review 4 items 3-4): within-mechanism rank correlation of every score with the continuous
|bias|/scale, AUC over a sweep of the positive-label threshold, and the design-only baselines (Z, prior-M constant bound ((1-p)^2+p^2)/2).
python3 scripts/analyze_r4.py   (reads results/summary/c6c_cells.csv)  ->  r4_spearman.csv, r4_sweep.csv"""
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score

c = pd.read_csv("results/summary/c6c_cells.csv")
c["grid"] = np.where(c["design.kind"] == "gcr", "e11 (GCR)", "e7 (Bernoulli)")
c["rel"] = c.abs_bias / c.scale
c["constB"] = ((1 - c["design.p"]) ** 2 + c["design.p"] ** 2) / 2
SC = {"D1": "d1", "D1c": "d1c", "D1 noise-aware": "d1na", "D1-Q": "d1q", "D2": "d2", "D3 (B)": "d3_B", "Z": "Z", "prior-M bound": "constB", "leverage SE": "REG-L_se_iid"}
rows = []
for (g, m), d in list(c.groupby(["grid", "mech"])) + [((g, "(all mechanisms)"), d) for g, d in c.groupby("grid")] + \
        [((g, "(in-class)"), d[d.mech.isin(["linear", "convex", "concave"])]) for g, d in c.groupby("grid")]:
    r = dict(grid=g, mech=m, n_cells=len(d))
    for nm, col in SC.items():
        x = d[col]
        ok = x.notna() & (d.rel.nunique() > 1)
        r[nm] = spearmanr(x[ok], d.rel[ok])[0] if ok.sum() > 4 and x[ok].nunique() > 1 else np.nan
    rows.append(r)
sp = pd.DataFrame(rows)
sp.to_csv("results/summary/r4_spearman.csv", index=False)
rows = []
for g, d in c.groupby("grid"):
    ev = d[d.resolved]
    for th in (0.05, 0.10, 0.20, 0.30, 0.50):
        y = ev.rel > th
        r = dict(grid=g, threshold=th, n_cells=len(ev), n_pos=int(y.sum()), base_rate=y.mean())
        for nm, col in SC.items():
            x = ev[col]
            ok = x.notna()
            r["auc_" + nm] = roc_auc_score(y[ok], x[ok]) if y[ok].nunique() == 2 and ok.sum() > 10 else np.nan
        rows.append(r)
sw = pd.DataFrame(rows)
sw.to_csv("results/summary/r4_sweep.csv", index=False)
pd.set_option("display.width", 250, "display.max_columns", 30, "display.max_rows", 300)
print(sp.round(2).to_string()); print(sw.round(2).to_string())
