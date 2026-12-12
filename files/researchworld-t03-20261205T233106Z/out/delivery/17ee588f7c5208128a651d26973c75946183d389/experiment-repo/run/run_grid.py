"""Stage 1: repeat-run grid for one (dataset, model, explainer, protocol) cell on an instance range.
usage: run_grid.py DATASET MODEL EXPLAINER PROTOCOL R LO HI [GRID_SCALE]
Writes $SHAPREL_OUT/runs/<dataset>_<model>_<explainer>_<protocol>_<LO>-<HI>.npz
Protocol F: fixed background (setup bgF); protocol R: every run draws its own K=100 background from train."""
import sys, time, pickle, os, zlib; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent / "src"))
import numpy as np
import data, models, shapley as S
from setup_cell import *

# budgets in number of coalitions m (rows predicted = m*K + K + 1); the last entry of each grid is the shap
# library default 'auto' = min(2d+2048, 2^d-2), i.e. full enumeration for d=8 and d=10
GRIDS = {8: [8, 16, 32, 64, 128, 254], 10: [16, 32, 64, 128, 256, 512, 1022], 20: [32, 64, 128, 256, 512, 1024, 2088],
         61: [64, 128, 256, 512, 1024, 2170], 261: [256, 512, 1024, 2570]}  # column-level German (d=61), Arrhythmia (d=261)
GRIDS_R = {8: [16, 64, 254], 10: [32, 128, 1022], 20: [128, 512, 2088]}
EXPLAINERS = {
    "shap_default": lambda f, x, bg, m, rng: S.shap_lib(f, x, bg, m, int(rng.integers(2**31))),
    "shap_l1off": lambda f, x, bg, m, rng: S.shap_lib(f, x, bg, m, int(rng.integers(2**31)), l1_reg=False),
    "kernel_paired": lambda f, x, bg, m, rng: S.kernel_own(f, x, bg, m, rng, True),
    "kernel_iid": lambda f, x, bg, m, rng: S.kernel_own(f, x, bg, m, rng, False),
    "permutation": lambda f, x, bg, m, rng: S.permutation_own(f, x, bg, m, rng),
}


def run_seed(*parts):
    return np.random.default_rng(np.random.SeedSequence([BASE_SEED] + [zlib.crc32(str(p).encode()) for p in parts]))


if __name__ == "__main__":
    dn, mn, ex, proto, R, lo, hi = sys.argv[1:8]
    R, lo, hi = int(R), int(lo), int(hi)
    grid_scale = sys.argv[8] if len(sys.argv) > 8 else None
    with open(cell_path(dn, mn), "rb") as fh:
        cell = pickle.load(fh)
    rec, model = cell["rec"], cell["model"]
    d = rec["d"]
    grid = GRIDS[d]
    if proto == "R":
        grid = GRIDS_R[d]
    D = data.load(dn); Xtr, ytr, Xte, yte = split(D)
    hi = min(hi, len(rec["idx"]))
    n = hi - lo
    phis = np.zeros((n, len(grid), R, d), np.float32)
    rows = np.zeros((n, len(grid), R), np.int64)
    secs = np.zeros((n, len(grid), R), np.float32)
    t0 = time.time()
    for ii, i in enumerate(range(lo, hi)):
        x = rec["X"][i]
        for bi, m in enumerate(grid):
            for r in range(R):
                rng = run_seed(dn, mn, ex, proto, i, m, r)
                bg = rec["bgF"] if proto == "F" else make_bg(Xtr, K_BG, int(rng.integers(2**31)))
                cf = models.Counted(model)
                t = time.time()
                phi = EXPLAINERS[ex](cf, x, bg, m, rng)
                secs[ii, bi, r] = time.time() - t
                phis[ii, bi, r] = phi; rows[ii, bi, r] = cf.rows
        if ii % 10 == 0:
            print(f"inst {i} ({ii+1}/{n}) {time.time()-t0:.0f}s", flush=True)
    os.makedirs(os.path.join(OUT, "runs"), exist_ok=True)
    np.savez_compressed(os.path.join(OUT, "runs", f"{dn}_{mn}_{ex}_{proto}_{lo}-{hi}.npz"), phi=phis, rows=rows, secs=secs,
                        grid=np.array(grid), inst=np.arange(lo, hi))
    print("done", f"{time.time()-t0:.0f}s")
