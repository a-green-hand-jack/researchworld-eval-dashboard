"""Ceiling check (story-repo#8, check 2; post hoc, labelled so): is the loss of the corrected gain at a large margin the rho^2 of the covariate
predictor falling for a test model far above its sources?

Per test model of the top-k% hold-outs (R1 top-5/10/20%), the source-count control (thin_top: the same top-10% test models, sources = the weakest 50% of the
models) and, as reference, R0 (random hold-out):
  rho2_s, rho2_sf   in-sample R^2 of the calibrated source-mean predictor (reg_s) and of source mean + strong-source mean (reg_sf) over all N items (n-independent;
                    from results/raw/rho2_*.parquet),
  unique_share      share of the items the test model solves that NO source solves (a),
  accuracy          the test model's full-data accuracy (b),
  ratio_reg_*       MAE of reg_s / reg_sf over the MAE of the random mean at n = 100 items (draw-averaged, results/cells).
Outputs: ceiling_models.csv (one row per test model), ceiling_by_regime.csv (per benchmark and regime: Spearman rho2 vs (a) and vs (b), mean rho2 by tercile of
(a) and of (b), with the equal-weight mean over benchmarks; CI = organisation bootstrap), ceiling_paired_thin_top.csv (thin_top minus R1 top-10% on the SAME models:
the test model, its accuracy and its items are held fixed, only the sources change; slope of the change in rho2 on the change in unique_share, per benchmark and
equal-weight mean; organisation bootstrap).

usage: python -m bp.analyze_rho2_unique RAW CELLS_DIR OUT_DIR
"""
import sys, glob
import numpy as np
import pandas as pd
from scipy.stats import rankdata
from . import data
from .boot import FamBoot

B = 2000
REGIMES = {"R1 top-10%": ["r1_10"], "R1 top-5%": ["r1_5"], "R1 top-20%": ["r1_20"], "Control: top-10%, weakest-50% sources": ["thin_top"], "R0 random": None}
RHO = ("rho2_s", "rho2_sf")


def pct(a):
    a = a[1:]
    a = a[np.isfinite(a)]
    return (np.percentile(a, 2.5), np.percentile(a, 97.5)) if len(a) > 50 else (np.nan, np.nan)


def rho2_of(raw, b):
    """rho2 tables of a benchmark: main file plus the source-count control files (rho2_thin_<bench>*.parquet; mmlu_pro is split in parts a, b)."""
    ps = [f"{raw}/rho2_{b}.parquet"] + sorted(glob.glob(f"{raw}/rho2_thin_{b}.parquet") + glob.glob(f"{raw}/rho2_thin_{b}_?.parquet"))
    return pd.concat([pd.read_parquet(p) for p in ps]).drop_duplicates(["fold", "model"])


def models_table(raw, cells_dir):
    cells = pd.read_parquet(f"{cells_dir}/cells.parquet")
    c = cells[(cells.n == 100) & cells.method.isin(["reg_s", "reg_sf", "rand_mean"])].pivot_table(index=["bench", "fold", "model"], columns="method", values="mae").reset_index()
    c["ratio_reg_s"], c["ratio_reg_sf"] = c.reg_s / c.rand_mean, c.reg_sf / c.rand_mean
    rows = []
    for b in data.OPENLLM:
        Y, names, fam = data.load(b)
        for reg in ("r1_5", "r1_10", "r1_20", "thin_top", "r0"):
            for fname, src, te in data.folds(Y, fam, reg):
                solved_by_src = Y[src].max(0) > 0  # item solved by at least one source
                for m in te:
                    sol = Y[m] > 0
                    rows.append(dict(bench=b, fold=fname, model=int(m), family=fam[m], accuracy=float(Y[m].mean()), unique_share=float((sol & ~solved_by_src).sum() / max(sol.sum(), 1)),
                                     items_unsolved_by_all_sources=float((~solved_by_src).mean()), n_sources=len(src), margin_pts=float((Y[m].mean() - Y[src].mean(1).max()) * 100)))
    t = pd.DataFrame(rows)
    rr = pd.concat([rho2_of(raw, b)[["bench", "fold", "model", *RHO]] for b in data.OPENLLM])
    t = t.merge(rr, on=["bench", "fold", "model"], how="left").merge(c[["bench", "fold", "model", "ratio_reg_s", "ratio_reg_sf"]], on=["bench", "fold", "model"], how="left")
    t["regime"] = np.where(t.fold.str.startswith("r0_"), "R0 random", t.fold.map({"r1_10": "R1 top-10%", "r1_5": "R1 top-5%", "r1_20": "R1 top-20%", "thin_top": "Control: top-10%, weakest-50% sources"}))
    t["non_degenerate"] = (t.accuracy >= .05) & (t.accuracy <= .95)
    return t


