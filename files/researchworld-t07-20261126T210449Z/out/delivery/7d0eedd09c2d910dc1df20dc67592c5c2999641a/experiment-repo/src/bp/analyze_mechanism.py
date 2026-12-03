"""Mechanism checks behind the two-family result (Outline 2b gates, story-repo#5): same-model regime contrasts, shrinkage regressions of the signed bias,
rho^2 by rank block (bottom-tail check), the demeaned source-only diagnostic (K2) and an interpolation check of the items-saved formula.

All bootstraps here resample organisations only (one resample per replicate shared by all benchmarks and by both sides of a contrast); the 100 subset draws are
already averaged inside `cells.parquet`, so their Monte-Carlo error is not in these CIs (stated in the MANIFEST).
Headline subset throughout: test models with true accuracy in [5%, 95%] (non-degenerate), as in the PREREG; `subset = all` is also given.

usage: python -m bp.analyze_mechanism CELLS_DIR RAW_DIR OUT_DIR
"""
import sys, os, glob
import numpy as np
import pandas as pd
from scipy.stats import spearmanr, pearsonr
from .boot import FamBoot
from .analyze_primary import NICE

B = 2000
METHODS = [m for m in NICE if m != "rand_mean"]
N_GRID = (10, 25, 50, 100, 200)
# guessing rate (%) fixed by the item format: 4-choice items (arc_challenge, gpqa), 10-choice items (mmlu_pro); the other benchmarks have mixed or open formats (NaN)
CHANCE = {"arc_challenge": 25.0, "gpqa": 25.0, "mmlu_pro": 10.0}


def pct(a):
    """95% percentile interval; replicates in which a benchmark has no resampled test model are NaN (R1 top-5% of openllm_math has 5 organisations) and are dropped."""
    return np.nanpercentile(a, 2.5), np.nanpercentile(a, 97.5)


def subsets(df):
    return (("non-degenerate", df[(df.truth >= .05) & (df.truth <= .95)]), ("all", df))


def load_cells(cells_dir):
    c = pd.read_parquet(f"{cells_dir}/cells.parquet")
    f = pd.read_parquet(f"{cells_dir}/folds.parquet")
    c = c.merge(f[["bench", "fold", "src_mean_acc", "src_max_acc"]], on=["bench", "fold"], how="left")
    c["group"] = np.where(c.fold.str.startswith("r0_"), "R0", np.where(c.fold.str.startswith("thin_rand"), "thin_rand", c.fold))
    return c


def same_model(c, fb, out):
    """Same test models, different regime: the models of a hold-out block (top-10%, bottom-10%, mid blocks) evaluated in R0 (each model in exactly one R0 fold,
    its sources = a random 90% of the other models) and in their own regime. Ratio = MAE of the method / MAE of the random mean on those models, per benchmark,
    equal-weight mean over benchmarks; the contrast own - R0 isolates the regime (what the sources contain) from the models."""
    rows = []
    sets = {"top-10% (R1)": ["r1_10"], "bottom-10% (r2_0)": ["r2_0"], "mid-block (r2_4, r2_5)": ["r2_4", "r2_5"], "top-5% (R1)": ["r1_5"], "top-20% (R1)": ["r1_20"]}
    for n in (50, 100):
        cn = c[(c.n == n)]
        for sname, folds in sets.items():
            own = cn[cn.fold.isin(folds)]
            if own.empty:
                continue
            keys = own[["bench", "model"]].drop_duplicates()
            r0 = cn[(cn.group == "R0")].merge(keys, on=["bench", "model"])
            for subset, o_s in subsets(own):
                ok = o_s[["bench", "model"]].drop_duplicates()
                o = o_s
                z = r0.merge(ok, on=["bench", "model"])
                per = {}
                for tag, d in (("own", o), ("R0", z)):
                    piv = d.pivot_table(index=["bench", "model", "family"], columns="method", values="mae").reset_index()
                    per[tag] = piv
                for m in METHODS:
                    stats = {}
                    for tag in ("own", "R0"):
                        piv = per[tag]
                        if m not in piv:
                            break
                        vals = []
                        for b, g in piv.groupby("bench", sort=True):
                            W = fb.W(g.family.values)
                            sw = np.maximum(W.sum(1), 1e-12)
                            a = (W @ g[m].values) / sw
                            r = (W @ g["rand_mean"].values) / sw
                            vals.append(np.concatenate([[g[m].mean() / g["rand_mean"].mean()], a[:] / r[:]]))
                        stats[tag] = np.stack(vals, 1)  # (B+1, nbench)
                        stats[tag + "_b"] = sorted(piv.bench.unique())
                    if "own" not in stats or "R0_b" not in stats or stats["own_b"] != stats["R0_b"]:
                        continue
                    ro, rr = stats["own"].mean(1), stats["R0"].mean(1)
                    d_ = ro - rr
                    rows.append(dict(models=sname, models_subset=subset, n=n, method=m, method_name=NICE[m], ratio_own_regime=ro[0], ratio_own_lo=pct(ro[1:])[0], ratio_own_hi=pct(ro[1:])[1],
                                     ratio_in_R0=rr[0], ratio_R0_lo=pct(rr[1:])[0], ratio_R0_hi=pct(rr[1:])[1], diff_own_minus_R0=d_[0], diff_lo=pct(d_[1:])[0], diff_hi=pct(d_[1:])[1],
                                     n_models=int(len(per["own"])), n_benchmarks=len(stats["own_b"])))
    pd.DataFrame(rows).to_csv(f"{out}/mech_same_model_contrast.csv", index=False)
    print("same-model done", flush=True)


