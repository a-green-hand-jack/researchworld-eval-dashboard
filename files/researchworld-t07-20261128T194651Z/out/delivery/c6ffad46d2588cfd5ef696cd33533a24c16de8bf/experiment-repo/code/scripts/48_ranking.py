"""C4: ranking of test models by the estimates (analysis request #7; study outline row C4).
  python -I code/scripts/48_ranking.py cells DRAWS_DIR BEST_BASELINE.parquet OUT_DIR [BENCH ...]   # one pickle per benchmark
  python -I code/scripts/48_ranking.py combine OUT_DIR                                          # tables with joint model bootstrap
For every (benchmark, protocol, split, method, n) and every design draw the estimates of the test models are compared with their true
benchmark accuracies.  All designs share the draw across test models (same item permutation for the uniform designs; the anchor / stratified
baselines use one seed per draw for all models; `twophase_neyman_adaptive` draws per model).  Quantities, averaged over draws:
  kendall      sum over test-model pairs with different true accuracy of sign(est_i - est_j) * sign(true_i - true_j) / (number of such pairs)
               (ties in the estimate count 0; pairwise-order accuracy = (1 + kendall) / 2)
  spearman     rank correlation of estimates and truths over the test models
  top1         share of draws whose highest estimate (ties split evenly) is the truly best test model
  noise ceiling  the same quantities for truth + independent Gaussian noise with the sampling s.d. of an n-item random mean,
               sqrt(theta (1 - theta) (1 - n/N) / n), 200 replicates: the rank agreement of n-item sampling noise that is independent across models
Unit of resampling = test model (name), joint across benchmarks and splits; kendall of a bootstrap replicate is the weighted pair sum
w' C w / w' D w within each split, averaged over the benchmark's splits, then over the suite's benchmarks.  B = 500.
`decidable` = every split of the benchmark/protocol has at least 20 test models (study outline C4)."""
import sys, os, glob, pickle
import numpy as np, pandas as pd, pyarrow.parquet as pq

METHODS = ["random_mean", "plugin_n", "aipw_crossfit", "reg_random", "aipw_published", "model_only", "twophase_uniform",
           "twophase_neyman_shared_a0.2", "twophase_neyman_adaptive_a0.2", "anchor", "irt_anchor", "metabench", "strat_prop", "strat_neyman"]
PROTOS = {"topk": ["main", "baselines", "strat"], "family": ["main", "baselines", "strat"], "family2": ["confirm_main", "confirm_baselines", "confirm_strat"]}
OPENLLM = ["mmlu_pro", "bbh", "gpqa", "ifeval", "musr", "arc_challenge", "openllm_math"]
B = 500


def cell_stats(E, t, N, n, rng):
    """E (D,T) estimates, t (T,) truths -> C (T,T) mean concordance, Dm (T,T) pairs with different truth, spearman, top1"""
    st = np.sign(t[:, None] - t[None, :]); Dm = np.abs(st)
    C = np.zeros_like(st, dtype=np.float32)
    for d in range(len(E)):
        C += np.sign(E[d][:, None] - E[d][None, :]) * st
    C /= len(E)
    rt = np.argsort(np.argsort(t)).astype(float)
    sp = []; top = []
    best = int(np.argmax(t))
    for d in range(len(E)):
        r = pd.Series(E[d]).rank().to_numpy()
        sp.append(np.corrcoef(r, rt)[0, 1])
        mx = E[d].max(); ties = E[d] == mx
        top.append(float(ties[best]) / ties.sum())
    return C, Dm.astype(np.float32), float(np.nanmean(sp)), float(np.mean(top))


def cells(draws, bbfile, out, benches):
    best = pd.read_parquet(bbfile)
    rng = np.random.default_rng(0)
    os.makedirs(out, exist_ok=True)
    for bench in benches:
        res = {}
        for proto, variants in PROTOS.items():
            frames = []
            for v in variants:
                for f in glob.glob(f"{draws}/benchmark={bench}/part-*-{v}-{'family2' if proto == 'family2' else proto}.parquet"):
                    d = pq.read_table(f, columns=["split_id", "method", "n_nominal", "model", "draw", "estimate", "truth", "N"]).to_pandas()
                    d["method"] = d["method"].astype(str); d["model"] = d["model"].astype(str)
                    d = d[d.method.isin(METHODS + ["model_only"])]
                    frames.append(d.drop_duplicates(["split_id", "method", "n_nominal", "model", "draw"]))
            if not frames: continue
            D = pd.concat(frames, ignore_index=True)
            bb = best[(best.benchmark == bench) & (best.protocol == proto)]
            chosen = {(int(r.split_id), int(r.n)): r.method for r in bb.itertuples()}
            for sp in sorted(D.split_id.unique()):
                Ds = D[D.split_id == sp]
                for n in (25, 50, 100, 200):
                    N = int(Ds.N.iloc[0])
                    for m in METHODS + ["best_baseline"]:
                        mm = chosen.get((int(sp), n)) if m == "best_baseline" else m
                        if mm is None: continue
                        x = Ds[(Ds.method == mm) & (Ds.n_nominal == (0 if mm == "model_only" else n))]
                        if len(x) == 0: continue
                        P = x.pivot(index="draw", columns="model", values="estimate").dropna(axis=1)
                        names = list(P.columns)
                        t = x.drop_duplicates("model").set_index("model").truth.loc[names].to_numpy(np.float64)
                        C, Dm, sp_, top = cell_stats(P.to_numpy(np.float64), t, N, n, rng)
                        res[(proto, int(sp), n, m)] = dict(names=names, C=C, Dm=Dm, spearman=sp_, top1=top, T=len(names), truth=t, chosen=mm if m == "best_baseline" else None)
                    # noise ceiling
                    names = sorted(Ds.model.unique()); tt = Ds.drop_duplicates("model").set_index("model").truth.loc[names].to_numpy(np.float64)
                    sd = np.sqrt(np.clip(tt * (1 - tt) * (1 - n / N) / n, 0, None))
                    E = tt[None] + rng.normal(size=(200, len(tt))) * sd[None]
                    C, Dm, sp_, top = cell_stats(E, tt, N, n, rng)
                    res[(proto, int(sp), n, "noise_ceiling")] = dict(names=names, C=C, Dm=Dm, spearman=sp_, top1=top, T=len(names), truth=tt, chosen=None)
            print(bench, proto, len(res), flush=True)
        pickle.dump(res, open(f"{out}/rank_{bench}.pkl", "wb"))