def spearman_w(x, y, W):
    """Spearman correlation under each row of the organisation-resample count matrix W (R, M) as case weights (ranks of the original sample, weighted Pearson)."""
    rx, ry = rankdata(x), rankdata(y)
    sw = W.sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        mx, my = (W @ rx) / sw, (W @ ry) / sw
        sxx, syy = (W * (rx[None] - mx[:, None]) ** 2).sum(1), (W * (ry[None] - my[:, None]) ** 2).sum(1)
        r = (W * (rx[None] - mx[:, None]) * (ry[None] - my[:, None])).sum(1) / np.sqrt(np.maximum(sxx * syy, 1e-12))
    return np.where((sw > 3) & (sxx * syy > 1e-9), r, np.nan)  # constant x or y (e.g. unique_share = 0 for every model): undefined


def tercile_means(x, y, W):
    """Weighted mean of y in the terciles of x under each row of W: list of 3 arrays (R,). Cut points = 1/3, 2/3 quantiles of the original sample; ties go to the lower group, so a pile of zeros fills the first."""
    g = np.digitize(x, np.quantile(x, [1 / 3, 2 / 3]), right=True)
    out = []
    for k in range(3):
        m = (g == k).astype(float)
        den = W @ m
        with np.errstate(invalid="ignore", divide="ignore"):
            out.append(np.where(den > 0, (W @ (y * m)) / den, np.nan))
    return out


POOLED = "R1 top-10% + thin_top (same models, two source sets)"
XVARS = {"unique_share": "unique_share", "accuracy": "accuracy", "margin": "margin_pts"}


def by_regime(t, fb, out):
    rows = []
    for subset in ("non-degenerate", "all"):
        d0 = t[t.non_degenerate] if subset == "non-degenerate" else t
        for reg in list(REGIMES) + [POOLED]:
            sel = d0[d0.regime.isin(["R1 top-10%", "Control: top-10%, weakest-50% sources"])] if reg == POOLED else d0[d0.regime == reg]
            for rho in RHO:
                per = {}
                for b, g in sel.groupby("bench", sort=True):
                    g = g[np.isfinite(g[rho]) & np.isfinite(g.ratio_reg_s)]
                    if len(g) < 8 or g.family.nunique() < 4:
                        continue
                    W = np.vstack([np.ones((1, len(g))), fb.W(g.family.values)])
                    y = g[rho].values
                    st = {"mean_rho2": (W @ y) / W.sum(1)}
                    for xn, col in XVARS.items():
                        x = g[col].values
                        st[f"spearman_rho2_vs_{xn}"] = spearman_w(x, y, W)
                        for k, v in enumerate(tercile_means(x, y, W)):
                            st[f"mean_rho2_{xn}_tercile{k + 1}"] = v
                        st[f"mean_{xn}"] = (W @ x) / W.sum(1)
                        rcol = "ratio_reg_s" if rho == "rho2_s" else "ratio_reg_sf"
                        st[f"spearman_mae_ratio_vs_{xn}"] = spearman_w(x, g[rcol].values, W)
                    st["spearman_mae_ratio_vs_rho2"] = spearman_w(y, g["ratio_reg_s" if rho == "rho2_s" else "ratio_reg_sf"].values, W)
                    per[b] = (st, len(g))
                    for q, v in st.items():
                        rows.append(dict(models_subset=subset, regime=reg, predictor=rho, bench=b, quantity=q, value=v[0], lo=pct(v)[0], hi=pct(v)[1], n_models=len(g)))
                if not per:
                    continue
                for q in next(iter(per.values()))[0]:
                    v = np.nanmean(np.stack([s[q] for s, _ in per.values()], 1), 1)
                    rows.append(dict(models_subset=subset, regime=reg, predictor=rho, bench="ALL (equal weight over benchmarks)", quantity=q, value=v[0], lo=pct(v)[0], hi=pct(v)[1],
                                     n_models=sum(n for _, n in per.values())))
    pd.DataFrame(rows).to_csv(f"{out}/ceiling_by_regime.csv", index=False)


