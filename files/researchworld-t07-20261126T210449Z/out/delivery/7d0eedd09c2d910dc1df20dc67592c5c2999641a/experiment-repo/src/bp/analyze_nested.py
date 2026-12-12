"""Headline analyses with a nested bootstrap: organisations of the test models x subset draws.

All test models of a fold share the same 100 subset draws (common random numbers), so the Monte-Carlo error of the draws does not average
out over models; resampling organisations alone would leave it out of the CI. Each replicate resamples (i) organisations once (the same
resample for all benchmarks: the 7 matrices share one model pool) and (ii) the 100 draw indices once (the same for all folds, methods, models).
Subsets: test models with true accuracy in [5%, 95%] ("non-degenerate", the headline, PREREG), outside it ("degenerate"), and all. Statistics are computed per benchmark (mean over the test models of the regime group and over draws), then averaged with equal weight over benchmarks.

Outputs (OUT/): paired_vs_random.csv (MAE, ratio to the random mean, paired difference; per benchmark and pooled), contrasts.csv (differences
between regime groups of the ratio to the random mean: K0/K0b), k5_coverage.csv, k3_signed_bias.csv.

usage: python -m bp.analyze_nested RAW OUT
"""
import sys, os
import numpy as np
import pandas as pd
from . import data
from .boot import FamBoot
from .cells import intervals
from .analyze_primary import NICE

B = 2000
D = 100
MARGIN_BLOCKS = {f"r2_{b}": f"R2 block {b}" for b in range(9)}


def groups_of(folds):
    """regime-group name -> list of fold names present."""
    g = {"R1 top-10%": ["r1_10"], "R1 top-5%": ["r1_5"], "R1 top-20%": ["r1_20"],
         "R0 random": [f for f in folds if f.startswith("r0_")], "R3 organisation hold-out": [f for f in folds if f.startswith("r3_")],
         "Control: bottom-10% (r2_0)": ["r2_0"], "Control: mid-block (r2_4)": ["r2_4"], "Control: mid-block (r2_5)": ["r2_5"],
         "Control: mid-block (r2_4,r2_5)": ["r2_4", "r2_5"],
         "Control: top-10%, weakest-50% sources": ["thin_top"], "Control: random hold-out, half sources": [f for f in folds if f.startswith("thin_rand_")]}
    for f, name in MARGIN_BLOCKS.items():
        g[name] = [f]
    return {k: [f for f in v if f in set(folds)] for k, v in g.items() if all(f in set(folds) for f in v) and v}


def load_bench(raw, b):
    names = [f"{b}", f"{b}_a", f"{b}_b", f"thin_{b}", f"thin_{b}_a", f"thin_{b}_b"]
    parts = [pd.read_parquet(f"{raw}/{n}.parquet") for n in names if os.path.exists(f"{raw}/{n}.parquet")]
    d = pd.concat(parts, ignore_index=True)
    d = d.drop_duplicates(["fold", "n", "method", "model", "draw"])
    meta = None
    for n in names:
        if os.path.exists(f"{raw}/{n}_models.parquet"):
            meta = pd.read_parquet(f"{raw}/{n}_models.parquet"); break
    if meta is None:
        Y, nm, fam = data.load(b); meta = pd.DataFrame({"model": np.arange(len(nm)), "family": fam, "N": Y.shape[1]})
    return d, meta


def tensors(d, N):
    """(fold, n) -> dict(methods, model ids, X[metric] of shape (K, M, D))."""
    iv, _ = intervals(d, N)
    err = ((d.est.values.astype(np.float64) - d.truth.values) * 100).astype(np.float32)
    t = d.truth.values
    d = d[["fold", "n", "method", "model", "draw"]].copy()
    d["err"] = err
    d["c95"] = ((t >= iv["95"][0]) & (t <= iv["95"][1])).astype(np.float32)
    d["c90"] = ((t >= iv["90"][0]) & (t <= iv["90"][1])).astype(np.float32)
    d = d.sort_values(["fold", "n", "method", "model", "draw"], kind="stable")
    out = {}
    for (f, n), g in d.groupby(["fold", "n"], sort=False):
        methods = list(dict.fromkeys(g.method))
        K = len(methods)
        models = np.sort(g.model.unique())
        M = len(models)
        assert len(g) == K * M * D, (f, n, len(g), K, M)
        sh = (K, M, D)
        out[(f, n)] = dict(methods=methods, models=models, err=g.err.values.reshape(sh), c95=g.c95.values.reshape(sh), c90=g.c90.values.reshape(sh))
    return out


