"""Pooling over benchmarks (random effects), contrasts, lambda curves, pairwise curves, needed-n, selection on development
benchmarks. Benchmark is the unit; within-benchmark variance comes from the families x draws bootstrap."""
import numpy as np, pandas as pd
from scipy.stats import norm

PRIMARY = [0.02, 0.05, 0.10]
PUBLISHED = {"anchor_points": "anchor/mean", "tinybench_style": "anchor/pirt", "metabench_style": "info/irt0",
             "assessor_ridge": "random/ridge"}
OURS_FAMILY = [f"{d}/{e}" for d in ("random", "strat", "latent", "uneq") for e in ("irt0", "pirt", "diff_cf", "irt_lamhat")]
SIMPLE = ["random/const", "random/calib", "random/ridge", "random/knn", "random/r_irt0"]
MIN_FAMILIES = 60  # effective independent targets (sum over benchmarks of families) below which a pooled cell is inconclusive
SE_FLOOR = 1e-3
SELECTION_REGIMES = ["random", "extrapolation", "similarity"]  # the regime check on name families (4 OpenLLM benchmarks) is not used for selection


def dl_pool(est, var):
    """DerSimonian-Laird random-effects mean, SE, tau^2, (and k)."""
    est, var = np.asarray(est, float), np.maximum(np.asarray(var, float), SE_FLOOR ** 2)
    w = 1 / var
    mu_f = (w * est).sum() / w.sum()
    Q = (w * (est - mu_f) ** 2).sum()
    k = len(est)
    c = w.sum() - (w ** 2).sum() / w.sum()
    tau2 = max(0.0, (Q - (k - 1)) / c) if k > 1 and c > 0 else 0.0
    ws = 1 / (var + tau2)
    mu = (ws * est).sum() / ws.sum()
    return mu, np.sqrt(1 / ws.sum()), tau2


def hk_interval(est, var, mu, tau2):
    """Hartung-Knapp interval around the random-effects mean: variance q/(k-1) with q = sum w*(est-mu)^2, w = 1/(var+tau2),
    floored at 1 (never narrower than the DL variance), t quantiles with k-1 degrees of freedom."""
    from scipy.stats import t as tdist
    est, var = np.asarray(est, float), np.maximum(np.asarray(var, float), SE_FLOOR ** 2)
    k = len(est); w = 1 / (var + tau2)
    se = np.sqrt(max(1.0, (w * (est - mu) ** 2).sum() / (k - 1)) / w.sum())
    return se, mu - tdist.ppf(0.975, k - 1) * se, mu + tdist.ppf(0.975, k - 1) * se, mu + tdist.ppf(0.95, k - 1) * se


def pool_rows(g, est_col, se_col):
    """lo/hi/hi_one_sided95: Hartung-Knapp (t, k-1 df); se_dl/lo_dl/hi_dl: DerSimonian-Laird normal interval (kept for comparison)."""
    mu, se, tau2 = dl_pool(g[est_col].values, g[se_col].values ** 2)
    se_hk, lo, hi, hi1 = hk_interval(g[est_col].values, g[se_col].values ** 2, mu, tau2)
    return dict(estimate=mu, se=se_hk, lo=lo, hi=hi, hi_one_sided95=hi1, hi_one_sided95_dl=mu + 1.645 * se, se_dl=se, lo_dl=mu - 1.96 * se, hi_dl=mu + 1.96 * se, tau2=tau2,
                k_benchmarks=len(g), n_eff_targets=int(g["n_families"].sum()))


METRICS = {  # metric -> (estimate column, se column, kind)
    "mae": ("lr_mae", "lr_mae_se", "log-ratio vs random/mean"),
    "rmse": ("lr_rmse", "lr_rmse_se", "log-ratio vs random/mean"),
    "spearman": ("spearman_diff", "spearman_diff_se", "difference vs random/mean"),
    "kendall": ("kendall_diff", "kendall_diff_se", "difference vs random/mean"),
    "pairacc": ("pairacc_diff_vs_random", "pairacc_diff_se", "difference vs random/mean (pairs with gap > frozen threshold)"),
}
GROUPS = {"all": None, "openllm": "openllm", "helm": "helm"}


