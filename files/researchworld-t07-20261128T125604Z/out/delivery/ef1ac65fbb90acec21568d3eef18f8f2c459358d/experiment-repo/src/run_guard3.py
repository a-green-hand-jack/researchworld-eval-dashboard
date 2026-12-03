"""Exploratory pre-test guard D3 (preregistration revision 5, second amendment): the pre-test is a part of the unbiased branch's own coreset.
    main draw: ney coreset of k items (the `ney/ridge-diff` design at the full budget k)
    pre-test: a uniformly random half (k_p = k // 2 items) of that coreset; a_p = design-weighted (Hajek) mean of the half, se_p = sqrt(a_p (1 - a_p) / k_p)
    a_p + se_p >= a_max (max full-benchmark accuracy of the split's sources) -> ney/ridge-diff with all k items (the pre-test costs nothing)
    else -> Lasso with k items (deterministic given the sources; src/run_published.m_lasso); this branch has paid k_p test items beyond k
Writes per-target MSE/bias of the guard cell (`g3`) and of its two branches (`g3-diff`, `g3-lasso`), per-target switch rate, ranking metrics.
usage: python src/run_guard3.py --bench gpqa --splits all --ks 50,100 --R 100 --out /hutian/results_guard3
"""
import argparse, os, sys, time, json
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from data import load_bench, make_splits
import methods as M
from run import rank_metrics
from run_published import m_lasso


def run_split(bench, sp, Y, ks, R, seed, out_dir):
    Ys, Yt = Y[sp["src"]], Y[sp["tgt"]]
    T, n = Yt.shape
    acc = Yt.mean(1)
    a_max = Ys.mean(1).max()
    t0 = time.time()
    si = M.SourceInfo(Ys, seed=seed, cache=os.path.join(os.environ.get('BENCH_CACHE', '/hutian/cache'), f"{bench}__{sp['split'].replace(':','-')}__{sp['fold']}__s{seed}.irt.jbl"))
    pr = M.PredRidge(si)
    rows_t, rows_r, rows_s = [], [], []
    for k in ks:
        kp = k // 2
        b = k
        if k >= n:
            continue
        lasso = m_lasso(si, Ys.astype(np.float64), Yt.astype(np.float64), b, seed)  # (T,), deterministic
        est = {key: np.zeros((R, T)) for key in ("g3", "g3-diff", "g3-lasso")}
        sw = np.zeros((R, T))
        for r in range(R):
            gm = np.random.default_rng((seed, r, 2))
            gp = np.random.default_rng((seed, r, 3))
            U = gm.random(n)
            _ = gm.random()
            idx, w = M.design_strat(si, k, U, si.strata_diff, "ney", 0.5)
            half = gp.permutation(len(idx))[:kp]
            Yc = Yt[:, idx].astype(np.float64)
            ap = (Yc[:, half] @ w[half]) / w[half].sum()
            sep = np.sqrt(np.clip(ap * (1 - ap), 0, None) / kp)
            s = (ap + sep) >= a_max
            st = pr.fit(idx, Yc)
            d, _mb = M.est_diff_and_mb(pr, st, Yc, idx, w, n)
            est["g3-diff"][r], est["g3-lasso"][r] = d, lasso
            est["g3"][r] = np.where(s, d, lasso)
            sw[r] = s
        for key, e in est.items():
            err = e - acc[None, :]
            bias, mse = err.mean(0), (err ** 2).mean(0)
            for t in range(T):
                rows_t.append((bench, sp["split"], sp["fold"], "ney", key, k, t, acc[t], bias[t], mse[t], R))
            spm, ktm, ov = rank_metrics(e, acc)
            for r in range(R):
                rows_r.append((bench, sp["split"], sp["fold"], "ney", key, k, r, spm[r], ktm[r], ov[r]))
        for t in range(T):
            rows_s.append((bench, sp["split"], sp["fold"], k, t, sw[:, t].mean(), a_max))
        print(f"{bench} {sp['split']}:{sp['fold']} k={k} {time.time()-t0:.0f}s", flush=True)
    dt = pd.DataFrame(rows_t, columns=["bench", "split", "fold", "design", "est", "k", "t", "acc", "bias", "mse", "R"])
    dr = pd.DataFrame(rows_r, columns=["bench", "split", "fold", "design", "est", "k", "draw", "spearman", "kendall", "top_overlap"])
    ds = pd.DataFrame(rows_s, columns=["bench", "split", "fold", "k", "t", "switch_rate", "a_max"])
    os.makedirs(out_dir, exist_ok=True)
    nm = f"{bench}__{sp['split'].replace(':','-')}__{sp['fold']}"
    dt.to_parquet(os.path.join(out_dir, nm + "__target.parquet"))
    dr.to_parquet(os.path.join(out_dir, nm + "__rank.parquet"))
    ds.to_parquet(os.path.join(out_dir, nm + "__switch.parquet"))
    json.dump(dict(bench=bench, split=sp["split"], fold=sp["fold"], R=R, seed=seed, ks=list(ks), secs=time.time() - t0), open(os.path.join(out_dir, nm + "__meta.json"), "w"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True)
    ap.add_argument("--splits", default="all")
    ap.add_argument("--ks", default="50,100")
    ap.add_argument("--R", type=int, default=100)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="/hutian/results_guard3")
    a = ap.parse_args()
    Y, names, info = load_bench(a.bench)
    sps = make_splits(a.bench, Y, names)
    for sp in sps:
        nm = f"{a.bench}__{sp['split'].replace(':','-')}__{sp['fold']}__meta.json"
        if os.path.exists(os.path.join(a.out, nm)):
            print("skip", nm); continue
        run_split(a.bench, sp, Y, [int(x) for x in a.ks.split(",")], a.R, a.seed, a.out)