def wls_slope(W, x, y):
    """(B,) weighted least-squares slope of y on x for each row of the weight matrix W (B, M)."""
    sw = np.maximum(W.sum(1), 1e-12)
    mx = (W @ x) / sw
    my = (W @ y) / sw
    sxy = (W * (x[None] - mx[:, None]) * (y[None] - my[:, None])).sum(1)
    sxx = (W * (x[None] - mx[:, None]) ** 2).sum(1)
    return sxy / np.maximum(sxx, 1e-12)


def shrinkage(c, fb, out):
    """Signed bias (estimate - truth, points, mean over the 100 draws) regressed on (a) the test model's true score minus the best source score (margin) and
    (b) its true score minus the mean source score: a slope of -lambda on (b) is shrinkage toward the source mean by the factor lambda. Per benchmark within a
    regime group, then equal-weight mean of the slopes over benchmarks (CI: organisation bootstrap)."""
    rows = []
    groups = {"R0 random": c.group == "R0", "R1 top-10%": c.fold == "r1_10", "Control: mid-block (r2_4,r2_5)": c.fold.isin(["r2_4", "r2_5"]),
              "Control: bottom-10% (r2_0)": c.fold == "r2_0", "Control: top-10%, weakest-50% sources": c.fold == "thin_top",
              "R0 + R1 top-10% + R2 blocks (all test models once per fold)": c.fold.str.startswith(("r0_", "r1_10", "r2_"))}
    for gname, mask in groups.items():
        for n in (50, 100):
            d0 = c[mask & (c.n == n)]
            if d0.empty:
                continue
            for subset, d in subsets(d0):
                for m in METHODS + ["rand_mean"]:
                    dm = d[d.method == m]
                    sl = {"margin": [], "from_source_mean": []}
                    meanbias = []
                    for b, g in dm.groupby("bench", sort=True):
                        if len(g) < 8 or g.family.nunique() < 4:
                            continue
                        W = fb.W(g.family.values)
                        y = g.bias.values * 100
                        W = np.vstack([np.ones((1, len(g))), W])  # row 0 = point estimate (unit weights)
                        xm = (g.truth - g.src_max_acc).values * 100
                        xs = (g.truth - g.src_mean_acc).values * 100
                        sl["margin"].append(wls_slope(W, xm, y))
                        sl["from_source_mean"].append(wls_slope(W, xs, y))
                    if not sl["margin"]:
                        continue
                    for xn, v in sl.items():
                        v = np.stack(v, 1).mean(1)
                        rows.append(dict(regime=gname, models_subset=subset, n=n, method=m, method_name=NICE[m], regressor=xn, slope_bias_pts_per_pt=v[0], ci_lo=pct(v[1:])[0], ci_hi=pct(v[1:])[1],
                                         n_benchmarks=len(sl[xn]), n_models=len(dm.drop_duplicates(["bench", "fold", "model"]))))
    pd.DataFrame(rows).to_csv(f"{out}/mech_shrinkage.csv", index=False)
    print("shrinkage done", flush=True)