def contrasts(cells, methods=None, label="confirm"):
    """Pooled contrast table. cells: per-benchmark cells with columns group, role, n_families."""
    d = cells if methods is None else cells[cells.method.isin(methods)]
    out = []
    for (reg, f, meth), g0 in d.groupby(["regime", "n_over_N", "method"]):
        for gname, gval in GROUPS.items():
            g = g0 if gval is None else g0[g0.group == gval]
            if len(g) == 0:
                continue
            for metric, (ec, sc, kind) in METRICS.items():
                gg = g.dropna(subset=[ec, sc])
                if meth == "random/mean" or len(gg) == 0 or (metric != "mae" and meth == "random/const"):
                    continue
                r = pool_rows(gg, ec, sc) if len(gg) > 1 else dict(estimate=gg[ec].iloc[0], se=gg[sc].iloc[0], lo=gg[ec].iloc[0] - 1.96 * gg[sc].iloc[0],
                                                                     hi=gg[ec].iloc[0] + 1.96 * gg[sc].iloc[0], hi_one_sided95=gg[ec].iloc[0] + 1.645 * gg[sc].iloc[0],
                                                                     tau2=0.0, k_benchmarks=1, n_eff_targets=int(gg.n_families.iloc[0]))
                r.update(role=label, benchmark="pooled", group=gname, regime=reg, n_over_N=f, method=meth, metric=metric, kind=kind,
                         resampling="within benchmark: bootstrap over target families x subset draws; between benchmarks: DerSimonian-Laird random effects, Hartung-Knapp (t) interval"
                         if len(gg) > 1 else "bootstrap over target families x subset draws",
                         status="ok" if (r["n_eff_targets"] >= MIN_FAMILIES and r["k_benchmarks"] >= 4) else "inconclusive")
                out.append(r)
    return pd.DataFrame(out)


def dev_selection(dev_cells):
    """Frozen selection rule on development benchmarks: score = mean over regimes, primary n/N and development benchmarks
    of the log MAE ratio vs random items (lower is better), over the regimes random, extrapolation and similarity. 'ours' = best member of the lambda family (designs random/strat/
    latent x irt0/pirt/diff_cf/irt_lamhat); 'published' = best of the four re-implemented published methods."""
    d = dev_cells[dev_cells.n_over_N.isin(PRIMARY) & dev_cells.regime.isin(SELECTION_REGIMES)]
    sc = d.groupby(["method", "regime", "n_over_N"]).lr_mae.mean().groupby("method").mean()
    ours = sc[sc.index.isin(OURS_FAMILY)].sort_values()
    pub = sc[sc.index.isin(PUBLISHED.values())].sort_values()
    return ours, pub


def lambda_curves(cells):
    """Rows for Fig 4: log-ratio of MAE vs random items by lambda for tuned-class and Rasch predictors, cross-fitted and naive."""
    spec = [("tuned", "irt0", "0", "no_residual"), ("tuned", "lam25_cf", "0.25", "yes"), ("tuned", "lam50_cf", "0.5", "yes"),
            ("tuned", "pirt", "n/N", "yes"), ("tuned", "diff_cf", "1", "yes"), ("tuned", "irt_lamhat", "hat", "yes"),
            ("tuned", "lam25_naive", "0.25", "no"), ("tuned", "lam50_naive", "0.5", "no"), ("tuned", "pirt_naive", "n/N", "no"),
            ("tuned", "diff_naive", "1", "no"),
            ("rasch", "r_irt0", "0", "no_residual"), ("rasch", "r_lam25", "0.25", "yes"), ("rasch", "r_lam50", "0.5", "yes"),
            ("rasch", "r_pirt", "n/N", "yes"), ("rasch", "r_diff_cf", "1", "yes"), ("rasch", "r_diff_naive", "1", "no")]
    out = []
    for pred, est, lam, cf in spec:
        d = cells[cells.estimator == est]
        for (design, reg, f), g in d.groupby(["design", "regime", "n_over_N"]):
            for scope, gg in [("pooled", g)] + [(b, x) for b, x in g.groupby("benchmark")]:
                if scope == "pooled":
                    if len(gg) < 2:
                        continue
                    mu, _, tau2 = dl_pool(gg.lr_mae.values, gg.lr_mae_se.values ** 2)
                    se, lo_, hi_, _ = hk_interval(gg.lr_mae.values, gg.lr_mae_se.values ** 2, mu, tau2)
                else:
                    mu, se = gg.lr_mae.iloc[0], gg.lr_mae_se.iloc[0]
                    lo_, hi_ = mu - 1.96 * se, mu + 1.96 * se
                out.append(dict(benchmark=scope, regime=reg, n_over_N=f, predictor=pred, design=design, lambda_=lam, lam_value=(np.nan if lam in ("hat",) else
                                (gg.n.iloc[0] / gg.N.iloc[0] if lam == "n/N" else float(lam))), crossfit=cf, estimator=est,
                                mae_ratio_vs_random=float(np.exp(mu)), lo=float(np.exp(lo_)), hi=float(np.exp(hi_)), k_benchmarks=len(gg),
                                interval="Hartung-Knapp over benchmarks" if scope == "pooled" else "bootstrap over target families x subset draws"))
    return pd.DataFrame(out).rename(columns={"lambda_": "lambda"})


