"""E20b (Brief rev. 9, H20f): MovieLens-25M star-level compositions (K = 5), 40 splits. Protocol: results/h20_protocol.md.
Usage: e20_real.py ML25_NPZ OUT.csv.gz [R=40] [R0=0]      (data from prepare_ml25.py)
Split of split r (seed 20_000_000 + r): fit 4000, diagnostic 2000, calibration 2000, validation 1000, test = the remaining 4176 movies."""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, pandas as pd
from sklearn.decomposition import PCA
from compconf import predictor, h19

npz, out = sys.argv[1], sys.argv[2]
R = int(sys.argv[3]) if len(sys.argv) > 3 else 40
R0 = int(sys.argv[4]) if len(sys.argv) > 4 else 0
D = np.load(npz); X = D["X"]; C = D["counts"]; Y = C / C.sum(1, keepdims=True)
n = len(X); NF, ND, NC, NV = 4000, 2000, 2000, 1000
rows, t0 = [], time.time()
for r in range(R0, R0 + R):
    rng = np.random.default_rng(20_000_000 + r)
    perm = rng.permutation(n)
    fi, di, ci, vi, ti = perm[:NF], perm[NF:NF + ND], perm[NF + ND:NF + ND + NC], perm[NF + ND + NC:NF + ND + NC + NV], perm[NF + ND + NC + NV:]
    base = perm[:NF + ND + NC]
    mu, sd = X[base].mean(0), X[base].std(0) + 1e-12
    Xs = (X - mu) / sd
    h = predictor.SoftmaxHead().fit(Xs[fi], Y[fi])
    ph = np.maximum(h.predict(Xs), 1e-12); ph /= ph.sum(1, keepdims=True)
    pca = PCA(5, random_state=0).fit(Xs[di]); Zf = pca.transform(Xs)
    seed = 198_000_000 + r
    U = np.random.default_rng(seed).normal(size=(h19.NDIR, Xs.shape[1])); U /= np.linalg.norm(U, axis=1, keepdims=True)
    ctx = dict(K=5, U=U)
    for s, ii in dict(d=di, c=ci, v=vi, t=ti).items():
        ctx["y" + s] = Y[ii]; ctx["ph" + s] = ph[ii]; ctx["X" + s] = Xs[ii]; ctx["Xg" + s] = Zf[ii]; ctx["Z" + s] = Zf[ii]; ctx["R" + s] = Xs[ii]
    meta = dict(setting="ml25", split=r, n_cal=NC, m=len(ti), n_val=NV, tv_test=float(np.median(0.5 * np.abs(Y[ti] - ph[ti]).sum(1))))
    rng1 = np.random.default_rng(seed + 1); rng_boot = np.random.default_rng(seed + 19)
    rows += h19.run_core(ctx, rng1, rng_boot, (NV,), True, 12, meta, True, test_boot=100, main_nv=NV)
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"ml25 split {r} {time.time()-t0:.0f}s", flush=True)
print("e20 real done", flush=True)
