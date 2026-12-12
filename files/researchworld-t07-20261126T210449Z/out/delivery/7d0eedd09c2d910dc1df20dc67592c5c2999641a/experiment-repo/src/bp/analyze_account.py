"""K1 (rho^2 account), K2 (source-only diagnostic), K3 (bias/variance, margin), K5 (coverage), ranks, K9 (ceilings).

usage: python -m bp.analyze_account CELLS_DIR RAW_DIR OUT_DIR
"""
import sys, os, glob
import numpy as np
import pandas as pd
from .boot import FamBoot
from .analyze_primary import load, NICE

PRED = {"reg_s": ("rho2_s", 1), "reg_sf": ("rho2_sf", 2), "reg_pca5": ("rho2_pca5", 5)}


def pct(a):
    return np.percentile(a, 2.5), np.percentile(a, 97.5)


def load_rho(raw):
    r = pd.concat([pd.read_parquet(p) for p in sorted(glob.glob(f"{raw}/rho2_*.parquet"))])
    return r


def k1(c, rho, out):
    """Predicted vs realised MAE ratio to the random mean, per test model, benchmark and fold."""
    pv = c[c.method.isin(list(PRED) + ["rand_mean"])].pivot_table(index=["bench", "fold", "regime", "model", "n", "family", "truth"], columns="method", values="mae").reset_index()
    pv = pv.merge(rho[["bench", "fold", "model"] + [v[0] for v in PRED.values()]], on=["bench", "fold", "model"], how="inner")
    rows = []
    N = c.groupby("bench").apply(lambda g: 0).index
    Nitems = {b: int(pd.read_parquet(p.replace(".parquet", "_models.parquet")).N.iloc[0]) if os.path.exists(p.replace(".parquet", "_models.parquet")) else np.nan
              for b, p in ((b, f"{RAW}/{b}.parquet") for b in N)}
    for m, (rc, p) in PRED.items():
        t = pv[pv.n >= 25].copy()
        t["pred_ratio"] = np.sqrt((1 - t[rc]) * t.n / (t.n - p - 1))
        t["real_ratio"] = t[m] / t.rand_mean
        t["method"] = m
        rows.append(t[["bench", "fold", "regime", "model", "family", "n", "method", "truth", "pred_ratio", "real_ratio", rc]].rename(columns={rc: "rho2"}))
    t = pd.concat(rows)
    # predicted absolute MAE of the random mean (K1 base): sqrt(2/pi) sqrt(theta(1-theta)(N/(N-1)) (1-n/N)/n)
    base = pv[["bench", "fold", "model", "n", "truth", "rand_mean"]].drop_duplicates().copy()
    base["N"] = base.bench.map(Nitems)
    base["pred_mae_rand"] = np.sqrt(2 / np.pi) * np.sqrt(base.truth * (1 - base.truth) * base.N / (base.N - 1) * (1 - base.n / base.N) / base.n)
    base["ratio_pred_over_real"] = base.pred_mae_rand / base.rand_mean
    base.to_csv(f"{out}/k1_random_mean_mae_prediction.csv", index=False)
    t["lg_err"] = np.log(t.pred_ratio / t.real_ratio)
    t.to_parquet(f"{out}/k1_units.parquet")
    # summary: median |log(pred/real)| overall, per method, per regime group; LOBO recalibration
    t["group"] = np.where(t.fold == "r1_10", "R1 top-10%", np.where(t.regime == "r0", "R0 random", "other"))
    summ = []
    benches = sorted(t.bench.unique())
    for (m, g), tt in list(t.groupby(["method", "group"])) + [((m, "all"), t[t.method == m]) for m in PRED]:
        # leave-one-benchmark-out recalibration  log real = a + b log pred (fit on other benchmarks, all regimes of that method)
        errs = []
        for b in benches:
            tr = t[(t.method == m) & (t.bench != b)]
            x, y = np.log(tr.pred_ratio), np.log(tr.real_ratio)
            ok = np.isfinite(x) & np.isfinite(y)
            bb, aa = np.polyfit(x[ok], y[ok], 1)
            te = tt[tt.bench == b]
            if len(te):
                errs.append(np.abs(np.log(te.real_ratio) - (aa + bb * np.log(te.pred_ratio))))
        errs = pd.concat(errs) if errs else pd.Series(dtype=float)
        summ.append(dict(method=m, group=g, units=len(tt), median_abs_log_err=np.nanmedian(np.abs(tt.lg_err)),
                         mean_signed_log_err=np.nanmean(tt.lg_err), median_abs_log_err_LOBO_recal=np.nanmedian(errs) if len(errs) else np.nan,
                         corr_log=np.corrcoef(np.log(tt.pred_ratio), np.log(tt.real_ratio))[0, 1]))
    pd.DataFrame(summ).to_csv(f"{out}/k1_summary.csv", index=False)
    print("k1 done", flush=True)


