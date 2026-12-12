"""Run all estimators on one benchmark for given regimes/budgets; write a long table of estimates.

usage: python -m bp.run BENCH OUT.parquet --regimes r0,r1_10,... --budgets 25,50,100,200 --draws 100
Each row: one (fold, test model, budget, method, draw). est/se in accuracy units (0..1).
"""
import argparse, time, hashlib, sys
import numpy as np
import pandas as pd

from . import data, methods as M, irt as irtm

METHODS = ["rand_mean", "ppi_s", "reg_s", "reg_sf", "reg_pca5", "post_s", "post_iso_s", "pre_s", "pre_iso_s",
           "pre_sf", "pre_iso_sf", "anchor", "irt_rand", "irt_aipw", "tiny"]


def seed_of(*a):
    return int(hashlib.sha256("|".join(map(str, a)).encode()).hexdigest()[:8], 16)


def tune_irt(S, seed, cfgs=((1, 0.05), (2, 0.05), (4, 0.05), (1, 1.0))):
    """Choose IRT (dim, ability-prior precision) inside the sources only: fit on the weakest 90% of
    sources, validate on the strongest 10% (pseudo-extrapolation), n=100 random items."""
    m, N = S.shape
    order = np.argsort(S.mean(1))
    nv = max(3, m // 10)
    tr, va = order[:-nv], order[-nv:]
    rng = np.random.default_rng(seed)
    idx = M.draw_indices(N, min(100, N // 2), 20, rng)
    best, bestc = 1e9, cfgs[0]
    for d, prec in cfgs:
        A, b = irtm.fit_irt(S[tr], d=d, seed=seed)
        y = S[va][:, idx]
        th = irtm.map_ability(A, b, idx, y, prec=prec)
        est = irtm.predict_all(A, b, th)
        mae = np.abs(est - S[va].mean(1)[:, None]).mean()
        if mae < best:
            best, bestc = mae, (d, prec)
    return dict(d=bestc[0], prec=bestc[1]), best


def run_fold(Y, fam, names, bench, fname, src, te, budgets, D, methods, log):
    S, Yt = Y[src], Y[te]
    N = Y.shape[1]
    sd = seed_of(bench, fname)
    t0 = time.time()
    cfg, tmae = tune_irt(S, sd) if any(k.startswith("irt") or k == "tiny" for k in methods) else (None, None)
    ctx = M.Ctx(S, Yt, seed=sd, irt_cfg=cfg, fam_src=fam[src])
    log(f"{bench} {fname} sources={len(src)} test={len(te)} irt={cfg} tune_mae={tmae} t={time.time()-t0:.0f}s")
    truth = Yt.mean(1)
    accS = S.mean(1)
    finfo = dict(bench=bench, fold=fname, n_sources=len(src), n_test=len(te), src_max_acc=float(accS.max()),
                 src_mean_acc=float(accS.mean()), src_top20_mean_acc=float(np.sort(accS)[-max(3, len(src) // 5):].mean()),
                 irt_d=cfg["d"] if cfg else -1, irt_prec=cfg["prec"] if cfg else -1)
    rows = []
    for n in budgets:
        if n >= N:
            continue
        rng = np.random.default_rng(seed_of(bench, fname, n, "idx"))
        idx = M.draw_indices(N, n, D, rng)  # common random numbers for all random designs
        pre = {}
        for cov in ("s", "sf"):
            pre[cov] = M.pre_stratified_idx(ctx, n, D, np.random.default_rng(seed_of(bench, fname, n, "pre", cov)), cov)
        res = {}
        for k in methods:
            if ":" in k:  # ablation grammar  design:covariate[:Kdivisor]   design in pre, preiso, post, postiso, reg
                parts = k.split(":")
                des, cv = parts[0], parts[1]
                K = max(2, n // int(parts[2])) if len(parts) > 2 else None
                if des == "reg":
                    res[k] = M.regression(ctx, idx, cv)
                elif des in ("post", "postiso"):
                    res[k] = M.post_stratified(ctx, idx, cv, iso=(des == "postiso"), K=K)
                elif des in ("ney", "neyiso"):
                    ii = M.neyman_idx(ctx, n, D, np.random.default_rng(seed_of(bench, fname, n, "ney", cv, K)), cv, K)
                    res[k] = M.neyman_stratified(ctx, ii, cv, iso=(des == "neyiso"), K=K)
                else:
                    ii = M.pre_stratified_idx(ctx, n, D, np.random.default_rng(seed_of(bench, fname, n, "pre", cv, K)), cv, K)
                    res[k] = M.pre_stratified(ctx, ii, cv, iso=(des == "preiso"), K=K)
            elif k == "rand_mean": res[k] = M.rand_mean(ctx, idx)
            elif k == "ppi_s": res[k] = M.ppi_uncalibrated(ctx, idx)
            elif k == "reg_s": res[k] = M.regression(ctx, idx, "s")
            elif k == "reg_sf": res[k] = M.regression(ctx, idx, "sf")
            elif k == "reg_pca5": res[k] = M.regression(ctx, idx, "pca5")
            elif k == "post_s": res[k] = M.post_stratified(ctx, idx, "s")
            elif k == "post_iso_s": res[k] = M.post_stratified(ctx, idx, "s", iso=True)
            elif k == "pre_s": res[k] = M.pre_stratified(ctx, pre["s"], "s")
            elif k == "pre_iso_s": res[k] = M.pre_stratified(ctx, pre["s"], "s", iso=True)
            elif k == "pre_sf": res[k] = M.pre_stratified(ctx, pre["sf"], "sf")
            elif k == "pre_iso_sf": res[k] = M.pre_stratified(ctx, pre["sf"], "sf", iso=True)
            elif k == "anchor": res[k] = M.anchor_est(ctx, n, D)
            elif k == "irt_rand": res[k] = M.irt_random(ctx, idx)
            elif k == "irt_aipw": res[k] = M.irt_random(ctx, idx, aipw=True)
            elif k == "tiny": res[k] = M.tiny(ctx, n, D)
        for k, (est, se) in res.items():
            t, Dd = est.shape
            rows.append(pd.DataFrame(dict(
                bench=bench, fold=fname, n=n, method=k,
                model=np.repeat(te, Dd), draw=np.tile(np.arange(Dd), t),
                est=est.reshape(-1).astype(np.float32), se=se.reshape(-1).astype(np.float32),
                truth=np.repeat(truth, Dd).astype(np.float32))))
        log(f"  n={n} done t={time.time()-t0:.0f}s")
    return pd.concat(rows), finfo


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bench"); ap.add_argument("out")
    ap.add_argument("--regimes", default="r1_10,r0,r2,r1_5,r1_20,thin_top,thin_rand,r3")
    ap.add_argument("--budgets", default="25,50,100,200")
    ap.add_argument("--draws", type=int, default=100)
    ap.add_argument("--methods", default=",".join(METHODS))
    ap.add_argument("--folds", default="", help="optional comma list of fold names to run")
    a = ap.parse_args()
    Y, names, fam = data.load(a.bench)
    budgets = [int(x) for x in a.budgets.split(",")]
    methods = a.methods.split(",")
    out, infos, seen = [], [], set()
    log = lambda s: print(s, flush=True)
    for reg in a.regimes.split(","):
        for fname, src, te in data.folds(Y, fam, reg):
            key = frozenset(te.tolist())
            if key in seen or (a.folds and fname not in a.folds.split(",")):
                continue  # r2_9 is the same hold-out as r1_10
            seen.add(key)
            r, fi = run_fold(Y, fam, names, a.bench, fname, src, te, budgets, a.draws, methods, log)
            out.append(r); infos.append(fi)
            pd.concat(out).to_parquet(a.out)
            pd.DataFrame(infos).to_parquet(a.out.replace(".parquet", "_folds.parquet"))
    meta = pd.DataFrame({"model": np.arange(len(names)), "name": names, "family": fam, "acc": Y.mean(1), "N": Y.shape[1]})
    meta.to_parquet(a.out.replace(".parquet", "_models.parquet"))


if __name__ == "__main__":
    main()
