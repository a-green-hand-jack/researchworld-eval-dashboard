"""Core simulation: for each (benchmark, split) and k, R coreset draws shared by all targets of the split.
Writes per-target bias/MSE and per-draw rank metrics for every (design, estimator) key.
usage: python src/run.py --bench gpqa --splits random:0,top --ks 10,25,50,100 --R 100 --out /hutian/results_raw
"""
import argparse, os, sys, time, json
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from data import load_bench, make_splits
import methods as M
from sklearn.linear_model import RidgeCV

DESIGNS = ["srs", "strat", "ney", "clus", "pps"]


def rank_metrics(est, acc, qfrac=0.25):
    """est (R x T), acc (T,). Returns spearman, kendall(tau-b), top-q overlap, each (R,)."""
    from scipy.stats import rankdata
    R, T = est.shape
    re = np.apply_along_axis(rankdata, 1, est)
    ra = rankdata(acc)
    rec = re - re.mean(1, keepdims=True)
    rac = ra - ra.mean()
    sp = (rec @ rac) / (np.sqrt((rec ** 2).sum(1) * (rac ** 2).sum()) + 1e-12)
    sa = np.sign(acc[:, None] - acc[None, :])
    se = np.sign(est[:, :, None] - est[:, None, :])
    num = (se * sa[None]).sum((1, 2))
    den = np.sqrt((sa ** 2).sum() * (se ** 2).sum((1, 2))) + 1e-12
    kt = num / den
    q = max(2, int(np.ceil(qfrac * T)))
    top_true = set(np.argsort(-acc, kind="stable")[:q])
    ov = np.array([len(top_true & set(np.argsort(-e, kind="stable")[:q])) / q for e in est])
    return sp, kt, ov


def run_split(bench, sp, Y, ks, R, seed, out_dir, tag=""):
    Ys, Yt = Y[sp["src"]], Y[sp["tgt"]]
    T, n = Yt.shape
    acc = Yt.mean(1)
    t0 = time.time()
    si = M.SourceInfo(Ys, seed=seed, cache=os.path.join(os.environ.get('BENCH_CACHE', '/hutian/cache'), f"{bench}__{sp['split'].replace(':','-')}__{sp['fold']}__s{seed}.irt.jbl"))
    lab = {"diff": si.strata_diff, "clus": si.strata_cluster()}
    preds = [M.PredCal(si), M.PredIRT(si), M.PredRidge(si), M.PredSrc(si)]
    t_setup = time.time() - t0
    rows_t, rows_r = [], []
    Ys_f = Ys.astype(np.float64)
    for k in ks:
        if k >= n:
            continue
        est = {}
        def put(key, r, v):
            if key not in est:
                est[key] = np.zeros((R, T))
            est[key][r] = v
        for r in range(R):
            g = np.random.default_rng((seed, r))
            U = g.random(n)
            U2 = g.random()
            des = {
                "srs": M.design_srs(n, k, U),
                "strat": M.design_strat(si, k, U, lab["diff"], "prop"),
                "ney": M.design_strat(si, k, U, lab["diff"], "ney", 0.5),
                "clus": M.design_strat(si, k, U, lab["clus"], "prop"),
                "pps": M.design_pps(si, k, U, U2, "s", 0.5),
            }
            for dn, (idx, w) in des.items():
                Yc = Yt[:, idx].astype(np.float64)
                put((dn, "plain"), r, Yc @ w)
                for pr in preds:
                    st = pr.fit(idx, Yc)
                    d, mb = M.est_diff_and_mb(pr, st, Yc, idx, w, n)
                    put((dn, pr.name + "-diff"), r, d)
                    if pr.name != "src":
                        put((dn, pr.name + "-mb"), r, mb)
                        if dn in ("srs", "ney"):
                            e2, lam = M.est_reg(pr, st, Yc, idx, w, n)
                            put((dn, pr.name + "-reg"), r, e2)
            # benchpred "random sampling and learn": ridge from the source models' coreset outcomes to their full accuracy
            idx = des["srs"][0]
            rg = RidgeCV().fit(Ys_f[:, idx], Ys_f.mean(1))
            put(("srs", "rslearn"), r, rg.predict(Yt[:, idx].astype(np.float64)))
        put_const = np.tile(Ys.mean(1).mean(), (R, T))
        est[("none", "srcmean")] = put_const
        for key, e in est.items():
            err = e - acc[None, :]
            bias = err.mean(0)
            mse = (err ** 2).mean(0)
            for t in range(T):
                rows_t.append((bench, sp["split"], sp["fold"], key[0], key[1], k, t, acc[t], bias[t], mse[t], R))
            spm, ktm, ov = rank_metrics(e, acc)
            for r in range(R):
                rows_r.append((bench, sp["split"], sp["fold"], key[0], key[1], k, r, spm[r], ktm[r], ov[r]))
        print(f"{bench} {sp['split']}:{sp['fold']} k={k} done {time.time()-t0:.0f}s (setup {t_setup:.0f}s, irt d={si.irt_d})", flush=True)
    dt = pd.DataFrame(rows_t, columns=["bench", "split", "fold", "design", "est", "k", "t", "acc", "bias", "mse", "R"])
    dr = pd.DataFrame(rows_r, columns=["bench", "split", "fold", "design", "est", "k", "draw", "spearman", "kendall", "top_overlap"])
    meta = dict(bench=bench, split=sp["split"], fold=sp["fold"], m_src=len(sp["src"]), n_tgt=T, n=n, irt_d=si.irt_d,
                irt_val=si.irt_val, secs=time.time() - t0, R=R, ks=list(ks), seed=seed)
    os.makedirs(out_dir, exist_ok=True)
    nm = f"{bench}__{sp['split'].replace(':','-')}__{sp['fold']}{tag}"
    dt.to_parquet(os.path.join(out_dir, nm + "__target.parquet"))
    dr.to_parquet(os.path.join(out_dir, nm + "__rank.parquet"))
    json.dump(meta, open(os.path.join(out_dir, nm + "__meta.json"), "w"), default=float)
    return meta


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True)
    ap.add_argument("--splits", default="all")  # e.g. random:0,top:0
    ap.add_argument("--ks", default="10,25,50,100,200")
    ap.add_argument("--R", type=int, default=100)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="/hutian/results_raw")
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    Y, names, info = load_bench(a.bench)
    sps = make_splits(a.bench, Y, names)
    if a.splits != "all":
        if a.splits == "A":
            sps = [s for s in sps if s["split"].startswith(("random", "pool"))]
        elif a.splits == "B":
            sps = [s for s in sps if not s["split"].startswith(("random", "pool"))]
        else:
            want = []
            for x in a.splits.split(","):
                nm_, _, f_ = x.rpartition(":")
                want.append((nm_, f_) if f_.isdigit() else (x, "0"))
            sps = [s for s in sps if (s["split"], str(s["fold"])) in want]
    for sp in sps:
        nm = f"{a.bench}__{sp['split'].replace(':','-')}__{sp['fold']}{a.tag}__meta.json"
        if os.path.exists(os.path.join(a.out, nm)):
            print("skip", nm); continue
        run_split(a.bench, sp, Y, [int(x) for x in a.ks.split(",")], a.R, a.seed, a.out, a.tag)