def pooled_pairwise(pairs, role_map, B=1000, seed=0):
    """Pool pairwise accuracy by gap bin over benchmarks of one role (equal weight per benchmark); interval = percentile
    bootstrap over benchmarks. Per-benchmark rows are kept (interval-free: the family bootstrap is given for the thresholded contrast)."""
    rng = np.random.default_rng(seed)
    out = []
    keys = ["regime", "method", "n_over_N", "gap_z_lo", "gap_z_hi"]
    for key, g in pairs.groupby(keys):
        g = g.assign(role=g.benchmark.map(role_map))
        for role, gg in g.groupby("role"):
            if len(gg) < 3:
                continue
            v = gg.pair_acc.values; r = gg.srs_ref.values; n = len(v)
            bs = np.array([v[rng.integers(0, n, n)].mean() for _ in range(B)])
            out.append(dict(zip(keys, key), role=role, benchmark="pooled", k_benchmarks=n, n_pairs=int(gg.n_pairs.sum()),
                            gap_mid=float(gg.gap_mid.mean()), pair_acc=float(v.mean()), lo=float(np.percentile(bs, 2.5)),
                            hi=float(np.percentile(bs, 97.5)), srs_ref=float(r.mean()),
                            interval="percentile bootstrap over benchmarks"))
    return pd.DataFrame(out)


def needed_n(curves, targets_mae=(0.01, 0.02, 0.03, 0.05)):
    """Interpolate the MAE-vs-n curve (log-log, between budget-grid points) of a method (bootstrap replicate curves) for the n at
    which MAE reaches each target; interval = percentile over replicates. n beyond the largest grid point (N/2) is censored."""
    rows = []
    byk = {}
    for c in curves:
        byk.setdefault((c["benchmark"], c["regime"], c["method"]), []).append(c)
    for (bench, reg, meth), cs in byk.items():
        cs = sorted(cs, key=lambda c: c["n"])
        ns = np.array([c["n"] for c in cs], float)
        R = np.stack([c["reps"] for c in cs], 1)  # (B, ngrid) of MAE
        for tgt in targets_mae:
            vals = []
            for r in R:
                m = np.minimum.accumulate(np.maximum(r, 1e-6))  # monotone envelope
                if m[0] <= tgt:
                    vals.append(ns[0])  # reached at or below the smallest budget: n_needed <= smallest grid n
                elif m[-1] > tgt:
                    vals.append(np.inf)
                else:
                    j = np.argmax(m <= tgt)
                    t = (np.log(tgt) - np.log(m[j - 1])) / (np.log(m[j]) - np.log(m[j - 1]))
                    vals.append(float(np.exp(np.log(ns[j - 1]) + t * (np.log(ns[j]) - np.log(ns[j - 1])))))
            vals = np.array(vals)
            fin = vals[np.isfinite(vals)]
            rows.append(dict(benchmark=bench, regime=reg, method=meth, target=f"mae={tgt}", n_needed=float(np.median(vals)) if np.isfinite(np.median(vals)) else np.nan,
                             lo=float(np.percentile(vals, 2.5)) if np.isfinite(np.percentile(vals, 2.5)) else np.nan,
                             hi=float(np.percentile(vals, 97.5)) if np.isfinite(np.percentile(vals, 97.5)) else np.nan,
                             censored_share=float(np.mean(~np.isfinite(vals))), n_min_grid=float(ns[0]), n_max_grid=float(ns[-1])))
    return pd.DataFrame(rows)


RANK_EDGES = [0.0, 0.05, 0.25, 0.5, 0.75, 1.0001]


