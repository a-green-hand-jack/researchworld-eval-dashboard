"""Main experiment runner.  Usage (from anywhere):
  python -I /work/code/run_main.py prep   --seed 0
  python -I /work/code/run_main.py ref    --seed 0
  python -I /work/code/run_main.py main   --seed 0 --n-inst 60 --runs 16
Each stage is a dynamic work queue (longest tasks first) over a process pool; outputs are one .npz per task and
skipped if present (resumable)."""
import os
for v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[v] = "1"
import sys, time, argparse, pickle, warnings
sys.path.insert(0, "/work/code")
warnings.filterwarnings("ignore")
import numpy as np
from multiprocessing import Pool
from common import *

DATASETS = ["pima", "gmsc", "acs_income", "acs_employment", "german", "arrhythmia"]
MODELS = ["lr", "rf", "xgb", "mlp"]
DS_ID = {d: i for i, d in enumerate(DATASETS)}; MK_ID = {m: i for i, m in enumerate(MODELS)}
EXPL_ID = {"ke_noreg": 0, "pe": 1, "ke_def": 2}
MULTS = [1 / 16, 1 / 4, 1, 4]                 # budget grid, in multiples of n0 = 2d + 2048 (shap KernelExplainer 'auto')
OUT = "/work/results"

def budgets(d):
    n0 = n_default(d)
    return [(m, int(round(n0 * m))) for m in MULTS if int(round(n0 * m)) >= 2 * d + 1]   # PE needs n >= 2d+1

NINST = {"arrhythmia": 40}; NINST_DEFAULT = 60
def n_inst_of(ds): return NINST.get(ds, NINST_DEFAULT)

def configs(d):
    """(explainer, multiplier, n). ke_def only at the default budget (deployed configuration)."""
    # PE at 4x n0 is only run for d > 16 (shap's PE python overhead makes it ~5 s/run at small d; see DESIGN.md)
    out = [(e, m, n) for e in ("ke_noreg", "pe") for m, n in budgets(d) if not (e == "pe" and m > 1 and d <= 16)]
    out.append(("ke_def", 1, n_default(d)))
    return out

def cell_path(ds, mk, seed): return f"{CACHE}/cell_{ds}_{mk}_s{seed}.pkl"

def seed_of(*key):
    return int(np.random.SeedSequence([int(k) for k in key]).generate_state(1)[0] % (2 ** 31 - 1))

def do_prep(args):
    ds, mk, seed, n_inst = args
    p = cell_path(ds, mk, seed)
    if os.path.exists(p): return p
    t = time.time(); P = prepare(ds, mk, seed=seed, n_inst=n_inst)
    P["train_s"] = time.time() - t
    pickle.dump(P, open(p, "wb")); return p

def load_cell(ds, mk, seed): return pickle.load(open(cell_path(ds, mk, seed), "rb"))

def ref_method(ds, mk, d):
    if d <= 10: return "enum"
    if d <= 16: return "treeshap" if mk == "rf" else "enum"
    return "treeshap" if mk == "rf" else "pe64"

def do_ref(args):
    ds, mk, seed, inst = args
    out = f"{OUT}/ref/{ds}_{mk}_s{seed}_i{inst}.npz"
    if os.path.exists(out): return out
    P = load_cell(ds, mk, seed); d = P["d"]; x = P["X"][inst]; meth = ref_method(ds, mk, d)
    f = CountingF(P["model"]); t = time.process_time()
    if meth == "enum": phi = exact_enum(f, P["bg"], x)
    elif meth == "treeshap": phi = tree_exact(P["model"], P["bg"], x[None, :])[0]
    else: phi = run_perm(f, P["bg"], x, 64 * n_default(d), seed_of(DS_ID[ds], MK_ID[mk], seed, inst, 99))
    if phi.ndim == 2: phi = phi[:, 1]
    extra = {}
    if meth == "treeshap" and d > 16 and inst < 20:      # validation of the high-budget PE reference against exact TreeSHAP
        extra["phi_pe64"] = run_perm(f, P["bg"], x, 64 * n_default(d), seed_of(DS_ID[ds], MK_ID[mk], seed, inst, 99))
    fx = float(f(x[None, :])[0]); base = float(f(P["bg"]).mean())
    os.makedirs(os.path.dirname(out), exist_ok=True)
    np.savez_compressed(out, phi=phi, method=meth, **extra, cpu=time.process_time() - t, fx=fx, base=base)
    return out

def do_main(args):
    ds, mk, seed, inst_list, R = args
    P = load_cell(ds, mk, seed); d = P["d"]
    for inst in inst_list:
        out = f"{OUT}/main/{ds}_{mk}_s{seed}_i{inst}.npz"
        if os.path.exists(out): continue
        x = P["X"][inst]; f = CountingF(P["model"]); res = {}
        for ci, (e, m, n) in enumerate(configs(d)):
            phis = np.zeros((R, d)); rows = np.zeros(R); cpu = np.zeros(R)
            for r in range(R):
                s = seed_of(DS_ID[ds], MK_ID[mk], seed, inst, EXPL_ID[e], int(np.log2(m * 16)) if m * 16 >= 1 else 0, r)
                f.rows = 0; t = time.process_time()
                if e == "pe": ph = run_perm(f, P["bg"], x, n, s)
                else: ph = run_kernel(f, P["bg"], x, n, s, False if e == "ke_noreg" else "num_features(10)")
                cpu[r] = time.process_time() - t; rows[r] = f.rows / len(P["bg"]); phis[r] = ph
            res[f"{e}|{m:g}|phi"] = phis; res[f"{e}|{m:g}|rows"] = rows; res[f"{e}|{m:g}|cpu"] = cpu
        os.makedirs(os.path.dirname(out), exist_ok=True)
        np.savez_compressed(out, **res)
    return (ds, mk, inst_list[0])

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage"); ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--n-inst", type=int, default=0); ap.add_argument("--runs", type=int, default=12)
    ap.add_argument("--workers", type=int, default=4); ap.add_argument("--chunk", type=int, default=4)
    ap.add_argument("--datasets", default=",".join(DATASETS)); ap.add_argument("--models", default=",".join(MODELS))
    a = ap.parse_args()
    dss, mks = a.datasets.split(","), a.models.split(",")
    cost = {"arrhythmia": 5, "german": 3, "acs_employment": 2, "acs_income": 1, "gmsc": 1, "pima": 1}   # rough longest-first order
    cells = sorted([(d, m) for d in dss for m in mks], key=lambda c: -cost[c[0]])
    t0 = time.time()
    ni = lambda d: a.n_inst or n_inst_of(d)
    if a.stage == "prep": tasks, fn = [(d, m, a.seed, ni(d)) for d, m in cells], do_prep
    elif a.stage == "ref":
        tasks = [(d, m, a.seed, i) for d, m in cells for i in range(ni(d))]; fn = do_ref
        tasks.sort(key=lambda t: (-(ref_method(t[0], t[1], load_cell(t[0], t[1], a.seed)["d"]) == "pe64"), -cost[t[0]]))
    elif a.stage == "main":
        tasks = [(d, m, a.seed, list(range(s, min(s + a.chunk, ni(d)))), a.runs) for d, m in cells for s in range(0, ni(d), a.chunk)]
        fn = do_main
    with Pool(a.workers) as pool:
        for k, r in enumerate(pool.imap_unordered(fn, tasks, chunksize=1)):
            if k % 20 == 0: print(f"[{a.stage}] {k+1}/{len(tasks)} {time.time()-t0:.0f}s", flush=True)
    print(f"[{a.stage}] done in {time.time()-t0:.0f}s")
