"""Summaries computed from the exported parquet files (30_export.py): accuracy, paired ratios, intervals, gate decision, power.
  python -I code/scripts/40_analyze.py RESULTS_DIR OUT_DIR
Unit of resampling = test model (a (split, model) pair); the Monte-Carlo error of the design draws is averaged inside the unit.
Writes OUT_DIR/{accuracy,coverage,suite_headline,sign_tests,gate_decision,power}.csv
"""
import sys, os, glob
HERE = os.path.dirname(os.path.abspath(__file__))
import numpy as np, pandas as pd
from scipy.stats import binomtest, wilcoxon

B = 1000
OPENLLM = ["mmlu_pro", "bbh", "gpqa", "ifeval", "musr", "arc_challenge", "openllm_math"]
REF = "random_mean"
Z90_ = 0.9


def read(res, table, variants=None):
    """yield ((variant, benchmark, protocol), frame) per file of the draws dataset; the method id carries the floor (`_a0.2`)."""
    for f in sorted(glob.glob(f"{res}/{table}/benchmark=*/part-*.parquet")):
        bench = f.split("benchmark=")[1].split("/")[0]
        parts = os.path.basename(f)[5:-8].split("-")           # part-<variant label>-<predictor>-<variant>-<protocol>
        variant, proto = parts[-2], parts[-1]
        if variants and variant not in variants: continue
        df = pd.read_parquet(f)
        df["method"] = df.method.astype(str) + np.where(df.alpha.notna(), "_a" + df.alpha.round(2).astype(str), "")
        yield (variant, bench, proto), df


def unit_mse(df):
    """per (method, n, split, model) mean squared / absolute error over draws"""
    e = df.estimate.astype(np.float64) - df.truth.astype(np.float64)
    d = df.assign(se=e ** 2, ae=e.abs(), err=e, nn=np.where(df.method.astype(str) == "model_only", 0, df.n_nominal))   # cell's n (metabench realises fewer items)
    u = d.groupby(["method", "nn", "split_id", "model"], observed=True).agg(se=("se", "mean"), ae=("ae", "mean"), err=("err", "mean"), n_items=("n", "mean"),
                                                                           truth=("truth", "first")).reset_index()
    return u.rename(columns={"nn": "n"})


def paired(u, a, b, rng):
    """RMSE of a, RMSE of b, ratio a/b, with CI by bootstrap over the units (aligned on split, model)."""
    x = u[u.method == a].set_index(["split_id", "model"]).se; y = u[u.method == b].set_index(["split_id", "model"]).se
    j = x.index.intersection(y.index)
    if len(j) == 0: return None
    x = x.loc[j].to_numpy(); y = y.loc[j].to_numpy(); U = len(j)
    idx = rng.integers(0, U, size=(B, U))
    r = np.sqrt(x[idx].mean(1)) / np.sqrt(y[idx].mean(1))
    ra, rb = np.sqrt(x[idx].mean(1)), np.sqrt(y[idx].mean(1))
    return dict(units=U, rmse_a=np.sqrt(x.mean()), rmse_b=np.sqrt(y.mean()), ratio=np.sqrt(x.mean() / y.mean()),
                ratio_lo=np.percentile(r, 2.5), ratio_hi=np.percentile(r, 97.5), se_logratio=np.std(np.log(r), ddof=1),
                p_better=float(np.mean(r < 1)))