def paired(t, fb, out):
    """thin_top minus R1 top-10% on the same models (same accuracy, same items): the change of rho^2 and of the MAE ratio against the change of the unique share."""
    a = t[t.fold == "r1_10"].set_index(["bench", "model"])
    b_ = t[t.fold == "thin_top"].set_index(["bench", "model"])
    j = a.join(b_, lsuffix="_r1", rsuffix="_thin", how="inner").reset_index()
    assert (np.abs(j.accuracy_r1 - j.accuracy_thin) < 1e-9).all()
    rows = []
    for subset in ("non-degenerate", "all"):
        d0 = j[j.non_degenerate_r1] if subset == "non-degenerate" else j
        for resp in ("rho2_s", "rho2_sf", "ratio_reg_s", "ratio_reg_sf"):
            per = {}
            for bn, g in d0.groupby("bench", sort=True):
                g = g[np.isfinite(g[resp + "_r1"]) & np.isfinite(g[resp + "_thin"])]
                if len(g) < 8 or g.family_r1.nunique() < 4:
                    continue
                W = np.vstack([np.ones((1, len(g))), fb.W(g.family_r1.values)])
                sw = W.sum(1)
                dy = (g[resp + "_thin"] - g[resp + "_r1"]).values
                du = (g.unique_share_thin - g.unique_share_r1).values
                mx, my = (W @ du) / sw, (W @ dy) / sw
                slope = (W * (du[None] - mx[:, None]) * (dy[None] - my[:, None])).sum(1) / np.maximum((W * (du[None] - mx[:, None]) ** 2).sum(1), 1e-12)
                st = {"mean_change_thin_minus_R1": my, "mean_change_unique_share": mx, "slope_change_on_change_in_unique_share": slope,
                      "spearman_change_vs_change_in_unique_share": spearman_w(du, dy, W)}
                per[bn] = (st, len(g))
                for q, v in st.items():
                    rows.append(dict(models_subset=subset, response=resp, bench=bn, quantity=q, value=v[0], lo=pct(v)[0], hi=pct(v)[1], n_models=len(g)))
            for q in next(iter(per.values()))[0]:
                v = np.nanmean(np.stack([s[q] for s, _ in per.values()], 1), 1)
                rows.append(dict(models_subset=subset, response=resp, bench="ALL (equal weight over benchmarks)", quantity=q, value=v[0], lo=pct(v)[0], hi=pct(v)[1],
                                 n_models=sum(n for _, n in per.values())))
    pd.DataFrame(rows).to_csv(f"{out}/ceiling_paired_thin_top.csv", index=False)


if __name__ == "__main__":
    raw, cells_dir, out = sys.argv[1:4]
    t = models_table(raw, cells_dir)
    t.to_csv(f"{out}/ceiling_models.csv", index=False)
    fams = sorted({f for b in data.OPENLLM for f in data.load(b)[2]})
    fb = FamBoot(fams, B=B, seed=3)
    by_regime(t, fb, out)
    paired(t, fb, out)
    print("ceiling done", flush=True)