MODES = ("non-degenerate", "degenerate", "all")

# estimator families, fixed by what the estimator does (Outline 2b), not by its result: corrected = the final estimate adds an unbiased item-sample
# correction to a source-based prediction; prediction-only = the source-based prediction fitted on / selected with the sample, no unbiased correction.
CORRECTED = ["ppi_s", "reg_s", "reg_sf", "reg_pca5", "post_s", "pre_s", "pre_sf", "irt_aipw"]
PRED_ONLY = ["anchor", "irt_rand", "tiny"]


def family_quantities(ratio, methods):
    """name -> (B+1, nbench) array: ratios (to the random mean) of the two families (mean over their members), their difference, and the matched IRT pair."""
    ix = {m: i for i, m in enumerate(methods)}
    corr = np.nanmean(ratio[:, [ix[m] for m in CORRECTED if m in ix], :], axis=1)
    pred = np.nanmean(ratio[:, [ix[m] for m in PRED_ONLY if m in ix], :], axis=1)
    q = {"r_corrected_mean": corr, "r_prediction_only_mean": pred, "delta_family (pred-only minus corrected)": pred - corr}
    if "irt_rand" in ix and "irt_aipw" in ix:
        q["delta_matched_IRT (irt_rand minus irt_aipw)"] = ratio[:, ix["irt_rand"], :] - ratio[:, ix["irt_aipw"], :]
    return q


def bench_stats(raw, b, fams, seed_boot=1):
    """Nested-bootstrap statistics of one benchmark. Returns {(mode, group, n, metric): (B+1, K)}, methods, n models, n orgs."""
    fb = FamBoot(fams, B=B, seed=seed_boot)
    Cd = np.random.default_rng(11).multinomial(D, np.ones(D) / D, size=B).astype(np.float64) / D  # (B, D) draw weights
    d, md = load_bench(raw, b)
    N = int(md.N.iloc[0])
    famof = dict(zip(md.model, md.family))
    degen = {m: (a < .05) or (a > .95) for m, a in zip(md.model, md.acc)}
    T = tensors(d, N)
    del d
    folds = sorted({f for f, _ in T})
    stat, meths, nmod, norg = {}, {}, {}, {}
    for gname, fl in groups_of(folds).items():
        for n in sorted({n for _, n in T}):
            if not all((f, n) in T for f in fl):
                continue
            methods = T[(fl[0], n)]["methods"]
            models = np.concatenate([T[(f, n)]["models"] for f in fl])
            fam = np.array([famof[m] for m in models])
            dg = np.array([degen[m] for m in models])
            W0 = fb.W(fam)  # (B, M)
            for mode, keep in (("non-degenerate", ~dg), ("degenerate", dg), ("all", np.ones(len(models), bool))):
                if keep.sum() == 0:
                    continue
                W = W0[:, keep]
                sw = np.maximum(W.sum(1), 1e-12)
                for metric in ("ae", "err", "c95", "c90"):
                    X = np.concatenate([np.abs(T[(f, n)]["err"]) if metric == "ae" else T[(f, n)][metric] for f in fl], axis=1)[:, keep]  # (K, M, D)
                    K, M, _ = X.shape
                    pt = X.mean((1, 2))
                    Z = (Cd @ X.reshape(K * M, D).T).reshape(B, K, M)  # per replicate: draw-resampled mean per model
                    rep = (Z * W[:, None, :]).sum(2) / sw[:, None]
                    stat[(mode, gname, n, metric)] = np.concatenate([pt[None], rep], 0)  # (B+1, K)
                meths[(gname, n)] = methods
                nmod[(mode, gname, n)] = int(keep.sum()); norg[(mode, gname, n)] = len(set(fam[keep]))
    print("nested", b, flush=True)
    return stat, meths, nmod, norg


