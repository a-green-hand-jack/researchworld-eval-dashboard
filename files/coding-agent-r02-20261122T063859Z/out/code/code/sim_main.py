"""Synthetic grid for split-conformal regions on the simplex.  See DESIGN.md for the pre-registered design.

python -I sim_main.py --out results/sim --reps 50 --worlds 8 [--smoke] [--workers 38]
Each task = (cell, world); it runs `reps` independent (train, aux, cal, test) draws in that world.
"""
import argparse, itertools, os, time, csv, sys
import numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cp_lib as C

ALPHA = 0.1
N_TRAIN, N_AUX, N_TEST = 1000, 500, 2000
NOISE_LEVELS = [("Dir", 15), ("Dir", 60), ("DirHet", 15), ("DirHet", 60), ("LN", 0.8), ("LN", 0.3), ("Mult", 15), ("Mult", 60)]
PREDICTORS = ["oracle", "slin", "slin_mis"]
N_CALS = [50, 200, 1000]
KS = [3, 8]
MASTER = 20261122


def cells():
    out = []
    for K, (noise, lvl), pred, ncal in itertools.product(KS, NOISE_LEVELS, PREDICTORS, N_CALS):
        out.append(dict(K=K, noise=noise, level=lvl, pred=pred, ncal=ncal))
    for i, c in enumerate(out):
        c["cell_id"] = i
    return out


def run_task(args):
    cell, widx, reps = args
    K = cell["K"]; gamma = 1.0 if cell["pred"] == "slin_mis" else 0.0
    wrng = np.random.default_rng(np.random.SeedSequence([MASTER, 1, K, int(gamma), widx]))
    world = C.make_world(wrng, K, gamma=gamma)
    ref = None
    if K == 3:
        rr = np.random.default_rng(np.random.SeedSequence([MASTER, 2, cell["cell_id"], widx]))
        ref = {}
        for a in (1.0, 0.5):
            G = rr.gamma(a, size=(10000, K)); ref[a] = G / G.sum(1, keepdims=True)
    rows = []
    for r in range(reps):
        rng = np.random.default_rng(np.random.SeedSequence([MASTER, 3, cell["cell_id"], widx, r]))
        n = N_TRAIN + N_AUX + cell["ncal"] + N_TEST
        X = rng.standard_normal((n, world["p"]))
        Y = C.sample_y(rng, world, X, cell["noise"], cell["level"])
        i1, i2, i3 = N_TRAIN, N_TRAIN + N_AUX, N_TRAIN + N_AUX + cell["ncal"]
        sl = dict(tr=slice(0, i1), aux=slice(i1, i2), cal=slice(i2, i3), te=slice(i3, n))
        if cell["pred"] == "oracle":
            P = C.central(world, X)
        else:
            f = C.fit_softmax_linear(X[sl["tr"]], Y[sl["tr"]]); P = f(X)
        methods = C.default_methods()
        for m in methods:
            if m.needs_aux:
                m.fit_aux(Y[sl["aux"]], P[sl["aux"]], X[sl["aux"]])
        res = C.evaluate_methods(methods, Y[sl["cal"]], P[sl["cal"]], X[sl["cal"]], Y[sl["te"]], P[sl["te"]], X[sl["te"]],
                                 ALPHA, rng, ref=ref, slice2=X[sl["te"]][:, 0])
        for mname, d in res.items():
            row = dict(cell_id=cell["cell_id"], K=K, noise=cell["noise"], level=cell["level"], pred=cell["pred"],
                       ncal=cell["ncal"], world=widx, rep=r, method=mname, cov=d["cov"], cov_rand=d["cov_rand"],
                       q=d["q"], mms=d["mms"], vol_1=d.get("vol_1.0", np.nan), vol_0p5=d.get("vol_0.5", np.nan))
            for b, v in enumerate(d["bins"]):
                row[f"bin{b}"] = v
            for b, v in enumerate(d["bins2"]):
                row[f"xbin{b}"] = v
            rows.append(row)
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/sim"); ap.add_argument("--reps", type=int, default=16)
    ap.add_argument("--worlds", type=int, default=10); ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--smoke", action="store_true"); ap.add_argument("--cells", default=None, help="comma list of cell_ids")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    cl = cells()
    if a.cells:
        keep = set(int(x) for x in a.cells.split(",")); cl = [c for c in cl if c["cell_id"] in keep]
    tasks = [(c, w, a.reps) for c in cl for w in range(a.worlds)]
    tasks.sort(key=lambda t: -(t[0]["K"] == 3) * 10 - t[0]["ncal"])   # longest first: K=3 (volumes) before K=8
    print(f"{len(cl)} cells x {a.worlds} worlds x {a.reps} reps = {len(tasks)} tasks", flush=True)
    t0 = time.time(); nrows = 0; fh = None
    with Pool(a.workers) as pool:
        for i, rows in enumerate(pool.imap_unordered(run_task, tasks, chunksize=1)):
            if fh is None:   # stream rows to disk so that a crash does not lose finished tasks
                fh = open(os.path.join(a.out, "sim_results.csv"), "w", newline="")
                wr = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); wr.writeheader()
            wr.writerows(rows); fh.flush(); nrows += len(rows)
            if i % 20 == 0:
                print(f"{i+1}/{len(tasks)} tasks, {time.time()-t0:.0f}s", flush=True)
    fh.close()
    print("done", nrows, "rows", f"{time.time()-t0:.0f}s")
