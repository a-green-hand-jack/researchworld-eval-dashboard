"""Stage 2: run R independent runs of each estimator at each budget m for every instance of every cached
(dataset, seed, model) configuration, on the tabulated value function.  Designs (coalition draws) depend only on
(dataset, estimator, m, instance index, run index): the same draws are applied to every model/seed (common random numbers).
Output: raw/{dataset}_{est}_m{m}.npz  with phi_hat[C,N,R,d] (float32), n_eval[N,R], configs."""
import argparse, os, sys, time, glob, zlib
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from shapreli.estimators import make_design, EST_NAMES
from shapreli.exact import mask_to_index

ap = argparse.ArgumentParser()
ap.add_argument("--dataset", required=True)
ap.add_argument("--est", required=True, choices=EST_NAMES)
ap.add_argument("--budgets", type=int, nargs="+", required=True)
ap.add_argument("--R", type=int, default=30)
ap.add_argument("--cache", default="cache")
ap.add_argument("--out", default="raw")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
files = sorted(glob.glob(f"{a.cache}/{a.dataset}_s*_*.npz"))
cfgs = [os.path.basename(f)[len(a.dataset) + 1:-4] for f in files]
for c, f in enumerate(files):  # fill one preallocated array: np.stack of a list would hold two copies (German: 8 x 40 x 2^20 float64)
    T = np.load(f)["T"]
    if c == 0:
        Ts = np.empty((len(files),) + T.shape, T.dtype)
    Ts[c] = T
    del T
C, N, K = Ts.shape
d = int(np.log2(K))
dsid = zlib.crc32(a.dataset.encode()) % 100000
eid = EST_NAMES.index(a.est)
for m in a.budgets:
    out = f"{a.out}/{a.dataset}_{a.est}_m{m}.npz"
    if os.path.exists(out) or m >= 2 ** d - 2:
        continue
    t0 = time.time()
    ph = np.zeros((C, N, a.R, d), np.float32)
    used = np.zeros((N, a.R), np.int32)
    for i in range(N):
        v0 = Ts[:, i, 0]
        vN = Ts[:, i, -1]
        for r in range(a.R):
            des = make_design(a.est, d, m, np.random.default_rng([dsid, eid, m, i, r]))
            idx = mask_to_index(des.masks)
            used[i, r] = des.n_eval
            Y = Ts[:, i, :][:, idx]
            for c in range(C):
                ph[c, i, r] = des.estimate(Y[c], v0[c], vN[c])
    np.savez_compressed(out, phi_hat=ph, n_eval=used, configs=np.array(cfgs))
    print(f"{a.dataset} {a.est} m={m} done in {time.time()-t0:.0f}s, mean n_eval {used.mean():.1f}", flush=True)
