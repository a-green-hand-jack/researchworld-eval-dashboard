"""Cross-fitting ablation (Brief, C2): strictly cross-fitted difference estimators with fold-stratified sampling.
Items are pre-assigned to F folds (random, independent of the draw); k/F items sampled per fold (SRS); for fold f the predictor is fitted on
the sample of the other folds, its mean over *all* items of fold f is used, and the residual correction on fold f uses fold f's sample.
design = 'cfF', est in {plain, cal-xf, irt-xf, ridge-xf}.  usage: python src/run_crossfit.py --bench gpqa --splits random:0,top
"""
import argparse, os, sys, time, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from data import load_bench, make_splits
import methods as M
from run import rank_metrics


def crossfit_est(pred, folds_items, samples, Yt, n):
    """folds_items: list of arrays of all item ids per fold; samples: list of sampled ids per fold."""
    F = len(folds_items)
    T = Yt.shape[0]
    est = np.zeros(T)
    for f in range(F):
        rest = np.concatenate([samples[g] for g in range(F) if g != f])
        Yr = Yt[:, rest].astype(np.float64)
        st = pred.fit(rest, Yr)
        Gf = pred.predict(st, folds_items[f])
        gs = pred.predict(st, samples[f])
        Nf = len(folds_items[f])
        est += (Nf / n) * (Gf.mean(1) + (Yt[:, samples[f]] - gs).mean(1))
    return est


def run_split(bench, sp, Y, ks, Fs, R, seed, out_dir):
    Ys, Yt = Y[sp["src"]], Y[sp["tgt"]]
    T, n = Yt.shape
    acc = Yt.mean(1)
    t0 = time.time()
    si = M.SourceInfo(Ys, seed=seed, cache=os.path.join(os.environ.get('BENCH_CACHE', '/hutian/cache'), f"{bench}__{sp['split'].replace(':','-')}__{sp['fold']}__s{seed}.irt.jbl"))
    preds = {"cal": M.PredCal(si), "irt": M.PredIRT(si), "ridge": M.PredRidge(si)}
    rows_t, rows_r = [], []
    for k in ks:
        for F in Fs:
            if k < 2 * F or k >= n // 2:
                continue
            est = {}
            for r in range(R):
                g = np.random.default_rng((seed, 1000 + r))
                perm = g.permutation(n)
                folds = np.array_split(perm, F)   # fold assignment is part of the draw but independent of the sample within folds
                kf = np.full(F, k // F)
                kf[: k - kf.sum()] += 1
                samples = [fi[g.permutation(len(fi))[:kk]] for fi, kk in zip(folds, kf)]
                plain = sum((len(folds[f]) / n) * Yt[:, samples[f]].mean(1) for f in range(F))
                est.setdefault("plain", np.zeros((R, T)))[r] = plain
                for pn, pr in preds.items():
                    est.setdefault(pn + "-xf", np.zeros((R, T)))[r] = crossfit_est(pr, folds, samples, Yt, n)
            for en, e in est.items():
                err = e - acc[None, :]
                bias, mse = err.mean(0), (err ** 2).mean(0)
                for t in range(T):
                    rows_t.append((bench, sp["split"], sp["fold"], f"cf{F}", en, k, t, acc[t], bias[t], mse[t], R))
                spm, ktm, ov = rank_metrics(e, acc)
                for r in range(R):
                    rows_r.append((bench, sp["split"], sp["fold"], f"cf{F}", en, k, r, spm[r], ktm[r], ov[r]))
            print(f"{bench} {sp['split']}:{sp['fold']} k={k} F={F} {time.time()-t0:.0f}s", flush=True)
    dt = pd.DataFrame(rows_t, columns=["bench", "split", "fold", "design", "est", "k", "t", "acc", "bias", "mse", "R"])
    dr = pd.DataFrame(rows_r, columns=["bench", "split", "fold", "design", "est", "k", "draw", "spearman", "kendall", "top_overlap"])
    nm = f"{bench}__{sp['split'].replace(':','-')}__{sp['fold']}__cf"
    dt.to_parquet(os.path.join(out_dir, nm + "__target.parquet"))
    dr.to_parquet(os.path.join(out_dir, nm + "__rank.parquet"))
    json.dump(dict(bench=bench, split=sp["split"], fold=sp["fold"], secs=time.time() - t0, R=R, ks=list(ks), Fs=list(Fs), irt_d=si.irt_d),
              open(os.path.join(out_dir, nm + "__meta.json"), "w"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True)
    ap.add_argument("--splits", default="random:0,top")
    ap.add_argument("--ks", default="25,50,100")
    ap.add_argument("--Fs", default="2,5,10")
    ap.add_argument("--R", type=int, default=100)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="/hutian/results_raw")
    a = ap.parse_args()
    Y, names, info = load_bench(a.bench)
    sps = make_splits(a.bench, Y, names)
    want = []
    for x in a.splits.split(","):
        nm_, _, f_ = x.rpartition(":")
        want.append((nm_, f_) if f_.isdigit() else (x, "0"))
    if a.splits == "shift":   # every non-random, non-pool split: top, size, family:*
        sps = [s for s in sps if s["split"] == "top" or s["split"] == "size" or s["split"].startswith("family:")]
    else:
        sps = [s for s in sps if (s["split"], str(s["fold"])) in want]
    for sp in sps:
        nm = f"{a.bench}__{sp['split'].replace(':','-')}__{sp['fold']}__cf__meta.json"
        if os.path.exists(os.path.join(a.out, nm)):
            print("skip", nm); continue
        run_split(a.bench, sp, Y, [int(x) for x in a.ks.split(",")], [int(x) for x in a.Fs.split(",")], a.R, a.seed, a.out)