def rho2_blocks(raw, c, out):
    """rho^2 of the regression predictors by rank block (R2 blocks 0..9; block 9 = R1 top-10%) and in R0 for the same models: is the bottom-tail loss a property of the models
    (rho^2 low in R0 as well) or of the regime?"""
    r = pd.concat([pd.read_parquet(p) for p in sorted(glob.glob(f"{raw}/rho2_*.parquet")) if "thin" not in p])
    keep = ["bench", "fold", "model", "truth", "rho2_s", "rho2_sf", "rho2_pca5"]
    r = r[keep]
    r["group"] = np.where(r.fold.str.startswith("r0_"), "R0", r.fold)
    blk = r[r.fold.str.startswith("r2_") | (r.fold == "r1_10")].copy()
    blk["rank_block"] = blk.fold.map(lambda f: 9 if f == "r1_10" else int(f[3:]))
    rows = []
    for subset, d in subsets(blk.drop_duplicates(["bench", "rank_block", "model"])):
        for (b, k), g in d.groupby(["bench", "rank_block"]):
            ids = g[["bench", "model"]]
            z = r[r.group == "R0"].merge(ids, on=["bench", "model"])
            z = z[(z.truth >= .05) & (z.truth <= .95)] if subset == "non-degenerate" else z
            for col in ("rho2_s", "rho2_sf", "rho2_pca5"):
                rows.append(dict(benchmark=b, rank_block=k, models_subset=subset, predictor=col, n_models=len(g), mean_accuracy_pct=g.truth.mean() * 100,
                                 rho2_own_regime=g[col].mean(), rho2_same_models_in_R0=z[col].mean() if len(z) else np.nan,
                                 chance_level_pct=CHANCE.get(b, np.nan)))
    t = pd.DataFrame(rows)
    t.to_csv(f"{out}/mech_rho2_by_rank_block.csv", index=False)
    print("rho2 blocks done", flush=True)


def k2_demeaned(raw, out):
    """Source-only diagnostic of the fold vs its realised rho^2, after subtracting each benchmark's mean over its folds (within-benchmark association)."""
    f = pd.read_csv(f"{out}/k2_folds.csv")
    rng = np.random.default_rng(0)
    rows = []
    for feat in ("s", "sf", "pca5", "ridge_cv"):
        for diag in ("top", "rand"):
            for scope, mask in (("all folds", np.ones(len(f), bool)), ("top-k% and rank-block folds", (f.fold.str.startswith("r1_") | f.fold.str.startswith("r2_")).values)):
                g = f[mask].copy()
                g["x"] = g[f"pseudo_{diag}_{feat}"] - g.groupby("bench")[f"pseudo_{diag}_{feat}"].transform("mean")
                g["y"] = g[f"rho2_{feat}"] - g.groupby("bench")[f"rho2_{feat}"].transform("mean")
                x, y = g.x.values, g.y.values
                ok = np.isfinite(x) & np.isfinite(y)
                x, y = x[ok], y[ok]
                bs = []
                for _ in range(1000):
                    i = rng.integers(0, len(x), len(x))
                    bs.append(spearmanr(x[i], y[i])[0])
                rows.append(dict(predictor=feat, diagnostic="pseudo_" + diag, scope=scope, folds=len(x), spearman_demeaned=spearmanr(x, y)[0],
                                 ci_lo=pct(np.array(bs))[0], ci_hi=pct(np.array(bs))[1], pearson_demeaned=pearsonr(x, y)[0]))
    pd.DataFrame(rows).to_csv(f"{out}/mech_k2_demeaned.csv", index=False)
    print("k2 demeaned done", flush=True)


