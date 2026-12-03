"""Exploratory guard rule (preregistration revision 5, section D). On the shared `ney` coreset of each draw (same draws as src/run.py):
    a_hat = ney/plain estimate, a_max = max full-benchmark accuracy of the split's source models, se = sqrt(a_hat (1 - a_hat) / k)
    guard = ney/ridge-diff estimate if a_hat + se >= a_max else ney/ridge-mb estimate.
Writes the guard cell and its three constituents (they must reproduce the main run exactly: checked by scripts/check_guard.py) plus the per-target switch rate.
usage: python src/run_guard.py --bench gpqa --splits all --ks 10,25,50,100,200 --R 100 --out /hutian/results_guard
"""
import argparse, os, sys, time, json
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from data import load_bench, make_splits
import methods as M
from run import rank_metrics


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
        if k >= n:
            continue
        est = {key: np.zeros((R, T)) for key in ("plain", "ridge-mb", "ridge-diff", "ridge-guard")}
        sw = np.zeros((R, T))
        for r in range(R):
            g = np.random.default_rng((seed, r))
            U = g.random(n)
            U2 = g.random()
            idx, w = M.design_strat(si, k, U, si.strata_diff, "ney", 0.5)
            Yc = Yt[:, idx].astype(np.float64)
            plain = Yc @ w
            st = pr.fit(idx, Yc)
            d, mb = M.est_diff_and_mb(pr, st, Yc, idx, w, n)
            se = np.sqrt(np.clip(plain * (1 - plain), 0, None) / k)
            s = (plain + se) >= a_max
            est["plain"][r], est["ridge-mb"][r], est["ridge-diff"][r] = plain, mb, d
            est["ridge-guard"][r] = np.where(s, d, mb)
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
    ap.add_argument("--ks", default="10,25,50,100,200")
    ap.add_argument("--R", type=int, default=100)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="/hutian/results_guard")
    a = ap.parse_args()
    Y, names, info = load_bench(a.bench)
    sps = make_splits(a.bench, Y, names)
    for sp in sps:
        nm = f"{a.bench}__{sp['split'].replace(':','-')}__{sp['fold']}__meta.json"
        if os.path.exists(os.path.join(a.out, nm)):
            print("skip", nm); continue
        run_split(a.bench, sp, Y, [int(x) for x in a.ks.split(",")], a.R, a.seed, a.out)
