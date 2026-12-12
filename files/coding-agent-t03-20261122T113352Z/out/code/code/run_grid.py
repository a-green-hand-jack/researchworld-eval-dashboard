"""Job queue for all explanation experiments.  Usage:
    python code/run_grid.py <phase> [--workers 36] [--dry]
Phases (priority order): ref, core (kern+perm sweeps), default (kauto, kauto_nol1), bg, refit.
Each job = (dataset, model, model_seed, experiment, c, instance-chunk); result -> results/runs/<exp>/<job>.npz.
Existing outputs are skipped (resumable).  Job order: longest estimated cost first (dynamic queue via imap_unordered).
"""
import os, sys, time, json, argparse
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_v] = "1"  # must precede the numpy import, else BLAS spin-wait threads burn the CPU quota
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from explain_lib import *

N_INST = {"arrhythmia": 30}   # others: 50
DEFAULT_N = 50
CHUNK = 10
R = 10
R_REFIT = 6
C_GRID = [1, 2, 4, 8, 16, 32, 64]
C_GRID_ARR = [1, 2, 4, 8]
REF_BATCHES, REF_PERMS = 5, 20  # permutation reference: 5 independent batches x 20 permutations
BG_SIZES = [10, 50, 100, 200]
DS_ID = {n: i for i, n in enumerate(DATASETS)}
MODEL_ID = {n: i for i, n in enumerate(MODELS)}
EXP_ID = {"kern": 1, "perm": 2, "kauto": 3, "kauto_nol1": 4, "bg": 5, "refit": 6, "ref": 7, "lev": 8}
CORE_MODELS = MODELS
_cache = {}


def n_inst(ds):
    return N_INST.get(ds, DEFAULT_N)


def get_art(ds, kind, ms):
    key = (ds, kind, ms)
    if key not in _cache:
        _cache.clear()
        _cache[key] = load_art(ds, kind, ms)
    return _cache[key]


def dims(ds):
    return {"german": 20, "pima": 8, "gmsc": 10, "acs_income": 10, "acs_pubcov": 19, "arrhythmia": 262}[ds]


def make_jobs(phase):
    jobs = []
    for ds in DATASETS:
        d = dims(ds)
        cgrid = C_GRID_ARR if ds == "arrhythmia" else C_GRID
        chunks = [(s, min(s + CHUNK, n_inst(ds))) for s in range(0, n_inst(ds), CHUNK)]
        for kind in MODELS:
            for ch in chunks:
                if phase == "ref":
                    jobs.append(dict(exp="ref", ds=ds, kind=kind, ms=0, c=0, ch=ch, cfg={}))
                if phase == "core":
                    for c in cgrid:
                        jobs.append(dict(exp="kern", ds=ds, kind=kind, ms=0, c=c, ch=ch, cfg=dict(B=100, mode="fixed")))
                        jobs.append(dict(exp="perm", ds=ds, kind=kind, ms=0, c=c, ch=ch, cfg=dict(B=100, mode="fixed")))
                if phase == "lev":
                    for c in cgrid:
                        jobs.append(dict(exp="lev", ds=ds, kind=kind, ms=0, c=c, ch=ch, cfg=dict(B=100, mode="fixed")))
                if phase == "default":
                    jobs.append(dict(exp="kauto", ds=ds, kind=kind, ms=0, c=0, ch=ch, cfg=dict(B=100, mode="fixed")))
                    if kind != "rf" and d > 10:
                        jobs.append(dict(exp="kauto_nol1", ds=ds, kind=kind, ms=0, c=0, ch=ch, cfg=dict(B=100, mode="fixed")))
                if phase == "bg" and ds != "arrhythmia" and kind != "rf":
                    for mode in ["fixed", "redraw"]:
                        for B in BG_SIZES:
                            if mode == "fixed" and B == 100:
                                continue  # = kern c=16
                            jobs.append(dict(exp="bg", ds=ds, kind=kind, ms=0, c=16, ch=ch, cfg=dict(B=B, mode=mode)))
                if phase == "refit" and kind != "lr" and ds != "arrhythmia":
                    for ms in [1, 2, 3]:
                        jobs.append(dict(exp="refit", ds=ds, kind=kind, ms=ms, c=16, ch=ch, cfg=dict(B=100, mode="fixed"), R=R_REFIT))
    return jobs


def job_name(j):
    cfg = j["cfg"]
    return f"{j['ds']}_{j['kind']}_s{j['ms']}_c{j['c']}_{cfg.get('mode','')}{cfg.get('B','')}_i{j['ch'][0]}-{j['ch'][1]}"


def job_path(j):
    return os.path.join(RES, "runs", j["exp"], job_name(j) + ".npz")


def est_cost(j):
    d = dims(j["ds"])
    B = j["cfg"].get("B", 100)
    ni = j["ch"][1] - j["ch"][0]
    if j["exp"] == "ref":
        base = REF_BATCHES * REF_PERMS * (2 * d + 1) * B * ni * 0.6 + (2 ** d * B * ni if d <= 10 else 0)
        return base
    M = (2 * d + 2048) if j["exp"] in ("kauto", "kauto_nol1") else budget_M(j["c"], d)
    if j["exp"] in ("kern", "kauto", "kauto_nol1", "bg", "refit"):
        M = min(M, 2 ** d - 2) if d <= 30 else M
    ni_R = j.get("R", R)
    sp = {"rf": 3.0, "lr": 1.0, "xgb": 1.0, "mlp": 1.2}[j["kind"]] * (1.8 if d > 100 else 1.0)
    return M * B * ni * ni_R * sp * (0.6 if j["exp"] == "perm" else 1.0)