def items_saved_check(c, out):
    """Point-estimate check of the items-saved formula n_eff/n = 1/(r^2 (1-n/N) + n/N): the n at which the random mean's MAE (log-log interpolation of its MAE over
    n in {10,25,50,100,200}) equals the method's MAE, per benchmark, mean of n_eff/n over benchmarks; censored at 200 (a lower bound)."""
    from .data import load
    Ns = {b: load(b)[0].shape[1] for b in c.bench.unique()}
    rows = []
    for gname, mask in (("R1 top-10%", c.fold == "r1_10"), ("R0 random", c.group == "R0")):
        d = c[mask]
        d = d[(d.truth >= .05) & (d.truth <= .95)]
        mae = d.groupby(["bench", "n", "method"]).mae.mean().reset_index()
        for n in (50, 100):
            for m in METHODS:
                f_, i_, cens = [], [], 0
                for b in sorted(mae.bench.unique()):
                    x = mae[mae.bench == b]
                    rm = x[x.method == "rand_mean"].set_index("n").mae.reindex(N_GRID).values
                    mm = x[(x.method == m) & (x.n == n)].mae.values
                    if len(mm) == 0 or np.isnan(rm).any():
                        continue
                    r = mm[0] / rm[N_GRID.index(n)]
                    N = Ns[b]
                    f_.append(1.0 / (r ** 2 * (1 - n / N) + n / N))
                    # interpolation of log n against log MAE (decreasing)
                    ln, lm = np.log(N_GRID), np.log(rm)
                    t = np.log(mm[0])
                    if t < lm[-1]:
                        ne = float(N_GRID[-1]); cens += 1
                    elif t > lm[0]:
                        ne = float(N_GRID[0])
                    else:
                        ne = float(np.exp(np.interp(-t, -lm, ln)))
                    i_.append(ne / n)
                rows.append(dict(regime=gname, n=n, method=m, method_name=NICE[m], n_eff_over_n_formula=np.mean(f_), n_eff_over_n_interpolated=np.mean(i_),
                                 benchmarks_censored_at_200=cens, n_benchmarks=len(f_)))
    pd.DataFrame(rows).to_csv(f"{out}/mech_items_saved_check.csv", index=False)
    print("items-saved check done", flush=True)


MARGIN_BINS = [-np.inf, 0, 2, 5, 10, 20, np.inf]
MARGIN_GROUPS = {"R0 random": lambda c: c.group == "R0", "R1 top-10%": lambda c: c.fold == "r1_10", "R1 top-5% (post hoc)": lambda c: c.fold == "r1_5",
                 "R1 top-20% (post hoc)": lambda c: c.fold == "r1_20", "Control: top-10%, weakest-50% sources": lambda c: c.fold == "thin_top",
                 "Control: random hold-out, half sources": lambda c: c.fold.str.startswith("thin_rand"),
                 "All regimes and controls pooled (cells)": lambda c: np.ones(len(c), bool)}


def margin_tables(c, fb, out):
    """Margin = true score minus the best source score (points). (a) distribution of the margin per regime (non-degenerate test models, one row per model and fold);
    (b) the MAE ratio to the random mean and the signed bias per margin bin, for the corrected and the prediction-only family and per method: per benchmark with
    >= 3 test models in the bin, then equal-weight mean over those benchmarks (so n_benchmarks changes between bins). CI: organisation bootstrap."""
    from .analyze_nested import CORRECTED, PRED_ONLY
    dist, rows = [], []
    for gname, f in MARGIN_GROUPS.items():
        d0 = c[f(c) & (c.n == 100)]
        if d0.empty:
            continue
        for subset, d in subsets(d0):
            u = d[d.method == "rand_mean"].copy()
            u["margin"] = (u.truth - u.src_max_acc) * 100
            q = u.margin.quantile([0, .05, .25, .5, .75, .95, 1]).values
            dist.append(dict(regime=gname, models_subset=subset, n_cells=len(u), n_benchmarks=u.bench.nunique(), margin_min=q[0], margin_p5=q[1], margin_p25=q[2], margin_median=q[3],
                             margin_p75=q[4], margin_p95=q[5], margin_max=q[6], share_margin_positive=(u.margin > 0).mean()))
        for n in (50, 100):
            dn = c[f(c) & (c.n == n)]
            for subset, d in subsets(dn):
                d = d.copy()
                d["margin"] = (d.truth - d.src_max_acc) * 100
                d["bin"] = pd.cut(d.margin, MARGIN_BINS)
                for bn, g_bin in d.groupby("bin", observed=True):
                    ratios, biases, nmod, nb = [], [], 0, 0
                    meth = [m for m in METHODS if m in set(g_bin.method)]
                    per = {m: [] for m in meth}
                    pbias = {m: [] for m in meth}
                    for b, g in g_bin.groupby("bench", sort=True):
                        piv = g.pivot_table(index=["fold", "model", "family"], columns="method", values="mae").reset_index()
                        pbv = g.pivot_table(index=["fold", "model", "family"], columns="method", values="bias").reset_index()
                        if len(piv) < 3 or g.family.nunique() < 3:
                            continue
                        W = np.vstack([np.ones((1, len(piv))), fb.W(piv.family.values)])
                        sw = np.maximum(W.sum(1), 1e-12)
                        rm = (W @ piv["rand_mean"].values) / sw
                        for m in meth:
                            per[m].append(((W @ piv[m].values) / sw) / rm)
                            pbias[m].append((W @ (pbv[m].values * 100)) / sw)
                        nmod += len(piv); nb += 1
                    if nb == 0:
                        continue
                    R = {m: np.stack(per[m], 1).mean(1) for m in meth}
                    Bs = {m: np.stack(pbias[m], 1).mean(1) for m in meth}
                    stats = dict(R)
                    stats["corrected family"] = np.mean([R[m] for m in CORRECTED if m in R], 0)
                    stats["prediction-only family"] = np.mean([R[m] for m in PRED_ONLY if m in R], 0)
                    bstats = dict(Bs)
                    bstats["corrected family"] = np.mean([Bs[m] for m in CORRECTED if m in Bs], 0)
                    bstats["prediction-only family"] = np.mean([Bs[m] for m in PRED_ONLY if m in Bs], 0)
                    for m, v in stats.items():
                        bv = bstats[m]
                        rows.append(dict(regime=gname, models_subset=subset, n=n, margin_bin_pts=str(bn), method=m, method_name=NICE.get(m, m), ratio=v[0], ratio_lo=pct(v[1:])[0],
                                         ratio_hi=pct(v[1:])[1], signed_bias_pts=bv[0], bias_lo=pct(bv[1:])[0], bias_hi=pct(bv[1:])[1], n_test_cells=nmod, n_benchmarks=nb))
    pd.DataFrame(dist).to_csv(f"{out}/mech_margin_distribution.csv", index=False)
    pd.DataFrame(rows).to_csv(f"{out}/mech_margin_bins.csv", index=False)
    print("margin tables done", flush=True)


