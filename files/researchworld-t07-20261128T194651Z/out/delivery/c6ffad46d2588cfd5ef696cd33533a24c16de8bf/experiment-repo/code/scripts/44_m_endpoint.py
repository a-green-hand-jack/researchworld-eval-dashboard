"""Claim M (Addendum A1 of protocol_frozen.md): paired RMSE ratio of the single-phase estimators (plug-in `plugin_n`, cross-fit AIPW
`aipw_crossfit`, predictor `auto`) to the best existing baseline at equal n (chosen per (benchmark, protocol, split, n) by source-only
inner CV, results/best_baseline.parquet) and to the other references; strongest-quartile bias/RMSE; signed error vs model strength.
  python -I code/scripts/44_m_endpoint.py RESULTS_DIR OUT_DIR
RESULTS_DIR has units.parquet (from 40_analyze.py), best_baseline.parquet, models.parquet.  Unit of resampling = test model (name),
joint across the benchmarks of a suite.  Pooling for every headline: mean of 0.5 log(MSE_a/MSE_b) over the suite's benchmarks and over
n in {50, 100}; bootstrap 500 replicates.
Writes OUT_DIR/{m_per_benchmark,m_headline,m_quartile_per_benchmark,m_quartile_headline,m_signed_error_by_model}.csv"""
import sys, os
import numpy as np, pandas as pd

B = 500
OPENLLM = ["mmlu_pro", "bbh", "gpqa", "ifeval", "musr", "arc_challenge", "openllm_math"]
EST = ["plugin_n", "aipw_crossfit"]
REFS = ["best_baseline", "random_mean", "reg_random", "aipw_published", "strat_prop", "plugin_n"]
HEAD_N = (50, 100)
VAR_OF = {"family2": dict(main="confirm_main", baselines="confirm_baselines", strat="confirm_strat")}


def suite_of(b): return "openllm" if b in OPENLLM else "helm"


def get_series(U, best, bench, proto, method):
    """units (split_id, model, n, se, err, truth) of `method` ('best_baseline' = the chosen one per split and n) for one benchmark/protocol"""
    v = VAR_OF.get(proto, {})
    mv = v.get("main", "main"); bv = v.get("baselines", "baselines"); sv = v.get("strat", "strat")
    u = U[(U.benchmark == bench) & (U.protocol == proto)]
    if method == "best_baseline":
        bb = best[(best.benchmark == bench) & (best.protocol == proto)]
        parts = []
        for (sp, n), g in bb.groupby(["split_id", "n"]):
            m = g.method.iloc[0]
            var = sv if m.startswith("strat") else bv
            parts.append(u[(u.variant == var) & (u.method == m) & (u.split_id == sp) & (u.n == n)].assign(chosen=m))
        if not parts: return None
        return pd.concat(parts)
    var = sv if method.startswith("strat") else bv if method in ("anchor", "irt_anchor", "metabench") else mv
    return u[(u.variant == var) & (u.method == method)]


def pair(a, b, n):
    a = a[a.n == n].set_index(["split_id", "model"]); b = b[b.n == n].set_index(["split_id", "model"])
    j = a.index.intersection(b.index)
    return a.loc[j], b.loc[j]


def jb(tabs, names_idx, rng, stat_fun):
    """joint bootstrap over model names; tabs = list of (ids, a_se, b_se)"""
    W = np.stack([np.bincount(rng.integers(0, len(names_idx), len(names_idx)), minlength=len(names_idx)) for _ in range(B)]).astype(float)
    est = stat_fun(tabs, np.ones((1, len(names_idx))))[0]
    bs = stat_fun(tabs, W)
    return est, np.percentile(bs, 2.5), np.percentile(bs, 97.5), float(np.std(np.log(bs), ddof=1))


def stat_fun(tabs, W):
    lr = []
    for ids, a, b in tabs:
        w = W[:, ids]; sa = (w * a[None]).sum(1); sb = (w * b[None]).sum(1)
        lr.append(0.5 * np.log(np.maximum(sa, 1e-30) / np.maximum(sb, 1e-30)))
    return np.exp(np.mean(lr, axis=0))


