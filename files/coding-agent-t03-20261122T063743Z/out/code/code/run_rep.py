"""H7 replication over training seeds: new split/model/background/instances (seed 1, 2), N=30, R=12,
default budget n0 only (ke_noreg, ke_def, pe).  python -I /work/code/run_rep.py [--seeds 1,2]
Re-uses prep/ref/main routines of run_main.py (same protocol), writing to /work/results/rep."""
import os
for v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[v] = "1"
import sys, time, argparse, warnings
sys.path.insert(0, "/work/code"); warnings.filterwarnings("ignore")
import numpy as np
from multiprocessing import Pool
import run_main as rm
from common import *

N_REP = 30
def rep_configs(d):
    n0 = n_default(d); return [("ke_noreg", 1, n0), ("pe", 1, n0), ("ke_def", 1, n0)]

def do_rep(args):
    ds, mk, seed, inst, R = args
    out = f"{rm.OUT}/rep/{ds}_{mk}_s{seed}_i{inst}.npz"
    if os.path.exists(out): return out
    P = rm.load_cell(ds, mk, seed); d = P["d"]; x = P["X"][inst]; f = CountingF(P["model"]); res = {}
    for e, m, n in rep_configs(d):
        phis = np.zeros((R, d)); rows = np.zeros(R)
        for r in range(R):
            s = rm.seed_of(rm.DS_ID[ds], rm.MK_ID[mk], seed, inst, rm.EXPL_ID[e], 4, r)
            f.rows = 0
            ph = run_perm(f, P["bg"], x, n, s) if e == "pe" else run_kernel(f, P["bg"], x, n, s, False if e == "ke_noreg" else "num_features(10)")
            phis[r] = ph; rows[r] = f.rows / len(P["bg"])
        res[f"{e}|{m:g}|phi"] = phis; res[f"{e}|{m:g}|rows"] = rows
    # reference (same rules as main grid)
    meth = rm.ref_method(ds, mk, d); t = f.rows
    if meth == "enum": ref = exact_enum(f, P["bg"], x)
    elif meth == "treeshap": ref = tree_exact(P["model"], P["bg"], x[None, :])[0]
    else: ref = run_perm(f, P["bg"], x, 64 * n_default(d), rm.seed_of(rm.DS_ID[ds], rm.MK_ID[mk], seed, inst, 99))
    if ref.ndim == 2: ref = ref[:, 1]
    os.makedirs(os.path.dirname(out), exist_ok=True)
    np.savez_compressed(out, ref=ref, ref_method=meth, **res)
    return out

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--seeds", default="1,2"); ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args(); seeds = [int(s) for s in a.seeds.split(",")]
    cost = {"arrhythmia": 5, "german": 3, "acs_employment": 2, "acs_income": 1, "gmsc": 1, "pima": 1}
    cells = sorted([(d, m) for d in rm.DATASETS for m in rm.MODELS], key=lambda c: -cost[c[0]])
    t0 = time.time()
    with Pool(a.workers) as pool:
        prep = [(d, m, s, N_REP) for s in seeds for d, m in cells]
        list(pool.imap_unordered(rm.do_prep, prep))
        print("prep done", time.time() - t0, flush=True)
        tasks = [(d, m, s, i, 12) for d, m in cells for s in seeds for i in range(N_REP)]
        for k, _ in enumerate(pool.imap_unordered(do_rep, tasks)):
            if k % 50 == 0: print(f"[rep] {k+1}/{len(tasks)} {time.time()-t0:.0f}s", flush=True)
    print("[rep] done", time.time() - t0)
