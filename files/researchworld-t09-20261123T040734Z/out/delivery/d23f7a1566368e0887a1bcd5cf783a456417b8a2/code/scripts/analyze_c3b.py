"""H8 theta x delta map (PREREG A1.6) on grid e13: REG-L / REG-Q / REG-O vs relaxed Hajek at delta in {0,.1,.25,.5,.75}, DM, the declared Lepski rule and the oracle-best delta.
python3 scripts/analyze_c3b.py -> results/summary/c3b_cells.csv (one row per cell x estimator), c3b_map.csv (REG-L vs Hajek-rule / oracle, theta relative to 1 - delta)
Rule: delta_hat = largest delta in the grid such that |est(delta) - est(delta')| <= 1.96 sqrt(se(delta)^2 + se(delta')^2) for all smaller delta' (per replicate, data only);
if no se exists for the smallest delta the replicate falls back to the smallest delta with a finite se, else to DM."""
import numpy as np
import pandas as pd

DEL = [0.0, 0.1, 0.25, 0.5, 0.75]
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from netgate.summ import load_partial  # noqa: E402
# finished grid -> the raw parquet; interim run -> the cell caches of the running job
raw = pd.read_parquet("results/raw/e13.parquet") if os.path.exists("results/raw/e13.parquet") else load_partial("e13", "/hutian/work")
CELL = ["graph.d", "design.p", "tag"]
rng = np.random.default_rng(0)


def col(d): return f"HAJEK-r{d:g}"


def lepski(df):
    E = np.column_stack([df[col(d)].to_numpy() for d in DEL])
    S = np.column_stack([df[col(d) + "_se"].to_numpy() if col(d) + "_se" in df else np.full(len(df), np.nan) for d in DEL])
    out = np.empty(len(df)); pick = np.empty(len(df))
    for i in range(len(df)):
        ok = np.isfinite(S[i]) & np.isfinite(E[i])
        if not ok.any():
            out[i], pick[i] = df["DM"].iloc[i], np.nan
            continue
        j0 = np.argmax(ok)
        best = j0
        for j in range(j0 + 1, len(DEL)):
            if not ok[j]:
                break
            if all(abs(E[i, j] - E[i, k]) <= 1.96 * np.hypot(S[i, j], S[i, k]) for k in range(j0, j) if ok[k]):
                best = j
        out[i], pick[i] = E[i, best], DEL[best]
    return out, pick


def ci(x):
    b = np.array([rng.choice(x, len(x)).mean() for _ in range(300)])
    return np.quantile(b, [0.025, 0.975])


rows, mp = [], []
for key, d in raw.groupby(CELL):
    est = {nm: d[nm].to_numpy() for nm in ["DM", "REG-L", "REG-Q", "REG-O"] + [col(x) for x in DEL]}
    est["Hajek-rule"], pick = lepski(d)
    tau = d["tau"].to_numpy()
    se2 = {nm: (v - tau) ** 2 for nm, v in est.items()}
    rm = {nm: np.sqrt(np.nanmean(v)) for nm, v in se2.items()}
    orc = min((col(x) for x in DEL), key=lambda c: rm[c])
    est["Hajek-oracle"], se2["Hajek-oracle"], rm["Hajek-oracle"] = est[orc], se2[orc], rm[orc]
    scale = 2.0
    for nm in est:
        lo, hi = ci(np.nan_to_num(se2[nm], nan=np.nanmean(se2[nm])))
        rows.append(dict(zip(CELL, key), est=nm, rmse=rm[nm], rmse_lo=np.sqrt(lo), rmse_hi=np.sqrt(hi), bias=np.nanmean(est[nm] - tau), sd=np.nanstd(est[nm]),
                         rmse_norm=rm[nm] / scale, n_nan=int(np.isnan(est[nm]).sum()), n_rep=len(d)))
    th = float(key[2][3:]) if key[2].startswith("thr") else np.nan
    best_delta = float(orc.split("r")[1])
    diff_rule = se2["REG-L"] - se2["Hajek-rule"]; diff_or = se2["REG-L"] - se2["Hajek-oracle"]
    mp.append(dict(zip(CELL, key), theta=th, oracle_delta=best_delta, one_minus_delta_oracle=1 - best_delta, rule_delta_mean=np.nanmean(pick),
                   rmse_REGL=rm["REG-L"], rmse_DM=rm["DM"], rmse_rule=rm["Hajek-rule"], rmse_oracle=rm["Hajek-oracle"],
                   ratio_REGL_over_rule=rm["REG-L"] / rm["Hajek-rule"], ratio_REGL_over_oracle=rm["REG-L"] / rm["Hajek-oracle"],
                   ratio_REGL_over_DM=rm["REG-L"] / rm["DM"],
                   mse_diff_rule_lo=ci(diff_rule)[0], mse_diff_rule_hi=ci(diff_rule)[1],
                   regl_wins_rule=bool(ci(diff_rule)[1] < 0), rule_wins_regl=bool(ci(diff_rule)[0] > 0),
                   frac_rep_exposed_empty=float(np.isnan(pick).mean())))
pd.DataFrame(rows).to_csv("results/summary/c3b_cells.csv", index=False)
M = pd.DataFrame(mp)
M.to_csv("results/summary/c3b_map.csv", index=False)
pd.set_option("display.width", 250, "display.max_columns", 40, "display.max_rows", 300)
print(M.round(3).to_string())
