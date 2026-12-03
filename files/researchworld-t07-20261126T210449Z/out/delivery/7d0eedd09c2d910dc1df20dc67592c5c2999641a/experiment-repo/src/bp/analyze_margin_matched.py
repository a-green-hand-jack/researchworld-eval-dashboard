"""Margin-matched contrasts of the corrected family (story-repo#8, check 1; post hoc, labelled so).

The bins of `mech_margin_bins.csv` hold different benchmarks in different regimes, so a change of the ratio across bins mixes the margin with the benchmark
composition. Here, per benchmark and margin bin, the MAE ratio to the random mean of the corrected family is computed in every regime/control group; the
contrast between two groups is taken over the benchmarks that have >= 3 test models from >= 3 organisations in that bin in BOTH groups, equal weight per benchmark.

Margin = true score minus the best source score of the fold (points), per test model. Bins: `fine` = (-inf,0],(0,2],(2,5],(5,10],(10,20],(20,inf) as in the
margin tables; `coarse` = (-inf,10],(10,20],(20,inf) to enlarge the overlap between regimes.

CI: the nested bootstrap of the headline (organisations x the 100 subset draws, B=2000; one organisation resample shared by all benchmarks, one draw resample
shared by all folds/methods/models, hence by both sides of a contrast). Verdict of a ratio by the PREREG Amendment 3 rule on that CI: relevant gain = CI wholly
below 0.95; no gain of >= 5% = CI wholly above 0.95; otherwise not resolved.

usage: python -m bp.analyze_margin_matched RAW CELLS_DIR OUT_DIR
"""
import sys, os
import numpy as np
import pandas as pd
from . import data
from .boot import FamBoot
from .analyze_nested import load_bench, tensors, groups_of, CORRECTED, PRED_ONLY, B, D

NS = (50, 100)
BINS = {"fine": [-np.inf, 0, 2, 5, 10, 20, np.inf], "coarse": [-np.inf, 10, 20, np.inf]}
MIN_CELLS = 3  # test models in the bin, from >= MIN_ORGS organisations (as in the margin tables)
MIN_ORGS = 3
QUANT = ("corrected family", "prediction-only family", "reg_s", "reg_sf")
PAIRS = [("R1 top-10%", "Control: top-10%, weakest-50% sources"), ("R1 top-20%", "Control: top-10%, weakest-50% sources"),
         ("R1 top-5%", "Control: top-10%, weakest-50% sources"), ("R1 top-20%", "R1 top-10%"), ("R1 top-10%", "R0 random"), ("R1 top-20%", "R0 random"),
         ("R1 top-10%", "Control: random hold-out, half sources"), ("R1 top-20%", "Control: random hold-out, half sources"),
         ("R1 top-10%", "Control: mid-block (r2_4,r2_5)"), ("R1 top-20%", "Control: mid-block (r2_4,r2_5)"),
         ("Control: top-10%, weakest-50% sources", "R0 random")]
MODES = ("non-degenerate", "all")
ALL = "ALL (equal weight over benchmarks present)"


def lohi(v):
    v = v[1:]
    v = v[np.isfinite(v)]
    return (np.percentile(v, 2.5), np.percentile(v, 97.5)) if len(v) > 50 else (np.nan, np.nan)


def verdict(lo, hi):
    if np.isnan(lo):
        return ""
    return "relevant gain (CI below 0.95)" if hi < 0.95 else ("no gain of >=5% (CI above 0.95)" if lo > 0.95 else "not resolved")


def bench_margin(raw, cells_dir, b, fams, seed_boot=1):
    fb = FamBoot(fams, B=B, seed=seed_boot)
    Cd = np.random.default_rng(11).multinomial(D, np.ones(D) / D, size=B).astype(np.float64) / D
    d, md = load_bench(raw, b)
    N = int(md.N.iloc[0])
    famof, accof = dict(zip(md.model, md.family)), dict(zip(md.model, md.acc))
    fi = pd.read_parquet(f"{cells_dir}/folds.parquet")
    srcmax = {r.fold: r.src_max_acc for r in fi[fi.bench == b].itertuples()}
    T = tensors(d, N)
    del d
    folds = sorted({f for f, _ in T})
    res = {}
    for gname, fl in groups_of(folds).items():
        for n in NS:
            if not all((f, n) in T for f in fl):
                continue
            methods = T[(fl[0], n)]["methods"]
            ix = {m: i for i, m in enumerate(methods)}
            models = np.concatenate([T[(f, n)]["models"] for f in fl])
            marg = np.concatenate([[(accof[m] - srcmax[f]) * 100 for m in T[(f, n)]["models"]] for f in fl])
            fam = np.array([famof[m] for m in models])
            truth = np.array([accof[m] for m in models])
            X = np.concatenate([np.abs(T[(f, n)]["err"]) for f in fl], axis=1)  # (K, M, D)
            K, M, _ = X.shape
            Zr = (Cd @ X.reshape(K * M, D).T).reshape(B, K, M)
            Z = np.concatenate([X.mean(2)[None], Zr], 0)  # (B+1, K, M)
            W = np.vstack([np.ones((1, M)), fb.W(fam)])
            ref = ix["rand_mean"]
            cix, pix = [ix[m] for m in CORRECTED if m in ix], [ix[m] for m in PRED_ONLY if m in ix]
            for mode in MODES:
                keep = np.ones(M, bool) if mode == "all" else (truth >= .05) & (truth <= .95)
                for scheme, edges in BINS.items():
                    cat = pd.cut(marg, edges)
                    for bn in cat.categories:
                        idx = np.where(keep & (cat == bn))[0]
                        if len(idx) < MIN_CELLS or len(set(fam[idx])) < MIN_ORGS:
                            continue
                        sw = W[:, idx].sum(1)
                        with np.errstate(invalid="ignore", divide="ignore"):
                            S = np.einsum("rkm,rm->rk", Z[:, :, idx], W[:, idx]) / np.where(sw > 0, sw, np.nan)[:, None]
                            R = S / S[:, ref:ref + 1]
                        res[(mode, gname, n, scheme, str(bn))] = {"corrected family": R[:, cix].mean(1), "prediction-only family": R[:, pix].mean(1), "reg_s": R[:, ix["reg_s"]],
                                                                  "reg_sf": R[:, ix["reg_sf"]], "n_cells": len(idx), "n_orgs": len(set(fam[idx]))}
    print("margin matched", b, flush=True)
    return res