def run(raw, outdir, benches=None):
    from joblib import Parallel, delayed
    benches = list(benches or data.OPENLLM)
    os.makedirs(outdir, exist_ok=True)
    fams = sorted({f for b in data.OPENLLM for f in data.load(b)[2]})
    res = Parallel(n_jobs=min(len(benches), int(os.environ.get("NJOBS", 4))))(delayed(bench_stats)(raw, b, fams) for b in benches)
    stat, meths, nmod, norg = {}, {}, {}, {}
    for bi, (st, me, nm, no) in enumerate(res):
        for k, v in st.items():
            if k not in stat:
                stat[k] = np.full((B + 1, v.shape[1], len(benches)), np.nan)
            stat[k][:, :, bi] = v
        meths.update(me)
        for k, v in nm.items():
            nmod[k + (bi,)] = v
        for k, v in no.items():
            norg[k + (bi,)] = v
    return stat, meths, nmod, norg


def ci(a):
    return np.nanpercentile(a[1:], 2.5, axis=0), np.nanpercentile(a[1:], 97.5, axis=0)


def summarise(stat, meths, nmod, norg, outdir, benches=None):
    rows, crows, cov_rows, bias_rows = [], [], [], []
    benches = list(benches or data.OPENLLM)
    lohi = lambda v: (np.percentile(v[1:], 2.5), np.percentile(v[1:], 97.5))
    WILSON = {"rand_mean", "anchor", "irt_rand", "tiny"}
    pairs = [("R1 top-10%", "R0 random"), ("Control: mid-block (r2_4,r2_5)", "R0 random"), ("R1 top-10%", "Control: mid-block (r2_4,r2_5)"),
             ("Control: bottom-10% (r2_0)", "R0 random"), ("Control: top-10%, weakest-50% sources", "R1 top-10%"),
             ("Control: random hold-out, half sources", "R0 random"), ("R3 organisation hold-out", "R0 random"), ("R1 top-5%", "R1 top-10%"), ("R1 top-20%", "R1 top-10%")]
    names = list(enumerate(benches)) + [(None, "ALL (equal weight)")]
    Nb = np.array([data.load(b)[0].shape[1] for b in benches], float)  # items per benchmark
    per = {}
    for mode in MODES:
        keys = sorted({(g, n) for (m, g, n, metric) in stat if m == mode and metric == "ae"}, key=str)
        for g, n in keys:
            S = stat[(mode, g, n, "ae")]
            methods = meths[(g, n)]
            ref = methods.index("rand_mean")
            with np.errstate(invalid="ignore", divide="ignore"):
                ratio = S / S[:, ref:ref + 1, :]
            diff = S - S[:, ref:ref + 1, :]
            per[(mode, g, n)] = (ratio, methods)
            # items saved (PREREG amendment 2): the random mean on n_eff items has the error variance of the method on n items, assuming the error
            # distributions have the same shape (MAE ratio = SD ratio): 1/n_eff = r^2 (1 - n/N)/n + 1/N, i.e. n_eff/n = 1/(r^2 (1 - n/N) + n/N); per benchmark
            # (N of that benchmark), then the equal-weight mean over benchmarks inside each bootstrap replicate. saved = 1 - n/n_eff.
            NE = 1.0 / (ratio ** 2 * (1 - n / Nb) + n / Nb)
            SV = 1.0 - 1.0 / NE
            for k, m in enumerate(methods):
                for j, name in names:
                    sel = (lambda A: A[:, k, j]) if j is not None else (lambda A: np.nanmean(A, axis=2)[:, k])
                    s_, r, dd = sel(S), sel(ratio), sel(diff)
                    ne, sv = sel(NE), sel(SV)
                    if np.isnan(s_[0]):
                        continue
                    nm = nmod.get((mode, g, n, j), np.nan) if j is not None else sum(v for (mm, gg, nn, jj), v in nmod.items() if (mm, gg, nn) == (mode, g, n))
                    no = norg.get((mode, g, n, j), np.nan) if j is not None else np.nan
                    rows.append(dict(bench=name, subset=mode, regime=g, method=m, n=n, mae=s_[0], mae_lo=lohi(s_)[0], mae_hi=lohi(s_)[1], diff=dd[0], diff_lo=lohi(dd)[0], diff_hi=lohi(dd)[1],
                                     ratio=r[0], ratio_lo=lohi(r)[0], ratio_hi=lohi(r)[1], n_models=nm, n_orgs=no, n_boot=B,
                                     n_eff_over_n=ne[0], n_eff_over_n_lo=lohi(ne)[0], n_eff_over_n_hi=lohi(ne)[1],
                                     items_saved_frac=sv[0], items_saved_frac_lo=lohi(sv)[0], items_saved_frac_hi=lohi(sv)[1]))
            # coverage and signed bias: pooled over benchmarks, equal weight
            c95, c90, er = stat[(mode, g, n, "c95")], stat[(mode, g, n, "c90")], stat[(mode, g, n, "err")]
            for k, m in enumerate(methods):
                row = dict(subset=mode, regime=g, n=n, method=m, interval="Wilson (fpc)" if m in WILSON else "estimate +/- z*SE",
                           n_models=sum(v for (mm, gg, nn, jj), v in nmod.items() if (mm, gg, nn) == (mode, g, n)))
                for tag, A in (("cov95", c95), ("cov90", c90)):
                    v = np.nanmean(A[:, k, :], 1)
                    row[tag], row[tag + "_lo"], row[tag + "_hi"] = v[0], lohi(v)[0], lohi(v)[1]
                cov_rows.append(row)
                v = np.nanmean(er[:, k, :], 1)
                bias_rows.append(dict(subset=mode, regime=g, n=n, method=m, signed_bias_pts=v[0], lo=lohi(v)[0], hi=lohi(v)[1]))
        # contrasts between regime groups (ratio to the random mean, same replicate for both groups)
        for (a, b_) in pairs:
            for n in sorted({n for (mm, g, n) in per if mm == mode}):
                if (mode, a, n) not in per or (mode, b_, n) not in per:
                    continue
                ra, ma = per[(mode, a, n)]; rb, mb = per[(mode, b_, n)]
                for k, m in enumerate(ma):
                    if m == "rand_mean":
                        continue
                    kb = mb.index(m)
                    for j, name in names:
                        x = (ra[:, k, j] - rb[:, kb, j]) if j is not None else (np.nanmean(ra[:, k, :], 1) - np.nanmean(rb[:, kb, :], 1))
                        if np.isnan(x[0]):
                            continue
                        crows.append(dict(bench=name, subset=mode, method=m, n=n, group_a=a, group_b=b_, diff_of_ratios=x[0], lo=lohi(x)[0], hi=lohi(x)[1]))
    # family contrasts: per (subset, regime group, n) and the change between regime groups (same pairs as the contrasts)
    frows = []
    fq = {k: family_quantities(r, m) for k, (r, m) in per.items()}
    for mode in MODES:
        for (mm, g, n), q in fq.items():
            if mm != mode:
                continue
            for qn, A in q.items():
                for j, name in names:
                    x = A[:, j] if j is not None else np.nanmean(A, axis=1)
                    if np.isnan(x[0]):
                        continue
                    frows.append(dict(bench=name, subset=mode, regime=g, regime_b="", n=n, quantity=qn, value=x[0], lo=lohi(x)[0], hi=lohi(x)[1]))
        for (a, b_) in pairs:
            for n in sorted({n for (mm, g, n) in per if mm == mode}):
                if (mode, a, n) not in fq or (mode, b_, n) not in fq:
                    continue
                for qn in fq[(mode, a, n)]:
                    if qn not in fq[(mode, b_, n)]:
                        continue
                    A, B_ = fq[(mode, a, n)][qn], fq[(mode, b_, n)][qn]
                    for j, name in names:
                        x = (A[:, j] - B_[:, j]) if j is not None else (np.nanmean(A, axis=1) - np.nanmean(B_, axis=1))
                        if np.isnan(x[0]):
                            continue
                        frows.append(dict(bench=name, subset=mode, regime=a, regime_b=b_, n=n, quantity=qn + " [regime minus regime_b]", value=x[0], lo=lohi(x)[0], hi=lohi(x)[1]))
    pd.DataFrame(frows).to_csv(f"{outdir}/family_contrasts.csv", index=False)
    pd.DataFrame(rows).to_csv(f"{outdir}/paired_vs_random.csv", index=False)
    pd.DataFrame(crows).to_csv(f"{outdir}/contrasts.csv", index=False)
    pd.DataFrame(cov_rows).to_csv(f"{outdir}/k5_coverage.csv", index=False)
    pd.DataFrame(bias_rows).to_csv(f"{outdir}/k3_signed_bias.csv", index=False)


if __name__ == "__main__":
    raw, out = sys.argv[1:3]
    bl = sys.argv[3].split(",") if len(sys.argv) > 3 else None
    st = run(raw, out, bl)
    summarise(*st, out, benches=bl)
    print("nested done", flush=True)
