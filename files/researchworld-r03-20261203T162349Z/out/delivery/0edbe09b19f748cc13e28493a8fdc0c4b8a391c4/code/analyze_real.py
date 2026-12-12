"""Aggregate per-case results into summary tables with bootstrap-over-held-out-models CIs.
usage: python analyze_real.py RAWDIR OUTDIR
Pre-declared definitions:
  rmse_raw  = sqrt( sum sse / sum n_targets )  (score points, pooled over held-out models, targets, seeds; random-selection draws averaged)
  rmse_std  = same with errors divided by the training standard deviation of each benchmark
  gap_closed(k) = (MSE_mean(k) - MSE(k)) / (MSE_mean(k) - MSE_LOBO),  MSE in standardised units, MSE_mean = column-mean predictor on the
                  same targets, MSE_LOBO = leave-one-benchmark-out error of the same predictor using all other observed benchmarks
  k_star(theta) = smallest k with gap_closed >= theta (theta in {0.9, 0.95}), computed on every bootstrap resample
"""
import sys, os, glob, re, numpy as np, pandas as pd
raw, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
B = 1000
rng = np.random.default_rng(12345)
files = sorted(glob.glob(f"{raw}/*__cases.parquet"))
groups = {}
for f in files:
    m = re.match(r"(.+?)__(.+?)__s(\d+)__cases", os.path.basename(f))
    groups.setdefault((m.group(1), m.group(2)), []).append(f)
curves, paired, kstar_rows = [], [], []
for (dsn, scheme), fl in groups.items():
    d = pd.concat([pd.read_parquet(f) for f in fl])
    spf = [pd.read_parquet(f.replace("__cases", "__spearman")) for f in fl]
    sp = pd.concat(spf).groupby(["sel", "pred", "k"]).spearman.mean().reset_index()
    nseeds = d.seed.nunique()
    # per (seed, model, sel, pred, k): mean over random draws
    g = d.groupby(["seed", "model_idx", "sel", "pred", "k"]).agg(sse=("sse", "mean"), sse_std=("sse_std", "mean"), n=("n_tgt", "mean")).reset_index()
    g = g.groupby(["model_idx", "sel", "pred", "k"]).agg(sse=("sse", "sum"), sse_std=("sse_std", "sum"), n=("n", "sum")).reset_index()
    models = np.sort(g.model_idx.unique()); mi = {m: i for i, m in enumerate(models)}
    cfg = g[["sel", "pred", "k"]].drop_duplicates().reset_index(drop=True)
    ci = {tuple(r): i for i, r in enumerate(cfg.itertuples(index=False))}
    S = np.zeros((len(cfg), len(models))); S2 = np.zeros_like(S); Nn = np.zeros_like(S)
    ix = np.array([ci[(a, b, c)] for a, b, c in zip(g.sel, g.pred, g.k)]); jx = g.model_idx.map(mi).values
    S[ix, jx] = g.sse.values; S2[ix, jx] = g.sse_std.values; Nn[ix, jx] = g.n.values
    Wb = rng.multinomial(len(models), np.ones(len(models)) / len(models), size=B).T.astype(float)   # models x B
    mse_raw_b = (S @ Wb) / np.maximum(Nn @ Wb, 1e-9)
    mse_std_b = (S2 @ Wb) / np.maximum(Nn @ Wb, 1e-9)
    mse_raw = S.sum(1) / Nn.sum(1); mse_std = S2.sum(1) / Nn.sum(1)
    cfg["rmse_raw"] = np.sqrt(mse_raw); cfg["rmse_std"] = np.sqrt(mse_std)
    cfg["rmse_std_lo"] = np.sqrt(np.percentile(mse_std_b, 2.5, axis=1)); cfg["rmse_std_hi"] = np.sqrt(np.percentile(mse_std_b, 97.5, axis=1))
    cfg["rmse_raw_lo"] = np.sqrt(np.percentile(mse_raw_b, 2.5, axis=1)); cfg["rmse_raw_hi"] = np.sqrt(np.percentile(mse_raw_b, 97.5, axis=1))
    cfg["n_models"] = (Nn > 0).sum(1)
    cfg["dataset"] = dsn; cfg["scheme"] = scheme; cfg["n_seeds"] = nseeds
    # skill / gap closed
    def idx(sel, pred, k): return ci.get((sel, pred, k))
    mean_ix = np.array([idx(s, "mean", k) if idx(s, "mean", k) is not None else -1 for s, k in zip(cfg.sel, cfg.k)])
    cfg["mse_ratio_vs_mean"] = [mse_std[i] / mse_std[m] if m >= 0 else np.nan for i, m in enumerate(mean_ix)]
    cfg = cfg.merge(sp, on=["sel", "pred", "k"], how="left")
    curves.append(cfg)
    # paired differences vs random (same targets only valid with a fixed target set)
    if "tgt" in scheme:
        for (sel, pred, k), i in ci.items():
            if sel in ("random", "LOBO") or ("random", pred, k) not in ci: continue
            r = ci[("random", pred, k)]
            diff_b = mse_std_b[i] - mse_std_b[r]
            paired.append((dsn, scheme, sel, pred, k, mse_std[i] - mse_std[r], np.percentile(diff_b, 2.5), np.percentile(diff_b, 97.5), mse_std[i] / mse_std[r]))
    # k* (gap closed >= theta)
    ks = sorted({k for (_, _, k) in ci if k > 0})
    for sel in sorted({s for (s, _, _) in ci if s != "LOBO"}):
        for pred in sorted({p for (s, p, _) in ci if s == sel and p != "mean"}):
            lo = ci.get(("LOBO", pred, -1))
            if lo is None: continue
            def gap(vec_mse, vec_mean, vec_lobo):
                return (vec_mean - vec_mse) / np.maximum(vec_mean - vec_lobo, 1e-9)
            G = np.full((len(ks), B + 1), np.nan)
            for a, k in enumerate(ks):
                i, m = ci.get((sel, pred, k)), ci.get((sel, "mean", k))
                if i is None or m is None: continue
                G[a, 0] = gap(mse_std[i], mse_std[m], mse_std[lo])
                G[a, 1:] = gap(mse_std_b[i], mse_std_b[m], mse_std_b[lo])
            for th in (0.9, 0.95):
                def kst(col):
                    ok = np.where(col >= th)[0]
                    return ks[ok[0]] if len(ok) else np.nan
                pt = kst(G[:, 0]); bs = np.array([kst(G[:, b]) for b in range(1, B + 1)])
                kstar_rows.append((dsn, scheme, sel, pred, th, pt, np.nanpercentile(bs, 2.5) if np.isfinite(bs).any() else np.nan,
                                   np.nanpercentile(bs, 97.5) if np.isfinite(bs).any() else np.nan, np.isnan(bs).mean()))
    print(dsn, scheme, len(models), "models", nseeds, "seeds", flush=True)
pd.concat(curves).to_csv(f"{out}/summary_curves.csv", index=False)
pd.DataFrame(paired, columns=["dataset", "scheme", "sel", "pred", "k", "d_mse_std_vs_random", "ci_lo", "ci_hi", "mse_ratio_vs_random"]).to_csv(f"{out}/paired_vs_random.csv", index=False)
pd.DataFrame(kstar_rows, columns=["dataset", "scheme", "sel", "pred", "theta", "k_star", "k_star_lo", "k_star_hi", "frac_boot_never"]).to_csv(f"{out}/kstar.csv", index=False)
