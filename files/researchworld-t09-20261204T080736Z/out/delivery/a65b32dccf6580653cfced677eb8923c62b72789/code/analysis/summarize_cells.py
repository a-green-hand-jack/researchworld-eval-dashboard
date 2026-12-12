"""Per-(cell, instance, outcome, estimator) summary of a grid's per-rep files -> results/summary/<grid>_cells.csv
(bias, SD, RMSE with MC SEs, coverage/width per interval type, mean leverage, NaN count). Usage: summarize_cells.py <grid>"""
import os, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "experiments"))
import numpy as np, pandas as pd
import common as C
from gatelib import runner

META = ["graph", "n", "mean_deg", "harm_deg", "iso_frac", "gseed", "design", "p", "spread", "n_clusters", "cut_frac", "tag", "sweep",
        "tau", "gamma", "sigma", "alpha_sd", "form", "par", "outcome", "estimator", "code_rev"]

def cells_summary(grid):
    d = os.path.join(C.RES, grid); out = []
    specs = json.load(open(os.path.join(d, "specs.json")))
    for f in sorted(os.listdir(d)):
        if not f.endswith(".parquet"): continue
        df = pd.read_parquet(os.path.join(d, f))
        ci_for = specs[int(f[5:10])].get("ci_for") or []  # estimators whose intervals were requested in this cell
        meta = [m for m in META if m in df.columns]
        for k, g in df.groupby(["outcome", "estimator"], observed=True):
            e = g["err"].dropna().values; R = len(e)
            rec = {m: g[m].iloc[0] for m in meta}
            rec["cell"] = f
            rec.update(R=R, n_nan=len(g) - R, gate=float(g["gate"].iloc[0]))
            if R >= 2:
                rmse = float(np.sqrt(np.mean(e ** 2)))
                rec.update(bias=e.mean(), bias_se=e.std(ddof=1) / np.sqrt(R), sd=e.std(ddof=1), rmse=rmse,
                           rmse_se=float(np.sqrt(np.var(e ** 2, ddof=1) / R) / (2 * rmse)) if rmse > 0 else np.nan)
                for s in [c for c in g.columns if c.startswith("se_") and k[1] in ci_for and df[c].notna().any()]:
                    ok = g[s].notna() & g["err"].notna()  # reps with a defined estimate and a defined SE
                    rec["def_" + s[3:]] = float(ok.sum() / R)  # share of reps with a defined SE; coverage is over those (amendment 6)
                    rec["cov_" + s[3:]] = float((np.abs(g["err"][ok]) <= 1.96 * g[s][ok]).mean()) if ok.any() else np.nan; rec["width_" + s[3:]] = float(2 * 1.96 * g[s][ok].mean()) if ok.any() else np.nan
                if "L" in g and g["L"].notna().any(): rec["L_mean"] = float(g["L"].mean())
                for c in ("share_T", "share_C", "n_sel"):
                    if c in g and g[c].notna().any(): rec[c] = float(g[c].mean())
            out.append(rec)
    return pd.DataFrame(out)

if __name__ == "__main__":
    grid = sys.argv[1]
    s = cells_summary(grid); os.makedirs(os.path.join(C.RES, "summary"), exist_ok=True)
    p = os.path.join(C.RES, "summary", grid + "_cells.csv"); s.to_csv(p, index=False, float_format="%.6g"); print(p, len(s))