def main(res, out):
    os.makedirs(out, exist_ok=True)
    rng = np.random.default_rng(0)
    U = pd.read_parquet(f"{res}/units.parquet"); best = pd.read_parquet(f"{res}/best_baseline.parquet")
    M = pd.read_parquet(f"{res}/models.parquet")
    per, head, qper, qhead, sgn = [], [], [], [], []
    for proto in ["topk", "family", "family2", "bp_extrap", "random"]:
        benches = sorted(U[U.protocol == proto].benchmark.unique())
        series = {}
        for b in benches:
            for m in EST + REFS:
                s = get_series(U, best, b, proto, m)
                if s is not None and len(s): series[(b, m)] = s
        for est in EST:
            for ref in REFS:
                if ref == est: continue
                for quart in (False, True):
                    tabs = {}; names = sorted(U[U.protocol == proto].model.unique()); nid = {x: i for i, x in enumerate(names)}
                    for b in benches:
                        if (b, est) not in series or (b, ref) not in series: continue
                        for n in (25, 50, 100, 200):
                            a, r = pair(series[(b, est)], series[(b, ref)], n)
                            if len(a) == 0: continue
                            if quart:
                                keep = np.zeros(len(a), bool)
                                sp = a.index.get_level_values(0)
                                for s_ in np.unique(sp):
                                    ix = np.where(sp == s_)[0]
                                    k = max(3, int(np.ceil(0.25 * len(ix))))
                                    keep[ix[np.argsort(-a.truth.to_numpy()[ix])[:k]]] = True
                                a, r = a[keep], r[keep]
                            ids = np.array([nid[x] for x in a.index.get_level_values(1)])
                            tabs[(b, n)] = (ids, a.se.to_numpy(), r.se.to_numpy(), a.err.to_numpy(), r.err.to_numpy())
                    if not tabs: continue
                    for (b, n), (ids, sa, sb, ea, eb) in tabs.items():
                        idx = rng.integers(0, len(ids), size=(B, len(ids)))
                        rr = np.sqrt(sa[idx].mean(1) / sb[idx].mean(1))
                        row = dict(protocol=proto, benchmark=b, suite=suite_of(b), n=n, estimator=est, reference=ref, units=len(ids),
                                   rmse_est=float(np.sqrt(sa.mean())), rmse_ref=float(np.sqrt(sb.mean())), ratio=float(np.sqrt(sa.mean() / sb.mean())),
                                   lo=np.percentile(rr, 2.5), hi=np.percentile(rr, 97.5), se_logratio=float(np.std(np.log(rr), ddof=1)),
                                   bias_est=float(ea.mean()), bias_ref=float(eb.mean()))
                        row["min_detectable_ratio"] = float(np.exp(-2.8 * row["se_logratio"]))
                        (qper if quart else per).append(row)
                    for suite in ("openllm", "helm"):
                        sel = {k: v for k, v in tabs.items() if suite_of(k[0]) == suite}
                        if len({k[0] for k in sel}) < 3 and len(sel) == 0: continue
                        for label, ns in [("pooled", HEAD_N)] + [(f"n={n}", (n,)) for n in (25, 50, 100, 200)]:
                            tt = [(v[0], v[1], v[2]) for k, v in sel.items() if k[1] in ns]
                            if not tt: continue
                            e, lo, hi, se = jb(tt, nid, rng, stat_fun)
                            nb = len({k[0] for k in sel if k[1] in ns})
                            # per-benchmark pooled ratios (n in ns): range and count of benchmarks worse than the reference
                            pb = []
                            for b in {k[0] for k in sel}:
                                xs = [(v[1].mean(), v[2].mean()) for k, v in sel.items() if k[0] == b and k[1] in ns]
                                if xs: pb.append(np.exp(np.mean([0.5 * np.log(x / y) for x, y in xs])))
                            (qhead if quart else head).append(dict(protocol=proto, suite=suite, pooling=label, estimator=est, reference=ref, benchmarks=nb,
                                                                    geomean_rmse_ratio=e, lo=lo, hi=hi, se_logratio=se, min_detectable_ratio=float(np.exp(-2.8 * se)),
                                                                    bench_ratio_min=min(pb), bench_ratio_max=max(pb), benchmarks_worse=int(sum(x > 1 for x in pb))))
        # signed error vs model strength (per test model, plug-in and cross-fit AIPW vs the best baseline and random mean), n in HEAD_N
        for b in benches:
            Ms = M[(M.benchmark == b) & (M.protocol == proto)]
            for n in HEAD_N:
                cols = {}
                for m in EST + ["best_baseline", "random_mean"]:
                    s = series.get((b, m))
                    if s is None: continue
                    s = s[s.n == n].set_index(["split_id", "model"])
                    cols[m] = s.err; cols["truth"] = s.truth
                if "plugin_n" not in cols: continue
                d = pd.DataFrame(cols).dropna(subset=["plugin_n"]).reset_index()
                srcmax = Ms[Ms.role == "source"].groupby("split_id").score.max()
                d["beyond_source_max"] = d.truth - d.split_id.map(srcmax)
                d["benchmark"] = b; d["protocol"] = proto; d["n"] = n
                sgn.append(d)
    pd.DataFrame(per).to_csv(f"{out}/m_per_benchmark.csv", index=False)
    pd.DataFrame(head).to_csv(f"{out}/m_headline.csv", index=False)
    pd.DataFrame(qper).to_csv(f"{out}/m_quartile_per_benchmark.csv", index=False)
    pd.DataFrame(qhead).to_csv(f"{out}/m_quartile_headline.csv", index=False)
    if sgn: pd.concat(sgn).to_csv(f"{out}/m_signed_error_by_model.csv", index=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