def k2(c, rho, out):
    """Source-only diagnostic vs realised rho^2 and realised gain, per (benchmark, fold)."""
    g = rho.groupby(["bench", "fold"]).agg(**{k: (k, "mean") for k in rho.columns if k.startswith(("rho2_", "pseudo_"))},
                                           truth=("truth", "mean"), src_max_acc=("src_max_acc", "first")).reset_index()
    g["margin_pts"] = (rho.groupby(["bench", "fold"]).truth.max().values - g.src_max_acc) * 100
    gain = c[c.n == 100].pivot_table(index=["bench", "fold"], columns="method", values="mae").reset_index()
    for m in ("reg_s", "reg_sf", "reg_pca5"):
        gain["gain_" + m] = 1 - gain[m] / gain["rand_mean"]
    g = g.merge(gain[["bench", "fold"] + [x for x in gain.columns if x.startswith("gain_")]], on=["bench", "fold"], how="left")
    g.to_csv(f"{out}/k2_folds.csv", index=False)
    rows = []
    rng = np.random.default_rng(0)
    for feat in ("s", "sf", "pca5", "ridge_cv"):
        for diag in ("top", "rand"):
            x, y = g[f"pseudo_{diag}_{feat}"].values, g[f"rho2_{feat}"].values
            for scope, mask in (("all folds", np.ones(len(g), bool)), ("top-k% folds (r1_*)", g.fold.str.startswith("r1_").values),
                                ("r2 blocks + r1_10", (g.fold.str.startswith("r2_") | (g.fold == "r1_10")).values)):
                if mask.sum() < 5:
                    continue
                a, b = x[mask], y[mask]
                from scipy.stats import spearmanr, pearsonr
                boot = []
                for _ in range(1000):
                    i = rng.integers(0, len(a), len(a))
                    boot.append(spearmanr(a[i], b[i])[0])
                lo, hi = pct(np.array(boot))
                rows.append(dict(predictor=feat, diagnostic="pseudo_" + diag, scope=scope, folds=int(mask.sum()), pearson=pearsonr(a, b)[0],
                                 spearman=spearmanr(a, b)[0], spearman_lo=lo, spearman_hi=hi, mean_abs_diff=np.mean(np.abs(a - b)),
                                 mean_diag=a.mean(), mean_realised=b.mean()))
        for diag in ("top", "rand"):
            m = g.fold.str.startswith("r1_")
            gn = g.get("gain_reg_sf")
    pd.DataFrame(rows).to_csv(f"{out}/k2_summary.csv", index=False)
    print("k2 done", flush=True)


def k3(c, fb, out):
    """bias^2 and variance (pts^2) per method and regime group, n in {50,100}; signed bias vs margin."""
    c = c.assign(bias2_pts=c.bias_pts ** 2)
    rows = []
    groups = {"R0 random": c.regime == "r0", "R1 top-10%": c.fold == "r1_10", "Control: mid-block (r2_4,r2_5)": c.fold.isin(["r2_4", "r2_5"]),
              "Control: bottom-10% (r2_0)": c.fold == "r2_0", "Control: top-10%, weakest-50% sources": c.fold == "thin_top"}
    for gname, mask in groups.items():
        for n in (50, 100):
            sub = c[mask & (c.n == n)]
            if sub.empty:
                continue
            for m, mm in sub.groupby("method"):
                mm = mm.drop_duplicates(["bench", "fold", "model"])
                s = {col: fb.wmean_by_bench(mm, col).mean(1) for col in ("bias2_pts", "var_pts", "bias_pts", "mae_pts", "mse_pts")}
                row = dict(regime=gname, n=n, method=m, models=len(mm))
                for col, v in s.items():
                    row[col] = v[0]; row[col + "_lo"], row[col + "_hi"] = pct(v[1:])
                rows.append(row)
    pd.DataFrame(rows).to_csv(f"{out}/k3_bias_variance.csv", index=False)
    # margin curve: all regimes, per margin bin; ratio of mean MAE to random mean, signed bias (pts)
    bins = [-100, -10, -5, -2, 0, 2, 5, 100]
    sub = c[c.n.isin([50, 100])].copy()
    sub = sub.drop_duplicates(["bench", "fold", "model", "n", "method"])
    sub["bin"] = pd.cut(sub.margin_pts, bins)
    pv = sub.pivot_table(index=["bench", "fold", "model", "family", "n", "bin"], columns="method", values=["mae_pts", "bias_pts"], observed=True)
    pv.columns = [f"{a}|{b}" for a, b in pv.columns]
    pv = pv.reset_index()
    rows = []
    for (n, bn), g in pv.groupby(["n", "bin"], observed=True):
        if len(g) < 20:
            continue
        W = fb.W(g.family.values)
        sw = W.sum(1)
        for m in [x for x in NICE if x != "rand_mean"]:
            if f"mae_pts|{m}" not in g:
                continue
            a = (W @ g[f"mae_pts|{m}"].values) / sw
            b = (W @ g["mae_pts|rand_mean"].values) / sw
            sb = (W @ g[f"bias_pts|{m}"].values) / sw
            r = a / b
            rows.append(dict(n=n, margin_bin=str(bn), method=m, models=len(g), ratio=g[f"mae_pts|{m}"].mean() / g["mae_pts|rand_mean"].mean(),
                             ratio_lo=pct(r)[0], ratio_hi=pct(r)[1], signed_bias=g[f"bias_pts|{m}"].mean(), bias_lo=pct(sb)[0], bias_hi=pct(sb)[1]))
    pd.DataFrame(rows).to_csv(f"{out}/k3_margin_curve.csv", index=False)
    print("k3 done", flush=True)


