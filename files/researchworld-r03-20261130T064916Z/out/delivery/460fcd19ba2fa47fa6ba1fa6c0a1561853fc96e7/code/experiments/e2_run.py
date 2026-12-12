"""E2 (setting B): the sparse MTEB matrix with the availability constraint.  History rows keep their missing cells (FA by EM).
Each test model can only be asked for benchmarks it has a score for (its observed set O_m); S is chosen inside O_m, targets = O_m minus S.
usage: python3 experiments/e2_run.py <first_split> <last_split> <out.parquet>"""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np, pandas as pd
from blocks import get_sparse
from infer import Preproc, FAInfer, MeanBaseline, Ridge, KNN
import bsel

s0, s1, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
B = get_sparse(); Braw, cost, cover = B["X"], B["cost"], B["cover"]
M, N = Braw.shape
kgrid = [1, 2, 3, 5, 8, 12, 20]
selectors = ["random", "covered", "aopt_comp", "aopt_avail", "greedy_ridge", "kmedoids"]
rows, cal, infos = [], [], []
for sid in range(s0, s1):
    t0 = time.time()
    rng = np.random.default_rng(1000 + sid)
    p = rng.permutation(M); nt = int(round(0.2 * M)); te, hi = p[:nt], p[nt:]
    pre = Preproc("none").fit(Braw[hi]); Xh = pre.forward(Braw[hi]); Xt = pre.forward(Braw[te])
    fi = FAInfer(seed=1000 + sid).prepare(Xh); fa = fi.fa
    # fill history cells with the FA conditional mean given the row's own observed cells (history-only)
    Xf = Xh.copy()
    for i in range(len(Xh)):
        o = np.where(~np.isnan(Xh[i]))[0]
        if len(o) < N: Xf[i] = np.where(np.isnan(Xh[i]), fa.predict(Xh[i, o][None], list(o))[0], Xh[i])
    meth = dict(mean=MeanBaseline().prepare(Xh), ridge=Ridge().prepare(Xh, Xf), knn=KNN().prepare(Xh, Xf), fa=fi)
    ctx0 = dict(Xh=Xf, fa=fa, cover=cover, cost=cost, raw_var=np.nanvar(Braw[hi], 0), Xtest=None)
    for ti, mi in enumerate(te):
        Om = np.where(~np.isnan(Xt[ti]))[0]
        if len(Om) < 4: continue
        for k in kgrid:
            if 2 * k > len(Om): continue
            T = None
            for sname in selectors:
                ctx = dict(ctx0, cand=Om, targets=Om, rng=np.random.default_rng((sid * 7919 + int(mi) * 104729 + k) % 2**32))
                if sname == "random":
                    draws = [list(rng.choice(Om, k, replace=False)) for _ in range(20)]
                elif sname == "aopt_avail": draws = [list(bsel.greedy_aopt_sel(ctx, k, "group"))]
                else: draws = [list(bsel.SELECTORS[sname](ctx, k))]
                for mname, m in meth.items():
                    errs, errr, errm, cov, zz = [], [], [], [], []
                    for S in draws:
                        Tt = np.setdiff1d(Om, S)
                        P = m.predict(Xt[ti, S][None], S)[0]
                        e = P[Tt] - Xt[ti, Tt]
                        errs.append((e ** 2).mean()); errr.append(((e * pre.raw_s[Tt]) ** 2).mean()); errm.append(np.abs(e).mean())
                        if mname == "fa" and sname != "random":
                            v = fa.predict(Xt[ti, S][None], S, return_var=True)[1]; z = np.abs(e) / np.sqrt(v[Tt]); cov.append((z <= 1.645).mean())
                    rows.append((sid, sname, mname, k, int(mi), len(Om), np.mean(errs), np.mean(errr), np.mean(errm), np.mean(cov) if cov else np.nan))
    infos.append(dict(split=sid, r_fa=fi.r_, time=time.time() - t0, n_test=len(te)))
    print("split", sid, infos[-1], flush=True)
    pd.DataFrame(rows, columns=["split", "selector", "method", "k", "model", "n_obs", "mse", "mse_raw", "mae", "cov90"]).to_parquet(out)
    pd.DataFrame(infos).to_csv(out.replace(".parquet", "_info.csv"), index=False)
print("done")