def margin_slope(c, fb, out):
    """Within-benchmark slope of the normalised paired difference d = (MAE of the method - MAE of the random mean) / (benchmark mean MAE of the random mean in that
    group) on the margin (true score minus best source score), per 10 points of margin; equal-weight mean of the per-benchmark slopes (benchmark with >= 8 test cells),
    organisation bootstrap. d is about (ratio - 1), so a slope of 0 = gain flat in the margin within the benchmark (no composition effect, unlike the bins)."""
    from .analyze_nested import CORRECTED, PRED_ONLY
    rows = []
    for gname, f in MARGIN_GROUPS.items():
        if gname.startswith("All regimes"):
            continue
        for n in (50, 100):
            d0 = c[f(c) & (c.n == n)]
            if d0.empty:
                continue
            for subset, d in subsets(d0):
                piv = d.pivot_table(index=["bench", "fold", "model", "family", "truth", "src_max_acc"], columns="method", values="mae").reset_index()
                meth = [m for m in METHODS if m in piv]
                sl = {m: [] for m in meth}
                for b, g in piv.groupby("bench", sort=True):
                    if len(g) < 8 or g.family.nunique() < 4:
                        continue
                    W = np.vstack([np.ones((1, len(g))), fb.W(g.family.values)])
                    x = (g.truth - g.src_max_acc).values * 10
                    base = g["rand_mean"].mean()
                    for m in meth:
                        sl[m].append(wls_slope(W, x, (g[m] - g["rand_mean"]).values / base))
                if not sl[meth[0]]:
                    continue
                S = {m: np.stack(v, 1).mean(1) for m, v in sl.items()}
                S["corrected family"] = np.mean([S[m] for m in CORRECTED if m in S], 0)
                S["prediction-only family"] = np.mean([S[m] for m in PRED_ONLY if m in S], 0)
                for m, v in S.items():
                    rows.append(dict(regime=gname, models_subset=subset, n=n, method=m, method_name=NICE.get(m, m), slope_per_10pts_margin=v[0], ci_lo=pct(v[1:])[0], ci_hi=pct(v[1:])[1],
                                     n_benchmarks=len(sl[meth[0]]), n_test_cells=len(piv)))
    pd.DataFrame(rows).to_csv(f"{out}/mech_margin_slope.csv", index=False)
    print("margin slope done", flush=True)


if __name__ == "__main__":
    cells_dir, raw, out = sys.argv[1:4]
    np.seterr(divide="ignore", invalid="ignore")
    c = load_cells(cells_dir)
    fb = FamBoot(c.family.unique(), B=B, seed=1)
    same_model(c, fb, out)
    shrinkage(c, fb, out)
    rho2_blocks(raw, c, out)
    k2_demeaned(raw, out)
    items_saved_check(c, out)
    margin_tables(c, fb, out)
    margin_slope(c, fb, out)