WILSON = {"rand_mean", "anchor", "irt_rand", "tiny"}


def coverage(c, fb, out):
    rows = []
    groups = {"R0 random": c.regime == "r0", "R1 top-10%": c.fold == "r1_10", "R3 organisation hold-out": c.regime == "r3",
              "Control: mid-block (r2_4,r2_5)": c.fold.isin(["r2_4", "r2_5"]), "Control: bottom-10% (r2_0)": c.fold == "r2_0",
              "Control: top-10%, weakest-50% sources": c.fold == "thin_top"}
    for gname, mask in groups.items():
        for n in (25, 50, 100, 200):
            sub = c[mask & (c.n == n)]
            for m, mm in sub.groupby("method"):
                mm = mm.drop_duplicates(["bench", "fold", "model"])
                row = dict(regime=gname, n=n, method=m, models=len(mm), interval="Wilson (fpc)" if m in WILSON else "estimate +/- z*SE")
                for col in ("cov95", "cov90", "width95"):
                    v = fb.wmean_by_bench(mm, col).mean(1)
                    row[col] = v[0]; row[col + "_lo"], row[col + "_hi"] = pct(v[1:])
                rows.append(row)
    pd.DataFrame(rows).to_csv(f"{out}/k5_coverage_width.csv", index=False)
    print("coverage done", flush=True)


def ranks(raw_cells, out):
    r = pd.read_parquet(f"{raw_cells}/ranks.parquet")
    r["regime"] = r.fold.str.replace(r"_\d+$", "", regex=True).where(~r.fold.isin(["r1_10", "r1_5", "r1_20"]), r.fold)
    r.loc[r.fold.str.startswith("r2_"), "regime"] = "r2"
    t = r.groupby(["regime", "n", "method"]).agg(spearman=("spearman", "mean"), spearman_sd=("spearman", "std"), kendall=("kendall", "mean"),
                                                  kendall_sd=("kendall", "std"), units=("t", "size")).reset_index()
    t.to_csv(f"{out}/ranks_summary.csv", index=False)
    r.to_csv(f"{out}/ranks_per_fold.csv", index=False)