def gain_by_distance(pc, ours, role_map, group_map, B=200, seed=0, min_fam=5):
    """Gain of the frozen `ours` over random items (log ratio of MAE, negative = ours better) for targets binned by their distance to
    the sources. Two measures: max_agree (largest fraction of identical outcomes with any source; bins = quartiles within each
    benchmark and regime, so bin q1 is the least similar quarter of targets) and acc_rank_frac_sources (share of sources at least
    as accurate as the target; 0 = target above every source; absolute bins). Within a benchmark: bootstrap of target families x
    subset draws restricted to the bin's targets (paired: same draw index, same targets). Across benchmarks: DerSimonian-Laird random
    effects per bin, pooled within (role, group); bins with fewer than 2 benchmarks or < min_fam families in some benchmark are
    labelled inconclusive. Rows with benchmark != 'pooled' are the per-benchmark values."""
    rng = np.random.default_rng(seed)
    rows = []
    d = pc[pc.method.isin([ours, "random/mean"])]
    for (b, reg, f), g in d.groupby(["benchmark", "regime", "n_over_N"], observed=True):
        go = g[g.method == ours].sort_values(["draw", "split", "target_id"]); gr = g[g.method == "random/mean"].sort_values(["draw", "split", "target_id"])
        if len(go) == 0 or len(go) != len(gr):
            continue
        D = go.groupby(["split", "target_id"]).size().iloc[0]
        Dr = gr.groupby(["split", "target_id"]).size().iloc[0]
        if D != Dr:
            continue
        T = len(go) // D
        # arrays (D, T) in target order of the sort (draw-major)
        eo = np.abs(go.pred_acc.values - go.true_acc.values).reshape(D, T); er = np.abs(gr.pred_acc.values - gr.true_acc.values).reshape(D, T)
        tinfo = go.iloc[:T]
        fam = tinfo.family_id.values
        for meas in ("max_agree", "acc_rank_frac_sources"):
            v = tinfo[meas].values.astype(float)
            if meas == "max_agree":
                qs = np.quantile(v, [0, .25, .5, .75, 1.0]); edges = list(zip(qs[:-1], qs[1:]))
                bins = [(v >= lo) & ((v < hi) if i < 3 else (v <= hi)) for i, (lo, hi) in enumerate(edges)]
                labels = [f"q{i+1}" for i in range(4)]
            else:
                edges = list(zip(RANK_EDGES[:-1], RANK_EDGES[1:]))
                bins = [(v >= lo) & (v < hi) for lo, hi in edges]
                labels = [f"r{i+1}" for i in range(len(edges))]
            for (lo, hi), msk, lab in zip(edges, bins, labels):
                if msk.sum() == 0:
                    continue
                fm = fam[msk]; uf, inv = np.unique(fm, return_inverse=True)
                if len(uf) < 2:
                    continue
                a, r_ = eo[:, msk], er[:, msk]
                est = float(np.log(a.mean() / r_.mean()))
                reps = np.empty(B)
                for k in range(B):
                    w = np.bincount(rng.integers(0, len(uf), len(uf)), minlength=len(uf))[inv].astype(float); w /= w.sum()
                    ii = rng.integers(0, D, D)
                    reps[k] = np.log((a[ii].mean(0) * w).sum() / (r_[ii].mean(0) * w).sum())
                rows.append(dict(benchmark=b, regime=reg, n_over_N=f, distance_measure=meas, bin=lab, bin_lo=float(lo), bin_hi=float(min(hi, 1.0)),
                                 bin_mid=float(v[msk].mean()), n_targets=int(msk.sum()), n_families=int(len(uf)), estimate=est, se=float(np.std(reps, ddof=1))))
    per = pd.DataFrame(rows)
    per["role"] = per.benchmark.map(role_map); per["group"] = per.benchmark.map(group_map)
    out = []
    for (role, reg, f, meas, lab), g in per.groupby(["role", "regime", "n_over_N", "distance_measure", "bin"]):
        for gname, gval in GROUPS.items():
            gg = g if gval is None else g[g.group == gval]
            if len(gg) == 0:
                continue
            ok = gg[gg.n_families >= min_fam]
            if len(ok) >= 2:
                mu, se0, tau2 = dl_pool(ok.estimate.values, ok.se.values ** 2); status = "ok"; used = ok
                se, lo_, hi_, _ = hk_interval(ok.estimate.values, ok.se.values ** 2, mu, tau2)
            else:
                used = gg
                mu, se, tau2 = (gg.estimate.iloc[0], gg.se.iloc[0], 0.0) if len(gg) == 1 else dl_pool(gg.estimate.values, gg.se.values ** 2)
                lo_, hi_ = mu - 1.96 * se, mu + 1.96 * se
                status = "inconclusive"
            out.append(dict(role=role, group=gname, regime=reg, n_over_N=f, distance_measure=meas, bin=lab, bin_lo=float(used.bin_lo.mean()),
                            bin_hi=float(used.bin_hi.mean()), bin_mid=float(used.bin_mid.mean()), n_targets=int(used.n_targets.sum()),
                            n_families=int(used.n_families.sum()), k_benchmarks=len(used), benchmark="pooled", method=ours,
                            estimate=float(mu), lo=float(lo_), hi=float(hi_), se=float(se), tau2=float(tau2),
                            scope="pooled over benchmarks (DerSimonian-Laird, Hartung-Knapp interval); bins are within-benchmark quartiles of max_agree, absolute for acc_rank_frac_sources",
                            resamples="within benchmark: bootstrap over target families x subset draws, restricted to the bin; across benchmarks: random effects",
                            status=status))
    pb = per.copy(); pb["lo"] = pb.estimate - 1.96 * pb.se; pb["hi"] = pb.estimate + 1.96 * pb.se
    pb["method"] = ours; pb["k_benchmarks"] = 1; pb["scope"] = "single benchmark"; pb["resamples"] = "bootstrap over target families x subset draws, restricted to the bin"
    pb["status"] = np.where(pb.n_families >= min_fam, "ok", "inconclusive")
    return pd.concat([pd.DataFrame(out), pb], ignore_index=True)


