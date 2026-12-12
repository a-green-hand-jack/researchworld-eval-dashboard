"""Run the benchpred (pinned commit) methods as published: one fit per seed (one shared coreset for all targets).
Output: results/benchpred/<bench>_<split>_n<n>.npz with est[method][seed, target] and truth, plus timings.
Mirrors main.py of benchpred (same split rule, seeds, set_random_seed); gap = abs error recomputed by us."""
import sys, os, time, argparse, warnings, signal, pickle
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")   # one BLAS thread per worker: 24 threads x many workers exhausted the job's process limit and hung the pool
sys.path.insert(0, "src"); sys.path.insert(0, os.environ.get("BP_REPO", "/hutian/repo/third_party/bp_patched"))
import numpy as np, joblib
from multiprocessing import Pool
warnings.filterwarnings("ignore")
from bpexp import data
from benchpred import all_methods
from benchpred.base import set_random_seed

ap = argparse.ArgumentParser()
ap.add_argument("--bench", required=True); ap.add_argument("--split", default="extrapolation")
ap.add_argument("--n", type=int, default=50); ap.add_argument("--runs", type=int, default=100)
ap.add_argument("--methods", default=",".join(all_methods)); ap.add_argument("--procs", type=int, default=4)
ap.add_argument("--out", default="results/benchpred")
ap.add_argument("--timeout", type=int, default=1200, help="seconds allowed to one method on one seed; a timeout is recorded as an error (NaN), not hidden")
a = ap.parse_args()
Y, models = data.load(a.bench)
Yf = Y.astype(np.float32)
methods = a.methods.split(",")

class _TO(Exception): pass
def _alarm(*_): raise _TO("timeout %ds" % a.timeout)
CK = f"{a.out}/ckpt/{a.bench}_{a.split}_n{a.n}"

def one(seed):
    f = f"{CK}/{seed}.pkl"   # per-seed checkpoint: a killed job resumes where it stopped
    if os.path.exists(f):
        return pickle.load(open(f, "rb"))
    signal.signal(signal.SIGALRM, _alarm)
    set_random_seed(seed)
    S, T = data.split(Y, a.split, seed)
    res, tim = {}, {}
    for m in methods:
        t0 = time.time(); signal.alarm(a.timeout)
        try:
            meth = all_methods[m]()
            meth.fit(source_full_scores=Yf[S], coreset_size=a.n, seed=seed)
            idx = np.asarray(meth.get_coreset())
            est = np.asarray(meth.predict(Yf[T][:, idx])).reshape(-1)
        except Exception as e:  # recorded, not hidden
            est = np.full(len(T), np.nan); idx = np.array([], int); res[m + "__error"] = repr(e)[:200]
        signal.alarm(0)
        res[m] = est; res[m + "__idx"] = idx; tim[m] = time.time() - t0
    out = (seed, S, T, res, tim)
    os.makedirs(CK, exist_ok=True); pickle.dump(out, open(f + ".tmp", "wb")); os.replace(f + ".tmp", f)
    return out

if __name__ == "__main__":
    os.makedirs(a.out, exist_ok=True)
    with Pool(a.procs) as p:
        out = sorted(p.imap_unordered(one, range(a.runs), chunksize=1), key=lambda o: o[0])
    dump = dict(bench=a.bench, split=a.split, n=a.n, models=models, seeds=[o[0] for o in out],
                S=[o[1] for o in out], T=[o[2] for o in out], res=[o[3] for o in out], time=[o[4] for o in out],
                truth=Y.mean(1))
    joblib.dump(dump, f"{a.out}/{a.bench}_{a.split}_n{a.n}.jbl")
    for m in methods:
        err = [np.abs(o[3][m] - Y.mean(1)[o[2]]).mean() for o in out]
        print(a.bench, a.split, m, "MAE(starter 'gap')=%.4f" % np.nanmean(err), "t=%.2fs" % np.mean([o[4][m] for o in out]))