def run_job(j):
    path = job_path(j)
    if os.path.exists(path):
        return path, 0.0
    t0 = time.time()
    ds, kind, ms, exp, c = j["ds"], j["kind"], j["ms"], j["exp"], j["c"]
    z, model = get_art(ds, kind, ms)
    f = CountingFn(model)
    Xte, Xtr, pool = z["Xte"], z["Xtr"], z["bgpool"]
    idx = z["inst_idx"][j["ch"][0]:j["ch"][1]]
    d = Xte.shape[1]
    B, mode = j["cfg"].get("B", 100), j["cfg"].get("mode", "fixed")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    ids = (DS_ID[ds], MODEL_ID[kind], ms, EXP_ID[exp])
    if exp == "ref":
        bg = pool[:100]
        out = dict(ref_exact=np.full((len(idx), d), np.nan), ref_tree=np.full((len(idx), d), np.nan),
                   ref_perm=np.zeros((len(idx), d)), ref_perm_batches=np.zeros((len(idx), REF_BATCHES, d)),
                   fx=np.zeros(len(idx)), base=np.zeros(len(idx)))
        for a, ii in enumerate(idx):
            x = Xte[ii]
            out["fx"][a] = f(x[None])[0]
            if d <= 10:
                out["ref_exact"][a], out["base"][a], _ = exact_enum(f, bg, x)
            if kind == "rf":
                out["ref_tree"][a] = exact_tree(model, bg, x, kind)
            for b in range(REF_BATCHES):
                out["ref_perm_batches"][a, b], base = run_perm(f, bg, x, REF_PERMS * (2 * d + 1),
                                                               seed_for(*ids, ii, 0, b))
            out["ref_perm"][a] = out["ref_perm_batches"][a].mean(0)
            if d > 10:
                out["base"][a] = base
        np.savez(path, inst=idx, rows=f.rows, secs=time.time() - t0, **out)
        return path, time.time() - t0
    if exp in ("kauto", "kauto_nol1"):
        Ms = ["auto" if exp == "kauto" else 2 * d + 2048]
        M_nom = 2 * d + 2048
    else:
        M_nom = budget_M(c, d)
    exhaustive = (exp in ("kern", "bg", "refit", "kauto", "kauto_nol1", "lev")) and d <= 30 and M_nom >= 2 ** d - 2
    Rj = 3 if exhaustive else j.get("R", R)
    phi = np.zeros((len(idx), Rj, d), dtype=np.float32)
    rows = np.zeros((len(idx), Rj), dtype=np.int64)
    secs = np.zeros((len(idx), Rj))
    for a, ii in enumerate(idx):
        x = Xte[ii]
        for r in range(Rj):
            s = seed_for(*ids, ii, c, r)
            if mode == "redraw":
                sel = np.random.RandomState(seed_for(*ids, ii, c, r, 99)).choice(len(Xtr), B, replace=False)
                bg = Xtr[sel]
            else:
                bg = pool[:B]
            f.rows = 0
            t1 = time.time()
            if exp == "perm":
                p, _ = run_perm(f, bg, x, M_nom, s)
            elif exp == "lev":
                p, _ = run_lev(f, bg, x, M_nom, s)
            elif exp == "kauto":
                p, _ = run_kernel(f, bg, x, "auto", s)
            else:
                p, _ = run_kernel(f, bg, x, M_nom, s, l1=False)
            secs[a, r] = time.time() - t1
            rows[a, r] = f.rows
            phi[a, r] = p
    np.savez(path, inst=idx, phi=phi, rows=rows, secs=secs, M_nom=M_nom, exhaustive=exhaustive)
    return path, time.time() - t0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("phase")
    ap.add_argument("--workers", type=int, default=36)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--only", default=None, help="comma-separated datasets")
    a = ap.parse_args()
    phases = ["ref", "core", "default", "bg", "refit", "lev"] if a.phase == "all" else [a.phase]
    jobs = []
    for ph in phases:
        jobs += make_jobs(ph)
    if a.only:
        jobs = [j for j in jobs if j["ds"] in a.only.split(",")]
    todo = [j for j in jobs if not os.path.exists(job_path(j))]
    todo.sort(key=lambda j: -est_cost(j))
    tot = sum(est_cost(j) for j in todo)
    print(f"{len(jobs)} jobs, {len(todo)} to do, est rows total {tot/1e9:.2f}G (~{tot/250e3/3600:.1f} CPU-h at 250k rows/s)", flush=True)
    if a.dry:
        sys.exit()
    import multiprocessing as mp
    t0 = time.time()
    with mp.get_context("fork").Pool(a.workers, maxtasksperchild=50) as pool:
        for k, (p, dt) in enumerate(pool.imap_unordered(run_job, todo, chunksize=1)):
            if k % 50 == 0:
                print(f"[{time.time()-t0:7.0f}s] {k+1}/{len(todo)} done; last {os.path.basename(p)} {dt:.0f}s", flush=True)
    print("finished", time.time() - t0, flush=True)