def paired_contrasts(pc, pairs, role_map, group_map, B=200, seed=0):
    """Log ratio of MAE of method A over method R on the same targets (negative = A better), per benchmark, regime and n/N, then pooled over
    benchmarks like `contrasts`. Within a benchmark the target families are resampled jointly for both methods, and the subset draws of each
    method independently (the designs use different draws, so draws are not paired). pc: per-case table (per_case.parquet) with columns
    benchmark, regime, method, n_over_N, draw, split, target_id, family_id, true_acc, pred_acc. pairs: list of (A, R, label)."""
    rng = np.random.default_rng(seed)
    meths = sorted({m for p in pairs for m in p[:2]})
    d = pc[pc.method.isin(meths)].assign(n_over_N=lambda x: x.n_over_N.astype(float).round(4))  # stored as float32
    d = d[d.n_over_N.isin(PRIMARY)]
    rows = []
    for (b, reg, f), g in d.groupby(["benchmark", "regime", "n_over_N"], observed=True):
        arr = {}
        for m, gm in g.groupby("method", observed=True):
            gm = gm.sort_values(["draw", "split", "target_id"])
            D = gm.draw.nunique(); T = len(gm) // D
            if D * T != len(gm):
                continue
            arr[m] = (np.abs(gm.pred_acc.values - gm.true_acc.values).reshape(D, T), gm.iloc[:T])
        for A, R, label in pairs:
            if A not in arr or R not in arr:
                continue
            ea, ta = arr[A]; er, tr = arr[R]
            if ea.shape[1] != er.shape[1] or not (ta.target_id.values == tr.target_id.values).all() or not (ta.split.values == tr.split.values).all():
                continue
            fam = ta.family_id.values; uf, inv = np.unique(fam, return_inverse=True)
            est = float(np.log(ea.mean() / er.mean())); reps = np.empty(B)
            for k in range(B):
                w = np.bincount(rng.integers(0, len(uf), len(uf)), minlength=len(uf))[inv].astype(float); w /= w.sum()
                ia = rng.integers(0, len(ea), len(ea)); ir = rng.integers(0, len(er), len(er))
                reps[k] = np.log((ea[ia].mean(0) * w).sum() / (er[ir].mean(0) * w).sum())
            rows.append(dict(benchmark=b, regime=reg, n_over_N=f, contrast=label, method=A, reference=R, estimate=est, se=float(np.std(reps, ddof=1)),
                             n_families=int(len(uf)), n_targets=int(len(fam))))
    per = pd.DataFrame(rows)
    per["role"] = per.benchmark.map(role_map); per["group"] = per.benchmark.map(group_map)
    out = []
    for (role, reg, f, lab, A, R), g in per.groupby(["role", "regime", "n_over_N", "contrast", "method", "reference"]):
        for gname, gval in GROUPS.items():
            gg = g if gval is None else g[g.group == gval]
            if len(gg) == 0:
                continue
            if len(gg) > 1:
                mu, se0, tau2 = dl_pool(gg.estimate.values, gg.se.values ** 2); se, lo_, hi_, hi1 = hk_interval(gg.estimate.values, gg.se.values ** 2, mu, tau2)
            else:
                mu, se, tau2 = gg.estimate.iloc[0], gg.se.iloc[0], 0.0; lo_, hi_, hi1 = mu - 1.96 * se, mu + 1.96 * se, mu + 1.645 * se
            nf = int(gg.n_families.sum())
            out.append(dict(role=role, group=gname, regime=reg, n_over_N=f, contrast=lab, method=A, reference=R, benchmark="pooled", estimate=float(mu), se=float(se),
                            lo=float(lo_), hi=float(hi_), hi_one_sided95=float(hi1), tau2=float(tau2), k_benchmarks=len(gg), n_eff_targets=nf,
                            status="ok" if (nf >= MIN_FAMILIES and len(gg) >= 4) else "inconclusive",
                            resampling="within benchmark: bootstrap over target families (joint) x subset draws (independent per method); between benchmarks: DerSimonian-Laird random effects, Hartung-Knapp (t) interval"))
    pb = per.copy(); pb["lo"] = pb.estimate - 1.96 * pb.se; pb["hi"] = pb.estimate + 1.96 * pb.se; pb["k_benchmarks"] = 1
    pb["status"] = np.where(pb.n_families >= 5, "ok", "inconclusive"); pb["resampling"] = "bootstrap over target families x subset draws"
    return pd.concat([pd.DataFrame(out), pb], ignore_index=True)


