"""K2, within benchmark, with a bootstrap that resamples organisations of the test models (not folds), and the paired contrast of the two diagnostics.

Per fold (benchmark, fold) the realised quantity is the weighted mean over the fold's test models of either
  rho2   : the model's in-sample R^2 of its item correctness on the predictor (as in `mech_k2_demeaned.csv`), or
  ratio  : sum(MAE of reg_<predictor> at n = 100) / sum(MAE of the random mean at n = 100)  (expected to fall as the diagnostic rho^2 rises).
The diagnostic of the fold (source-only: `pseudo_top` = the strongest 10% of sources play test models, `pseudo_rand` = a random 10% of sources do) is fixed.
Benchmark means over the folds present are removed from both before the Spearman correlation. In each of B replicates organisations are resampled with
replacement (one resample for all benchmarks and folds), the models' weights are the organisation counts, and the fold means are recomputed; folds without a
resampled model drop out. The CI therefore carries the variability of the test models (they are shared between folds of different regimes) but conditions on the
source pools behind each diagnostic. Resampling thins the models per fold, which pulls the correlations toward 0 (`*_boot_mean` shows it, and the percentile
interval can then leave the point estimate near an edge); `diff_basic_*` is the basic (reflected) interval of the difference. The difference `top - rand` is paired (same folds, same resample, same realised quantity).

usage: python -m bp.analyze_k2org CELLS_DIR RAW_DIR OUT_DIR
"""
import sys
import numpy as np
import pandas as pd
from scipy.stats import rankdata
from .boot import FamBoot
from .analyze_mechanism import load_cells, pct
from .analyze_account import load_rho

B = 2000
FEATS = {"s": "reg_s", "sf": "reg_sf", "pca5": "reg_pca5", "ridge_cv": None}


def spear(x, y):
    ok = np.isfinite(x) & np.isfinite(y)
    if ok.sum() < 5:
        return np.nan
    a, b = rankdata(x[ok]), rankdata(y[ok])
    a, b = a - a.mean(), b - b.mean()
    d = np.sqrt((a * a).sum() * (b * b).sum())
    return (a * b).sum() / d if d > 0 else np.nan


def demean(v, bench):
    out = v.copy()
    for b in np.unique(bench):
        m = (bench == b) & np.isfinite(v)
        if m.any():
            out[m] = v[m] - v[m].mean()
    return out


def main(cells_dir, raw, out):
    c = load_cells(cells_dir)
    rho = load_rho(raw).reset_index(drop=True)
    c100 = c[c.n == 100].pivot_table(index=["bench", "fold", "model"], columns="method", values="mae").reset_index()
    rho = rho.merge(c100, on=["bench", "fold", "model"], how="left")
    fb = FamBoot(c.family.unique(), B=B, seed=2)
    key = rho.bench + "|" + rho.fold
    fk = pd.Series(key.unique())
    gi = pd.Categorical(key, categories=fk).codes
    G = len(fk)
    ind = np.zeros((len(rho), G))
    ind[np.arange(len(rho)), gi] = 1
    bench_g = np.array([k.split("|")[0] for k in fk])
    fold_g = np.array([k.split("|")[1] for k in fk])
    scopes = {"all folds (as mech_k2_demeaned.csv)": np.ones(G, bool), "R0 folds only": np.char.startswith(fold_g, "r0_"),
              "R1 + R2 folds (strong tail, mid, bottom blocks)": np.char.startswith(fold_g, "r1_") | np.char.startswith(fold_g, "r2_")}
    nd = ((rho.truth >= .05) & (rho.truth <= .95)).values
    Wall = fb.W(rho.family.values)  # (B, M)
    rows = []
    for sname, sub in (("non-degenerate", nd), ("all", np.ones(len(rho), bool))):
        W = np.vstack([np.ones(len(rho)), Wall]) * sub  # row 0: point estimate (unit weights)
        S = W @ ind
        for feat, reg in FEATS.items():
            outcomes = {"realised rho2": (rho[f"rho2_{feat}"].values, None)}
            if reg:
                outcomes["realised MAE ratio, n=100"] = (rho[reg].values, rho["rand_mean"].values)
            diag = {d: np.array([rho.loc[gi == g, f"pseudo_{d}_{feat}"].iloc[0] for g in range(G)]) for d in ("top", "rand")}
            for oname, (num, den) in outcomes.items():
                with np.errstate(divide="ignore", invalid="ignore"):
                    if den is None:
                        y = (W * np.nan_to_num(num)) @ ind / S
                    else:
                        y = (W * np.nan_to_num(num)) @ ind / ((W * np.nan_to_num(den)) @ ind)
                y[S == 0] = np.nan
                for scope, sm in scopes.items():
                    est = {d: [] for d in diag}
                    dif = []
                    for r in range(B + 1):
                        yy = np.where(sm, y[r], np.nan)
                        yd = demean(yy, bench_g)
                        s = {d: spear(demean(np.where(np.isfinite(yy), diag[d], np.nan), bench_g), yd) for d in diag}
                        for d in diag:
                            est[d].append(s[d])
                        dif.append(s["top"] - s["rand"])
                    row = dict(predictor=feat, realised=oname, subset=sname, scope=scope, folds=int(np.isfinite(y[0][sm]).sum()))
                    for d in diag:
                        a = np.array(est[d])
                        row[f"spearman_{d}"], (row[f"{d}_lo"], row[f"{d}_hi"]) = a[0], pct(a[1:])
                        row[f"{d}_boot_mean"] = np.nanmean(a[1:])
                    a = np.array(dif)
                    row["diff_top_minus_rand"], (row["diff_lo"], row["diff_hi"]) = a[0], pct(a[1:])
                    row["diff_boot_mean"] = np.nanmean(a[1:])
                    row["diff_basic_lo"], row["diff_basic_hi"] = 2 * a[0] - row["diff_hi"], 2 * a[0] - row["diff_lo"]
                    rows.append(row)
        print(sname, "done", flush=True)
    pd.DataFrame(rows).to_csv(f"{out}/mech_k2_org_bootstrap.csv", index=False)


if __name__ == "__main__":
    cells_dir, raw, out = sys.argv[1:4]
    main(cells_dir, raw, out)