def combine(out):
    rng = np.random.default_rng(1)
    R = {os.path.basename(f)[5:-4]: pickle.load(open(f, "rb")) for f in sorted(glob.glob(f"{out}/rank_*.pkl"))}
    allnames = sorted({x for r in R.values() for v in r.values() for x in v["names"]}); nid = {x: i for i, x in enumerate(allnames)}
    W = np.stack([np.bincount(rng.integers(0, len(allnames), len(allnames)), minlength=len(allnames)) for _ in range(B)]).astype(float)
    W1 = np.ones((1, len(allnames)))

    def tau(bench, proto, m, n, Wm):
        """(len(Wm),) kendall per replicate of one (benchmark, protocol, method, n): mean over splits of w'Cw / w'Dw"""
        out_ = []
        for (p, sp, nn, mm), v in R[bench].items():
            if p == proto and nn == n and mm == m:
                ids = np.array([nid[x] for x in v["names"]]); w = Wm[:, ids]
                out_.append(np.einsum("bi,ij,bj->b", w, v["C"], w) / np.maximum(np.einsum("bi,ij,bj->b", w, v["Dm"], w), 1e-9))
        return np.mean(out_, axis=0) if out_ else None

    def stat(bench, proto, m, n, key):
        xs = [v[key] for (p, sp, nn, mm), v in R[bench].items() if p == proto and nn == n and mm == m]
        return float(np.mean(xs)) if xs else np.nan

    rows, head = [], []
    methods = METHODS + ["best_baseline", "noise_ceiling"]
    for proto in PROTOS:
        for n in (25, 50, 100, 200):
            T_min = {}
            for bench in R:
                Ts = [v["T"] for (p, sp, nn, mm), v in R[bench].items() if p == proto and nn == n and mm == "random_mean"]
                T_min[bench] = min(Ts) if Ts else 0
            for m in methods:
                tb = {}
                for bench in R:
                    if T_min[bench] == 0: continue
                    t = tau(bench, proto, m, n, np.vstack([W1, W]))
                    if t is None: continue
                    tb[bench] = t
                    rows.append(dict(protocol=proto, benchmark=bench, suite="openllm" if bench in OPENLLM else "helm", n=n, method=m, test_models_min_split=T_min[bench],
                                     decidable=T_min[bench] >= 20, kendall=t[0], lo=np.percentile(t[1:], 2.5), hi=np.percentile(t[1:], 97.5),
                                     spearman=stat(bench, proto, m, n, "spearman"), top1=stat(bench, proto, m, n, "top1")))
                for suite, bl in (("openllm", OPENLLM), ("helm", [b for b in R if b not in OPENLLM])):
                    bs = [b for b in tb if b in bl and T_min[b] >= 20]
                    if not bs: continue
                    mean = np.mean([tb[b] for b in bs], axis=0)
                    head.append(dict(protocol=proto, suite=suite, n=n, method=m, benchmarks=len(bs), kendall=mean[0], lo=np.percentile(mean[1:], 2.5), hi=np.percentile(mean[1:], 97.5),
                                     spearman=np.mean([stat(b, proto, m, n, "spearman") for b in bs]), top1=np.mean([stat(b, proto, m, n, "top1") for b in bs]),
                                     pairwise_accuracy=(1 + mean[0]) / 2))
                    if m != "random_mean":
                        rb = [tau(b, proto, "random_mean", n, np.vstack([W1, W])) for b in bs]
                        dm = mean - np.mean(rb, axis=0)
                        head[-1].update(kendall_minus_random_mean=dm[0], diff_lo=np.percentile(dm[1:], 2.5), diff_hi=np.percentile(dm[1:], 97.5))
    pd.DataFrame(rows).to_csv(f"{out}/rank_per_benchmark.csv", index=False)
    pd.DataFrame(head).to_csv(f"{out}/rank_headline.csv", index=False)


if __name__ == "__main__":
    if sys.argv[1] == "cells":
        draws, bb, out = sys.argv[2:5]
        benches = sys.argv[5:] or sorted(os.path.basename(p).split("=")[1] for p in glob.glob(f"{draws}/benchmark=*"))
        cells(draws, bb, out, benches)
    else:
        combine(sys.argv[2])
