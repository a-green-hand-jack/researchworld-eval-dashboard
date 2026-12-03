"""Exploratory pre-test guard D2 (preregistration revision 5 amendment). Total budget k = k_p + b, k_p = k // 2, b = k - k_p.
    pre-test: ney coreset of k_p items (own draw) -> a_p = plain estimate, se_p = sqrt(a_p (1 - a_p) / k_p)
    a_p + se_p >= a_max (max full-benchmark accuracy of the split's sources) -> ney/ridge-diff with b items (own draw)
    else -> Lasso with b items (deterministic given the sources; src/run_published.m_lasso)
Writes per-target MSE/bias of the guard cell (`g2`) and of its two branches at budget b (`g2-diff`, `g2-lasso`), per-target switch rate, ranking metrics.
usage: python src/run_guard2.py --bench gpqa --splits all --ks 50,100 --R 100 --out /hutian/results_guard2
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
        b = k - kp
        if k >= n:
            continue
        lasso = m_lasso(si, Ys.astype(np.float64), Yt.astype(np.float64), b, seed)  # (T,), deterministic
        est = {key: np.zeros((R, T)) for key in ("g2", "g2-diff", "g2-lasso")}
        sw = np.zeros((R, T))
        for r in range(R):
            gp = np.random.default_rng((seed, r, 1))
            gm = np.random.default_rng((seed, r, 2))
            Up = gp.random(n)
            idp, wp = M.design_strat(si, kp, Up, si.strata_diff, "ney", 0.5)
            ap = Yt[:, idp].astype(np.float64) @ wp
            sep = np.sqrt(np.clip(ap * (1 - ap), 0, None) / kp)
            s = (ap + sep) >= a_max
            U = gm.random(n)
            _ = gm.random()
            idx, w = M.design_strat(si, b, U, si.strata_diff, "ney", 0.5)
            Yc = Yt[:, idx].astype(np.float64)
            st = pr.fit(idx, Yc)
            d, _mb = M.est_diff_and_mb(pr, st, Yc, idx, w, n)
            est["g2-diff"][r], est["g2-lasso"][r] = d, lasso
            est["g2"][r] = np.where(s, d, lasso)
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
    ap.add_argument("--out", default="/hutian/results_guard2")
    a = ap.parse_args()
    Y, names, info = load_bench(a.bench)
    sps = make_splits(a.bench, Y, names)
    for sp in sps:
        nm = f"{a.bench}__{sp['split'].replace(':','-')}__{sp['fold']}__meta.json"
        if os.path.exists(os.path.join(a.out, nm)):
            print("skip", nm); continue
        run_split(a.bench, sp, Y, [int(x) for x in a.ks.split(",")], a.R, a.seed, a.out)
