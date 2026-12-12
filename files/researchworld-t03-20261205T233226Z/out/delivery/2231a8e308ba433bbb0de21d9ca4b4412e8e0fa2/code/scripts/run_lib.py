"""Library KernelSHAP (shap.KernelExplainer, l1_reg=False) on the mask game v(z) of each instance of a cell.
usage: run_lib.py DATASET MODEL LO HI [R] [BUDGET_INDEXES|all] [OUTDIR_NAME]
  -> $WORK/OUTDIR_NAME/DATASET_MODEL_LO_HI.npz (default OUTDIR_NAME=runs_lib); budgets not run stay NaN.
Library seeding: np.random.seed(SeedSequence([crc32(cell), instance, repeat, budget index, 77])).
German: runs_lib = R=100 at budget indexes 5,6,7 (j=-1,0,1), instances 0-99 (DESIGN 7.3); runs_lib2 = R=20 at the other budgets."""
import os, sys, glob, time, zlib
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
import shap
from run_cell import budget_grid, WORK


def load_range(name, kind, lo, hi):
    """Value tables of instances lo..hi-1 (only the shards that overlap)."""
    parts = sorted(glob.glob(f"{WORK}/tables/{name}_{kind}_*_*.npz"), key=lambda f: int(f.split("_")[-2]))
    V = []
    for f in parts:
        a, b = int(f.split("_")[-2]), int(f.split("_")[-1].split(".")[0])
        if b <= lo or a >= hi:
            continue
        z = np.load(f)
        s, e = max(lo, a) - a, min(hi, b) - a
        V.append(z["V"][s:e])
    V = np.concatenate(V)
    assert len(V) == hi - lo
    return V


def main(name, kind, lo, hi, R=20, bsel="all", outdir="runs_lib"):
    V = load_range(name, kind, lo, hi)
    d = int(np.log2(V.shape[1])); budgets = budget_grid(d); cid = zlib.crc32(f"{name}_{kind}".encode())
    bidx = list(range(len(budgets))) if bsel == "all" else [int(x) for x in bsel.split(",")]
    bits = 1 << np.arange(d)
    out = np.full((hi - lo, R, len(budgets), d), np.nan, np.float32)
    t0 = time.time()
    for a, i in enumerate(range(lo, hi)):
        v = V[a]
        f = lambda Z: v[((Z > 0.5).astype(np.int64) * bits).sum(1)]
        ex = shap.KernelExplainer(f, np.zeros((1, d)))
        for r in range(R):
            for b in bidx:
                m = budgets[b]
                np.random.seed(int(np.random.SeedSequence([cid, i, r, b, 77]).generate_state(1)[0] % (2 ** 31 - 1)))
                if m >= (1 << d) - 2 and r > 0:  # complete enumeration: deterministic, computed once
                    out[a, r, b] = out[a, 0, b]; continue
                out[a, r, b] = np.asarray(ex.shap_values(np.ones((1, d)), nsamples=int(m), l1_reg=False, silent=True)).ravel()
        print(f"{name} {kind} inst {i} {time.time()-t0:.0f}s", flush=True)
    os.makedirs(f"{WORK}/{outdir}", exist_ok=True)
    np.savez_compressed(f"{WORK}/{outdir}/{name}_{kind}_{lo}_{hi}.npz", phi=out, budgets=budgets, lo=lo, hi=hi, R=R, bidx=bidx)


if __name__ == "__main__":
    a = sys.argv
    main(a[1], a[2], int(a[3]), int(a[4]), int(a[5]) if len(a) > 5 else 20, a[6] if len(a) > 6 else "all", a[7] if len(a) > 7 else "runs_lib")