def paired_double(pc, specs, role_map, group_map, B=500, seed=1):
    """Like `paired_contrasts`, but a spec may be a *difference of two log MAE ratios*: (A, R, label, C, D) gives log(MAE_A/MAE_R) - log(MAE_C/MAE_D)
    on the same targets (the interaction of a design effect and a predictor effect); a 3-tuple (A, R, label) is the plain paired log ratio. Target families
    are resampled jointly for all methods of a spec, the subset draws of each method independently. Pooling over benchmarks as in `paired_contrasts`."""
    rng = np.random.default_rng(seed)
    meths = sorted({m for s_ in specs for m in (s_[0], s_[1]) + tuple(s_[3:])})
    d = pc[pc.method.isin(meths)].assign(n_over_N=lambda x: x.n_over_N.astype(float).round(4))
    d = d[d.n_over_N.isin(PRIMARY)]
    rows = []
    for (b, reg, f), g in d.groupby(["benchmark", "regime", "n_over_N"], observed=True):
        arr = {}
        for m, gm in g.groupby("method", observed=True):
            gm = gm.sort_values(["draw", "split", "target_id"])
            D = gm.draw.nunique(); T = len(gm) // D
            if D * T != len(gm):
                continue
            arr[m] = (np.abs(gm.pred_acc.values - gm.true_acc.values).reshape(D, T), gm.iloc[:T])
        for s_ in specs:
            label = s_[2]; ms = [s_[0], s_[1]] + list(s_[3:])
            if any(m not in arr for m in ms):
                continue
            t0 = arr[ms[0]][1]
            if any(arr[m][0].shape[1] != arr[ms[0]][0].shape[1] or not (arr[m][1].target_id.values == t0.target_id.values).all()
                   or not (arr[m][1].split.values == t0.split.values).all() for m in ms):
                continue
            fam = t0.family_id.values; uf, inv = np.unique(fam, return_inverse=True)
            sgn = [1, -1] + ([-1, 1] if len(ms) == 4 else [])  # (A, R, C, D): log A/R - log C/D
            est = float(sum(sg * np.log(arr[m][0].mean()) for sg, m in zip(sgn, ms))); reps = np.empty(B)
            for k in range(B):
                w = np.bincount(rng.integers(0, len(uf), len(uf)), minlength=len(uf))[inv].astype(float); w /= w.sum()
                v = 0.0
                for sg, m in zip(sgn, ms):
                    e = arr[m][0]; ii = rng.integers(0, len(e), len(e)); v += sg * np.log((e[ii].mean(0) * w).sum())
                reps[k] = v
            rows.append(dict(benchmark=b, regime=reg, n_over_N=f, contrast=label, method=ms[0], reference=ms[1], method2=ms[2] if len(ms) == 4 else "",
                             reference2=ms[3] if len(ms) == 4 else "", estimate=est, se=float(np.std(reps, ddof=1)), n_families=int(len(uf)), n_targets=int(len(fam))))
    per = pd.DataFrame(rows)
    per["role"] = per.benchmark.map(role_map); per["group"] = per.benchmark.map(group_map)
    out = []
    for (role, reg, f, lab), g in per.groupby(["role", "regime", "n_over_N", "contrast"]):
        for gname, gval in GROUPS.items():
            gg = g if gval is None else g[g.group == gval]
            if len(gg) == 0:
                continue
            if len(gg) > 1:
                mu, se0, tau2 = dl_pool(gg.estimate.values, gg.se.values ** 2); se, lo_, hi_, hi1 = hk_interval(gg.estimate.values, gg.se.values ** 2, mu, tau2)
            else:
                mu, se, tau2 = gg.estimate.iloc[0], gg.se.iloc[0], 0.0; lo_, hi_, hi1 = mu - 1.96 * se, mu + 1.96 * se, mu + 1.645 * se
            nf = int(gg.n_families.sum())
            out.append(dict(role=role, group=gname, regime=reg, n_over_N=f, contrast=lab, method=gg.method.iloc[0], reference=gg.reference.iloc[0], method2=gg.method2.iloc[0],
                            reference2=gg.reference2.iloc[0], benchmark="pooled", estimate=float(mu), se=float(se), lo=float(lo_), hi=float(hi_), hi_one_sided95=float(hi1),
                            tau2=float(tau2), k_benchmarks=len(gg), n_eff_targets=nf, status="ok" if (nf >= MIN_FAMILIES and len(gg) >= 4) else "inconclusive"))
    pb = per.copy(); pb["lo"] = pb.estimate - 1.96 * pb.se; pb["hi"] = pb.estimate + 1.96 * pb.se; pb["k_benchmarks"] = 1
    pb["status"] = np.where(pb.n_families >= 5, "ok", "inconclusive")
    return pd.concat([pd.DataFrame(out), pb], ignore_index=True)