def main(res, out):
    os.makedirs(out, exist_ok=True)
    rng = np.random.default_rng(0)
    acc_rows, cov_rows, units = [], [], {}
    interval_cache = {}
    for g, df in read(res, "draws"):
        variant, bench, proto = g
        u = unit_mse(df)
        units[(variant, bench, proto)] = u
        # coverage of every interval kind (one row per kind in the draws)
        iv = df[df.lo90.notna()][["method", "n", "split_id", "model", "truth", "lo90", "hi90", "interval"]]
        iv = iv.assign(hit=((iv.truth >= iv.lo90 - 1e-9) & (iv.truth <= iv.hi90 + 1e-9)).astype(float), w=(iv.hi90 - iv.lo90).clip(upper=1.0))
        c = iv.groupby(["method", "interval", "n", "split_id", "model"], observed=True)[["hit", "w"]].mean().reset_index()
        for (m, itv, n), s in c.groupby(["method", "interval", "n"], observed=True):
            U = len(s); idx = rng.integers(0, U, size=(B, U)); h = s.hit.to_numpy()
            cb = h[idx].mean(1)
            cov_rows.append(dict(variant=variant, benchmark=bench, protocol=proto, method=m, interval=itv, n=int(n), units=U, coverage=h.mean(),
                                 cov_lo=np.percentile(cb, 2.5), cov_hi=np.percentile(cb, 97.5), width=s.w.mean(),
                                 frac_units_cov_ge_0p8=float((h >= 0.8).mean())))
        print("analysed", g, flush=True)
    # accuracy: second pass, so that variants without `random_mean` (ablations, strat, baselines) are paired with the main variant's
    # random mean on the same (split, model) units, and ablation arms with the default variant's same method.
    for (variant, bench, proto), u in units.items():
        ref = units.get(("main", bench, proto))
        for n, un in u.groupby("n"):
            if n == 0: continue
            if REF not in set(un.method) and ref is not None:
                un = pd.concat([un, ref[(ref.n == n) & (ref.method == REF)]])
            if "model_only" not in set(un.method):
                un = pd.concat([un, u[u.method == "model_only"]])
            dflt = None
            if variant.startswith("abl_") and ref is not None:
                dflt = ref[ref.n == n]
            for m in un.method.unique():
                s_ = un[un.method == m]
                if len(s_) == 0: continue
                row = dict(variant=variant, benchmark=bench, protocol=proto, n=int(n), method=m, units=len(s_),
                           rmse=float(np.sqrt(s_.se.mean())), mae=float(s_.ae.mean()), bias=float(s_.err.mean()), abs_bias=float(s_.err.abs().mean()))
                if m != REF:
                    p = paired(un, m, REF, rng)
                    if p: row.update(ratio_vs_random=p["ratio"], ratio_lo=p["ratio_lo"], ratio_hi=p["ratio_hi"], se_logratio=p["se_logratio"])
                if m.startswith("twophase_neyman") or m.startswith("oracle_pi"):
                    p = paired(un, m, "twophase_uniform", rng)
                    if p: row.update(ratio_vs_twophase_uniform=p["ratio"], ru_lo=p["ratio_lo"], ru_hi=p["ratio_hi"], se_logratio_u=p["se_logratio"])
                if dflt is not None and m in set(dflt.method):
                    both = pd.concat([s_.assign(method="a"), dflt[dflt.method == m].assign(method="b")])
                    p = paired(both, "a", "b", rng)
                    if p: row.update(ratio_vs_default=p["ratio"], rd_lo=p["ratio_lo"], rd_hi=p["ratio_hi"])
                acc_rows.append(row)
    A = pd.DataFrame(acc_rows); A.to_csv(f"{out}/accuracy.csv", index=False)
    pd.concat([u.assign(variant=k[0], benchmark=k[1], protocol=k[2]) for k, u in units.items()], ignore_index=True).to_parquet(f"{out}/units.parquet", index=False)
    pd.DataFrame(cov_rows).to_csv(f"{out}/coverage.csv", index=False)
    # --- sign tests over benchmarks (main variant): is method better than random_mean / than uniform two-phase ---
    S = []
    M = A[A.variant == "main"]
    for (proto, n, m), s in M.groupby(["protocol", "n", "method"]):
        for col, name in (("ratio_vs_random", "random_mean"), ("ratio_vs_twophase_uniform", "twophase_uniform")):
            if col not in s or s[col].notna().sum() < 5: continue
            r = s[col].dropna(); k = int((r < 1).sum()); nb = len(r)
            S.append(dict(protocol=proto, n=n, method=m, reference=name, benchmarks=nb, better=k, p_sign=binomtest(k, nb, 0.5).pvalue,
                          geomean_ratio=float(np.exp(np.log(r).mean())),
                          p_wilcoxon=float(wilcoxon(np.log(r)).pvalue) if nb >= 6 and (np.log(r) != 0).any() else np.nan))
    pd.DataFrame(S).to_csv(f"{out}/sign_tests.csv", index=False)
    # --- suite headline: geometric-mean ratio over a suite's benchmarks, bootstrap over model names (joint across benchmarks) ---
    H = []
    for proto in sorted({k[2] for k in units if k[0] == "main"}):
        for suite, bl in (("openllm", OPENLLM), ("helm", None)):
            ks = [k for k in units if k[0] == "main" and k[2] == proto and ((k[1] in OPENLLM) == (suite == "openllm"))]
            if not ks: continue
            names = sorted({mm for k in ks for mm in units[k].model.unique()}); nid = {mm: i for i, mm in enumerate(names)}
            for n in sorted({n for k in ks for n in units[k].n.unique() if n}):
                for m in sorted({m for k in ks for m in units[k].method.unique()} - {REF}):
                    tabs = []
                    for k in ks:
                        u = units[k]; u = u[u.n == n]
                        a = u[u.method == m].groupby("model").se.mean(); b = u[u.method == REF].groupby("model").se.mean()
                        j = a.index.intersection(b.index)
                        if len(j) == 0: continue
                        tabs.append((np.array([nid[x] for x in j]), a.loc[j].to_numpy(), b.loc[j].to_numpy()))
                    if len(tabs) < 3: continue
                    def stat(w):
                        lr = []
                        for ids, a, b in tabs:
                            ww = w[ids]
                            if ww.sum() == 0: continue
                            lr.append(0.5 * np.log((ww * a).sum() / (ww * b).sum()))
                        return np.exp(np.mean(lr))
                    w0 = np.ones(len(names)); est = stat(w0)
                    bs = [stat(np.bincount(rng.integers(0, len(names), len(names)), minlength=len(names)).astype(float)) for _ in range(500)]
                    H.append(dict(protocol=proto, suite=suite, n=int(n), method=m, benchmarks=len(tabs), geomean_rmse_ratio=est,
                                  lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5)))
    pd.DataFrame(H).to_csv(f"{out}/suite_headline.csv", index=False)
    # --- gate decision per the frozen rule ---
    gp = f"{res}/gate.parquet"
    if os.path.exists(gp):
        G = pd.read_parquet(gp)
        g = G[(G.variant == "default") & (G.predictor == "auto") & (G.n1_frac == 0.5) & (G.s1_arm == "uniform") & (G.protocol == "topk")
           & (G.kind == "source_lomo") & (G.n == 0)].copy()
        g["suite"] = np.where(g.benchmark.isin(OPENLLM), "openllm", "helm"); g["ge_tau"] = g.ratio >= 1.2
        dec = g.groupby("suite").agg(benchmarks=("ratio", "size"), n_ge_tau=("ge_tau", "sum")).reset_index()
        dec["majority"] = dec.n_ge_tau > dec.benchmarks / 2
        dec["order"] = "A" if dec.majority.all() and len(dec) == 2 else "B"
        dec.to_csv(f"{out}/gate_decision.csv", index=False); g.to_csv(f"{out}/gate_topk_by_benchmark.csv", index=False)
    # --- power: smallest paired RMSE-ratio effect resolvable = exp(2.8 SE of the log ratio) ---
    P = []
    for _, r in A[(A.variant == "main")].iterrows():
        for col, name in (("se_logratio", "vs_random"), ("se_logratio_u", "vs_twophase_uniform")):
            if col in r and pd.notna(r[col]):
                P.append(dict(benchmark=r.benchmark, protocol=r.protocol, n=r.n, method=r.method, comparison=name, units=r.units,
                              se_logratio=r[col], min_detectable_ratio=float(np.exp(-2.8 * r[col]))))
    pd.DataFrame(P).to_csv(f"{out}/power.csv", index=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