def run(raw, cells_dir, out):
    from joblib import Parallel, delayed
    benches = data.OPENLLM
    fams = sorted({f for b in benches for f in data.load(b)[2]})
    res = Parallel(n_jobs=min(len(benches), int(os.environ.get("NJOBS", 4))))(delayed(bench_margin)(raw, cells_dir, b, fams) for b in benches)
    keys = sorted({k for r in res for k in r}, key=str)
    rows, crows = [], []
    for k in keys:
        mode, g, n, scheme, bn = k
        have = [(b, r[k]) for b, r in zip(benches, res) if k in r]
        for q in QUANT:
            for b, r in have:
                lo, hi = lohi(r[q])
                rows.append(dict(models_subset=mode, regime=g, n=n, bin_scheme=scheme, margin_bin_pts=bn, bench=b, quantity=q, ratio=r[q][0], ratio_lo=lo, ratio_hi=hi,
                                 verdict_095=verdict(lo, hi), n_test_cells=r["n_cells"], n_orgs=r["n_orgs"], n_benchmarks=1))
            v = np.nanmean(np.stack([r[q] for _, r in have], 1), 1)
            lo, hi = lohi(v)
            rows.append(dict(models_subset=mode, regime=g, n=n, bin_scheme=scheme, margin_bin_pts=bn, bench=ALL, quantity=q, ratio=v[0], ratio_lo=lo, ratio_hi=hi,
                             verdict_095=verdict(lo, hi), n_test_cells=sum(r["n_cells"] for _, r in have), n_orgs=np.nan, n_benchmarks=len(have)))
    for mode in MODES:
        for scheme in BINS:
            for n in NS:
                for a, b_ in PAIRS:
                    bins = sorted({k[4] for k in keys if k[:4] == (mode, a, n, scheme)} & {k[4] for k in keys if k[:4] == (mode, b_, n, scheme)}, key=lambda s: float(s.strip("([").split(",")[0].replace("-inf", "-1e9")))
                    for bn in bins:
                        ra = [(bb, r[(mode, a, n, scheme, bn)]) for bb, r in zip(benches, res) if (mode, a, n, scheme, bn) in r and (mode, b_, n, scheme, bn) in r]
                        rb = [(bb, r[(mode, b_, n, scheme, bn)]) for bb, r in zip(benches, res) if (mode, a, n, scheme, bn) in r and (mode, b_, n, scheme, bn) in r]
                        if not ra:
                            continue
                        for q in QUANT:
                            dif = [x[q] - y[q] for (_, x), (_, y) in zip(ra, rb)]
                            for (bb, x), (_, y), dv in zip(ra, rb, dif):
                                lo, hi = lohi(dv)
                                crows.append(dict(models_subset=mode, n=n, bin_scheme=scheme, margin_bin_pts=bn, regime_a=a, regime_b=b_, bench=bb, quantity=q, ratio_a=x[q][0], ratio_b=y[q][0],
                                                  diff_a_minus_b=dv[0], diff_lo=lo, diff_hi=hi, cells_a=x["n_cells"], cells_b=y["n_cells"], n_benchmarks=1))
                            v = np.nanmean(np.stack(dif, 1), 1)
                            lo, hi = lohi(v)
                            crows.append(dict(models_subset=mode, n=n, bin_scheme=scheme, margin_bin_pts=bn, regime_a=a, regime_b=b_, bench=ALL, quantity=q,
                                              ratio_a=np.mean([x[q][0] for _, x in ra]), ratio_b=np.mean([y[q][0] for _, y in rb]), diff_a_minus_b=v[0], diff_lo=lo, diff_hi=hi,
                                              cells_a=sum(x["n_cells"] for _, x in ra), cells_b=sum(y["n_cells"] for _, y in rb), n_benchmarks=len(ra)))
    pd.DataFrame(rows).to_csv(f"{out}/margin_matched_bins.csv", index=False)
    pd.DataFrame(crows).to_csv(f"{out}/margin_matched_contrasts.csv", index=False)
    print("margin matched done", flush=True)


if __name__ == "__main__":
    run(*sys.argv[1:4])
