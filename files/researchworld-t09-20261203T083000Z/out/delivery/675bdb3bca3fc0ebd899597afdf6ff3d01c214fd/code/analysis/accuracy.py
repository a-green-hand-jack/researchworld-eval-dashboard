"""E1 analyses (H4, H6 and the main accuracy comparison) from the per-replicate table results/E1.parquet.
Writes to results/summary/:
  E1_accuracy_by_shape.csv  per outcome shape x estimator over the 5 graph families (default gamma=1, delta=0): median/min/max
                            relative RMSE and relative bias across graph families, and the share of families where the
                            estimator beats dm / ht0.75.
  E1_paired.csv             paired per-replicate squared-error differences (same graph instance, replicate, assignment).
  E1_cv_vs_error.csv        H4: per graph x shape cell, Spearman correlation across the OLS specifications between the
                            mean cross-validated MSE and the squared GATE error (MSE of the estimate), and the RMSE of
                            the specification chosen per replicate by minimum CV MSE vs the best/worst specification.
Usage: python code/analysis/accuracy.py [results/E1.parquet]"""
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common  # noqa: E402

SPECS = ["reg_frac", "reg_cnt", "reg_int", "reg_quad", "reg_cubic", "reg_2hop", "reg_cov", "reg_deg"]
PAIRS = [("reg_frac", "dm"), ("reg_frac", "ht0.75"), ("reg_frac", "ht1.0"), ("reg_sel", "reg_frac"),
         ("reg_frac", "ridge"), ("refex", "reg_frac"), ("reg_2hop", "reg_frac"), ("reg_frac", "oracle")]
BASE = dict(o_gamma=1.0, o_delta=0.0)


def base_mask(df):
    return (df.o_gamma == 1.0) & (df.o_delta == 0.0) & (df.o_shape != "dyn")


def by_shape(cells):
    b = cells[(cells.o_gamma == 1.0) & (cells.o_delta == 0.0) & (cells.o_shape != "dyn")]
    g = b.groupby(["o_shape", "est", "graph"])[["rrmse", "rbias"]].mean().reset_index()   # mean over graph seeds already in cell
    rows = []
    for (sh, est), d in g.groupby(["o_shape", "est"]):
        r = dict(o_shape=sh, est=est, n_graph_families=len(d),
                 rrmse_med=d.rrmse.median(), rrmse_min=d.rrmse.min(), rrmse_max=d.rrmse.max(),
                 rbias_med=d.rbias.median(), rbias_min=d.rbias.min(), rbias_max=d.rbias.max())
        for ref in ("dm", "ht0.75"):
            o = g[(g.o_shape == sh) & (g.est == ref)].set_index("graph").rrmse
            r[f"share_beats_{ref}"] = float((d.set_index("graph").rrmse < o.reindex(d.graph).values).mean())
        rows.append(r)
    return pd.DataFrame(rows)


def paired(df):
    rows = []
    d0 = df[df.o_shape != "dyn"]
    for (g, sh, gm, dl), d in d0.groupby(["graph", "o_shape", "o_gamma", "o_delta"]):
        for a, b in PAIRS:
            if a not in d or b not in d:
                continue
            ea, eb = (d[a] - d.tau) ** 2, (d[b] - d.tau) ** 2
            ok = ea.notna() & eb.notna()
            if ok.sum() < 30:
                continue
            diff = (ea - eb)[ok]
            rows.append(dict(graph=g, o_shape=sh, o_gamma=gm, o_delta=dl, a=a, b=b, n_pairs=int(ok.sum()),
                             mse_a=ea[ok].mean(), mse_b=eb[ok].mean(), mse_diff=diff.mean(),
                             mse_diff_se=diff.std(ddof=1) / np.sqrt(ok.sum()),
                             log_rmse_ratio=0.5 * np.log(ea[ok].mean() / eb[ok].mean())))
    return pd.DataFrame(rows)


def cv_vs_error(df):
    rows = []
    d0 = df[base_mask(df)]
    for (g, sh), d in d0.groupby(["graph", "o_shape"]):
        sp_ = [s for s in SPECS if s in d and f"{s}_cv" in d]
        cv = d[[f"{s}_cv" for s in sp_]].to_numpy()
        est = d[sp_].to_numpy(); tau = d.tau.to_numpy()[:, None]
        ok = np.isfinite(cv).all(1) & np.isfinite(est).all(1)
        cv, est, tau = cv[ok], est[ok], tau[ok]
        mse = ((est - tau) ** 2).mean(0)
        rho = stats.spearmanr(cv.mean(0), mse)[0]
        pick = cv.argmin(1)
        e_pick = (est[np.arange(len(est)), pick] - tau[:, 0]) ** 2
        rho_rep = np.nanmedian([stats.spearmanr(cv[:, k], np.abs(est[:, k] - tau[:, 0]))[0] for k in range(len(sp_))])
        scale = abs(tau.mean())
        rows.append(dict(graph=g, o_shape=sh, n_rep=int(ok.sum()), rho_cv_vs_mse_across_specs=rho,
                         median_rho_cv_vs_abserr_across_reps=rho_rep,
                         rrmse_cv_selected=np.sqrt(e_pick.mean()) / scale, rrmse_best_spec=np.sqrt(mse.min()) / scale,
                         rrmse_reg_frac=np.sqrt(mse[sp_.index("reg_frac")]) / scale, rrmse_worst_spec=np.sqrt(mse.max()) / scale,
                         best_spec=sp_[int(mse.argmin())], cv_best_spec=sp_[int(cv.mean(0).argmin())]))
    return pd.DataFrame(rows)


def main(path="results/E1.parquet"):
    out = os.path.join(os.path.dirname(path), "summary")
    df = pd.read_parquet(path)
    cells = pd.read_csv(os.path.join(out, "E1_cells.csv"))
    by_shape(cells).to_csv(os.path.join(out, "E1_accuracy_by_shape.csv"), index=False)
    paired(df).to_csv(os.path.join(out, "E1_paired.csv"), index=False)
    cv_vs_error(df).to_csv(os.path.join(out, "E1_cv_vs_error.csv"), index=False)


if __name__ == "__main__":
    main(*sys.argv[1:])