def ceilings(c, raw, fb, out):
    ce = pd.concat([pd.read_parquet(p) for p in sorted(glob.glob(f"{raw}/ceil_*.parquet"))])
    ce["ae_pts"] = ce.err.abs() * 100
    ce = ce[ce.split == "heldout"]
    ce = ce.merge(c[["bench", "fold", "model", "family", "regime"]].drop_duplicates(), on=["bench", "fold", "model"], how="left")
    c = c.drop_duplicates(["bench", "fold", "model", "n", "method"])
    rows = []
    benches = sorted(c.bench.unique())
    for gname, key in (("R1 top-10%", ("fold", "r1_10")), ("R0 random", ("regime", "r0"))):
        for n in (10, 25, 50, 100, 200):
            cc = ce[(ce[key[0]] == key[1]) & (ce.n == n)]
            if cc.empty:
                continue
            per0 = cc.groupby(["bench", "fold", "model", "family"]).ae_pts.mean().reset_index()
            rm = c[(c[key[0]] == key[1]) & (c.n == n) & (c.method == "rand_mean")][["bench", "fold", "model", "mae_pts", "truth"]]
            per0 = per0.merge(rm, on=["bench", "fold", "model"])
            for subset, per in (("non-degenerate", per0[(per0.truth >= .05) & (per0.truth <= .95)]), ("all", per0)):
                bl = sorted(per.bench.unique())
                if not bl:
                    continue
                a = fb.wmean_by_bench(per, "ae_pts")  # (B+1, nbench in sorted order)
                b = fb.wmean_by_bench(per, "mae_pts")
                rr = a / b
                nm = per.groupby("bench").size().reindex(bl).values
                no = per.groupby("bench").family.nunique().reindex(bl).values
                lab = "Best fixed subset (selected on other half of test models; non-deployable)"
                for j, bn in enumerate(bl + ["pooled"]):
                    pooled = bn == "pooled"
                    A_, B_ = (a.mean(1), b.mean(1)) if pooled else (a[:, j], b[:, j])
                    R_ = rr.mean(1) if pooled else rr[:, j]  # pooled = mean over benchmarks of the per-benchmark ratios (as bootstrap_summary)
                    rows.append(dict(bench=bn, subset=subset, regime=gname, n=n, method=lab, mae=A_[0], mae_lo=pct(A_[1:])[0], mae_hi=pct(A_[1:])[1],
                                     rand_mae=B_[0], ratio=R_[0], ratio_lo=pct(R_[1:])[0], ratio_hi=pct(R_[1:])[1],
                                     ratio_of_pooled_means=(A_ / B_)[0] if pooled else R_[0], models=int(nm.sum()) if pooled else int(nm[j]),
                                     n_orgs=np.nan if pooled else int(no[j])))
    pd.DataFrame(rows).to_csv(f"{out}/k9_ceiling_fixed_subset.csv", index=False)
    # predictor-based reference: the error ratio a calibrated regression on the covariates would reach if its coefficients were known
    # (rho2 fitted on all N items of the test model: an oracle, non-deployable); ratio = sum_i MAE_rand_i sqrt(1-rho2_i) / sum_i MAE_rand_i, n -> infinity limit
    u = pd.read_parquet(f"{out}/k1_units.parquet")
    rm = c[c.method == "rand_mean"][["bench", "fold", "model", "n", "mae_pts"]].rename(columns={"mae_pts": "rand_mae_pts"})
    u = u.merge(rm, on=["bench", "fold", "model", "n"], how="left")
    u["floor_ratio_i"] = np.sqrt(1 - u.rho2)
    rows = []
    for gname, key in (("R1 top-10%", ("fold", "r1_10")), ("R0 random", ("regime", "r0"))):
        for n in (25, 50, 100, 200):
            for m in PRED:
                uu = u[(u[key[0]] == key[1]) & (u.n == n) & (u.method == m)].copy()
                if uu.empty:
                    continue
                uu["num"] = uu.floor_ratio_i * uu.rand_mae_pts
                a = fb.wmean_by_bench(uu, "num").mean(1); b = fb.wmean_by_bench(uu, "rand_mae_pts").mean(1)
                rr = a / b
                rows.append(dict(regime=gname, n=n, method=m, ratio_floor=rr[0], ratio_floor_lo=pct(rr[1:])[0], ratio_floor_hi=pct(rr[1:])[1], models=len(uu)))
    pd.DataFrame(rows).to_csv(f"{out}/k9_ceiling_predictor.csv", index=False)
    print("ceilings done", flush=True)


if __name__ == "__main__":
    cells_dir, RAW, out = sys.argv[1:4]
    nd = len(sys.argv) > 4 and sys.argv[4] == "nd"  # non-degenerate test models only (true accuracy in [5%, 95%]), written to OUT (use a separate directory)
    os.makedirs(out, exist_ok=True)
    c = load(cells_dir)
    rho = load_rho(RAW)
    if nd:
        c = c[(c.truth >= .05) & (c.truth <= .95)]
        rho = rho[(rho.truth >= .05) & (rho.truth <= .95)]
    fb = FamBoot(c.family.unique(), B=2000, seed=1)
    k1(c, rho, out); k2(c, rho, out); k3(c, fb, out); coverage(c, fb, out)
    if not nd:
        ranks(cells_dir, out)
    ceilings(c, RAW, fb, out)
