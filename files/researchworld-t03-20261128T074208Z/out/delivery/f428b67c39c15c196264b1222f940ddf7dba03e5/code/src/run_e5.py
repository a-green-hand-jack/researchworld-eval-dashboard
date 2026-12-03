"""E5: trajectories of the unbiased KernelSHAP estimator for certificate calibration.
For each instance and rerun, stores after every batch t (64 paired coalitions = 128 coalitions = 128*|B| rows) the estimate and
SE of the 'all', 'A' (even batches) and 'B' (odd batches) accumulators. Certificates/stopping rules are applied offline (src/e5_analysis.py)
so every rule sees exactly the same runs.
python src/run_e5.py --dataset german --model gbdt_logit --mseed 0 --n 100 --R 20 --T 65"""
import os, sys, time, argparse, zlib
sys.path.insert(0, os.path.dirname(__file__)); os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np
from multiprocessing import Pool
import run_cell as rc, models, explainers as E
from unbiased_stream import UnbiasedStream

OUT = os.path.join(os.path.dirname(__file__), "..", "results", "e5")
_G = {}
def _work(a):
    i, R, T, batch = a; x = _G["Xi"][i]; ex = _G["ex"]
    V = np.zeros((R, T, 3, len(x)), np.float32); S = np.full_like(V, np.nan)
    for r in range(R):
        us = UnbiasedStream(ex.cf, ex.B, x, batch=batch, seed=zlib.crc32(repr(("e5", _G["mseed"], i, r)).encode()) % (2**31 - 1))
        for t in range(T):
            us.step()
            for q, w in enumerate(("all", "A", "B")):
                v, s = us.estimate(w); V[r, t, q] = v; S[r, t, q] = s
    return i, V, S

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset"); ap.add_argument("--model"); ap.add_argument("--mseed", type=int, default=0)
    ap.add_argument("--n", type=int, default=100); ap.add_argument("--R", type=int, default=20)
    ap.add_argument("--T", type=int, default=65); ap.add_argument("--batch", type=int, default=64); ap.add_argument("--procs", type=int, default=2)
    a = ap.parse_args(); t0 = time.time()
    m, B, Xi, inst, acc, names, output = rc.setup(a.dataset, a.model, a.mseed, a.n)
    fam = a.model.split("_")[0]; d = Xi.shape[1]
    ex = E.Explainers(models.predict_fn(m, output), B, m, output)
    _G.update(Xi=Xi, ex=ex, mseed=a.mseed)
    if fam == "rf" or (fam == "gbdt" and output == "logit"): ref = np.array([ex.treeshap(x)[0] for x in Xi])
    elif fam == "lr": ref = np.array([E.exact_shap_logistic_additive(m, B, x, output) for x in Xi])
    else: ref = None
    n = len(Xi); V = np.zeros((n, a.R, a.T, 3, d), np.float32); S = np.full_like(V, np.nan)
    with Pool(a.procs) as p:
        for i, v, s in p.imap_unordered(_work, [(i, a.R, a.T, a.batch) for i in range(n)]): V[i], S[i] = v, s
    os.makedirs(OUT, exist_ok=True); name = f"{a.dataset}__{a.model}__s{a.mseed}"
    np.savez_compressed(os.path.join(OUT, name + ".npz"), values=V, se=S, ref=ref if ref is not None else np.zeros((n, d)),
                        instances=inst, batch_coalitions=2 * a.batch, bg_size=len(B), acc=acc, d=d, wall_s=time.time() - t0)
    print(f"[e5 {name}] done {time.time()-t0:.0f}s", flush=True)

if __name__ == "__main__":
    main()
