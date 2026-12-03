"""E9: theory checks with the oracle predictor, large n and m so that noise floors are small.
 (a) gap vs dispersion for ln (sigma), mult (N), dir (c): matched geometry -> 0, mismatched geometry -> plateau as sigma->0 / N->infinity.
 (b) small-sigma first-order formula for the Euclidean score under logistic-normal noise: slice coverage predicted from
     y - p ~= sigma (diag p - p p^T) eps (eps ~ N(0,I)) versus the exact simulation (same x, same slices).
Usage: e9_theory.py OUT_PREFIX [R]"""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, pandas as pd
from compconf import gen, runner, evalx, scores as S

out = sys.argv[1]; R = int(sys.argv[2]) if len(sys.argv) > 2 else 20
SZ = dict(ntrain=100, ndiag=1000, ncal=5000, m=20000)
grids = {"ln": [0.02, 0.05, 0.1, 0.2, 0.4, 0.8], "mult": [20, 50, 200, 1000, 5000, 20000], "dir": [20, 50, 200, 1000, 5000, 20000]}
rows, t0 = [], time.time()
for fam, pars in grids.items():
    for K in (3, 10):
        for par in pars:
            for r in range(R):
                res = runner.run_rep(fam, K, 0.1, 50_000_000 + r, sizes=SZ, par=par, oracle=True, volume=False, foils=False)
                for d in res:
                    d.update(rep=r, par=par)
                    rows.append({k: d[k] for k in ("method", "family", "K", "par", "rep", "cov", "exc_all", "exc_min", "exc_x", "exc_ent", "exc_cls", "gap_all", "gap_min", "zero_frac") if k in d})
        print(f"{fam} K={K} done {time.time()-t0:.0f}s", flush=True)
        pd.DataFrame(rows).to_csv(out + "_gap_vs_dispersion.csv.gz", index=False)

# ---- (b) first-order formula for the Euclidean score, logistic-normal noise, K=10 and K=3
frows = []
rng = np.random.default_rng(99)
for K in (3, 10):
    pop = gen.Population(K)
    for sigma in (0.02, 0.05, 0.1, 0.2, 0.4, 0.8):
        ncal, m = 20000, 20000
        x = rng.uniform(-1, 1, (ncal + m, 3)); p = pop.centre(x)
        y = gen.sample_noise("ln", p, x, sigma, rng)
        s_exact = np.linalg.norm(y - p, axis=1)
        # first-order model: y - p = sigma (diag p - p p^T) eps
        eps = rng.normal(size=p.shape)
        r1 = sigma * (p * eps - p * (p * eps).sum(1, keepdims=True))
        s_lin = np.linalg.norm(r1, axis=1)
        q_ex = np.quantile(s_exact[:ncal], 0.9); q_li = np.quantile(s_lin[:ncal], 0.9)
        cov_ex = s_exact[ncal:] <= q_ex; cov_li = s_lin[ncal:] <= q_li
        M, fam = evalx.slice_matrix(p[:ncal], p[ncal:], x[:ncal], x[ncal:])
        ce = (M @ cov_ex.astype(float)) / M.sum(1); cl = (M @ cov_li.astype(float)) / M.sum(1)
        for j in range(len(M)):
            frows.append(dict(K=K, sigma=sigma, slice=j, family=fam[j], cov_exact=ce[j], cov_formula=cl[j]))
pd.DataFrame(frows).to_csv(out + "_formula.csv", index=False)
print("HUTIAN_WAKE: e9 done", flush=True)