def paired_pairacc(pc, specs, bands, sd_srs, role_map, group_map, B=500, seed=2, min_pairs=100):
    """Pair-accuracy contrasts with family-resampled intervals (K5b). Per benchmark x regime x budget: for each spec (A, R, label) the difference
    in pair accuracy (A minus R; ties = 0.5) over within-split target pairs whose true gap, in units of sqrt(2) x the SRS sd at that budget, lies in
    the band [lo, hi). Interval: target families resampled jointly for both methods (a pair weighs w_a w_b), the subset draws of each method
    independently; replicates with no band pair are dropped (their share is reported). `sd_srs` maps (benchmark, regime, n_over_N) to the SRS sd.
    Pooling over benchmarks with at least `min_pairs` band pairs as in `paired_contrasts` (DerSimonian-Laird, Hartung-Knapp)."""
    rng = np.random.default_rng(seed)
    meths = sorted({m for s_ in specs for m in s_[:2]})
    d = pc[pc.method.isin(meths)].assign(n_over_N=lambda x: x.n_over_N.astype(float).round(4))
    d = d[d.n_over_N.isin(PRIMARY)]
    rows = []
    for (b, reg, f), g in d.groupby(["benchmark", "regime", "n_over_N"], observed=True):
        sd = sd_srs[(b, reg, f)]
        arr = {}
        for m, gm in g.groupby("method", observed=True):
            gm = gm.sort_values(["draw", "split", "target_id"])
            D = gm.draw.nunique(); T = len(gm) // D
            if D * T != len(gm):
                continue
            arr[m] = (gm.pred_acc.values.reshape(D, T), gm.iloc[:T])
        for s_ in specs:
            if s_[0] not in arr or s_[1] not in arr:
                continue
            t0 = arr[s_[0]][1]
            if any(not (arr[m][1].target_id.values == t0.target_id.values).all() or not (arr[m][1].split.values == t0.split.values).all() for m in s_[:2]):
                continue
            y = t0.true_acc.values; sp = t0.split.values; fam = t0.family_id.values
            uf, inv = np.unique(fam, return_inverse=True); Wf = np.bincount(inv)  # families
            Wb = np.bincount(rng.integers(0, len(uf), (B, len(uf))).ravel() + np.repeat(np.arange(B), len(uf)) * len(uf), minlength=B * len(uf)).reshape(B, len(uf))[:, inv].astype(float)
            ii = {m: rng.integers(0, arr[m][0].shape[0], (B, arr[m][0].shape[0])) for m in s_[:2]}
            for (blabel, lo_, hi_) in bands:
                num = {m: np.zeros((arr[m][0].shape[0], B)) for m in s_[:2]}; den = np.zeros(B); pt = {m: np.zeros(arr[m][0].shape[0]) for m in s_[:2]}; npairs = 0
                for s in np.unique(sp):
                    ix = np.where(sp == s)[0]; ys = y[ix]
                    dy = ys[:, None] - ys[None, :]; z = np.abs(dy) / (np.sqrt(2) * sd)
                    M = ((z >= lo_) & (z < hi_)).astype(float); np.fill_diagonal(M, 0)
                    if not M.any():
                        continue
                    W = Wb[:, ix]; den += ((W @ M) * W).sum(1) / 2; npairs += int(M.sum() / 2)
                    for m in s_[:2]:
                        P = arr[m][0][:, ix]
                        for k in range(P.shape[0]):
                            dp = P[k][:, None] - P[k][None, :]
                            A = ((dp * dy > 0) + 0.5 * (dp == 0)) * M
                            num[m][k] += ((W @ A) * W).sum(1) / 2; pt[m][k] += A.sum() / 2
                if npairs == 0:
                    continue
                acc = {m: np.array([num[m][ii[m][bb], bb].mean() for bb in range(B)]) for m in s_[:2]}
                with np.errstate(invalid="ignore", divide="ignore"):
                    diff = (acc[s_[0]] - acc[s_[1]]) / np.where(den > 0, den, np.nan)
                est = float((pt[s_[0]].mean() - pt[s_[1]].mean()) / npairs)
                ok = np.isfinite(diff)
                rows.append(dict(benchmark=b, regime=reg, n_over_N=f, contrast=s_[2], band=blabel, gap_z_lo=lo_, gap_z_hi=hi_, method=s_[0], reference=s_[1],
                                 estimate=est, se=float(np.nanstd(diff, ddof=1)) if ok.sum() > 1 else float("nan"), boot_valid=float(ok.mean()),
                                 n_pairs=npairs, n_families=int(len(uf)), n_targets=int(len(y)), acc_method=float(pt[s_[0]].mean() / npairs), acc_reference=float(pt[s_[1]].mean() / npairs)))
    per = pd.DataFrame(rows)
    per["role"] = per.benchmark.map(role_map); per["group"] = per.benchmark.map(group_map)
    out = []
    for (role, reg, f, lab, band), g in per.groupby(["role", "regime", "n_over_N", "contrast", "band"]):
        for gname, gval in GROUPS.items():
            gg = g if gval is None else g[g.group == gval]
            gg = gg[(gg.n_pairs >= min_pairs) & gg.se.notna()]
            if len(gg) == 0:
                continue
            if len(gg) > 1:
                mu, se0, tau2 = dl_pool(gg.estimate.values, gg.se.values ** 2); se, lo_, hi_, hi1 = hk_interval(gg.estimate.values, gg.se.values ** 2, mu, tau2)
            else:
                mu, se, tau2 = gg.estimate.iloc[0], gg.se.iloc[0], 0.0; lo_, hi_ = mu - 1.96 * se, mu + 1.96 * se
            nf = int(gg.n_families.sum())
            out.append(dict(role=role, group=gname, regime=reg, n_over_N=f, contrast=lab, band=band, gap_z_lo=gg.gap_z_lo.iloc[0], gap_z_hi=gg.gap_z_hi.iloc[0], method=gg.method.iloc[0],
                            reference=gg.reference.iloc[0], benchmark="pooled", estimate=float(mu), se=float(se), lo=float(lo_), hi=float(hi_), tau2=float(tau2),
                            k_benchmarks=len(gg), n_pairs=int(gg.n_pairs.sum()), n_eff_targets=nf,
                            status="ok" if (nf >= MIN_FAMILIES and len(gg) >= 4) else "inconclusive"))
    pb = per.copy(); pb["lo"] = pb.estimate - 1.96 * pb.se; pb["hi"] = pb.estimate + 1.96 * pb.se; pb["k_benchmarks"] = 1
    pb["status"] = np.where((pb.n_pairs >= min_pairs) & (pb.n_families >= 5), "ok", "inconclusive")
    return pd.concat([pd.DataFrame(out), pb], ignore_index=True)
