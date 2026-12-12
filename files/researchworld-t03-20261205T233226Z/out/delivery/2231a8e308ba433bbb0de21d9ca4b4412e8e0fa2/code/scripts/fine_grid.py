"""Exact uniform comparator for the escalation analysis (DESIGN 7.3, RULE_CHANGES 3): the same streams (same seeds) as run_cell.py
re-evaluated at a fine budget grid, steps of 2^(1/4) from j=-6 to j=4.5 (the 11 main-grid budgets are the j = integers).
usage: fine_grid.py DATASET MODEL [NINST=100] -> $WORK/fine/DATASET_MODEL.npz
Stores only the top-1 outcome: top1[est] (instances, repeats, fine budgets) uint8 = argmax|phi_hat| equals argmax|phi*| (as metrics.claim_scores['top1'])."""
import os, sys, glob, time, zlib
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "analysis"))
import numpy as np
from shapstab import estimators as E
from metrics import topk_order

WORK = os.environ.get("SHAPSTAB_WORK", "/hutian/work")
EST = ("ks", "ks_cl", "perm")
J_FINE = np.arange(-24, 19) / 4.0     # -6 .. 4.5


def fine_budgets(d):
    return np.array([2 * int(round((2 * d + 2048) * 2.0 ** j / 2)) for j in J_FINE])


def load_first(name, kind, n):
    parts = sorted(glob.glob(f"{WORK}/tables/{name}_{kind}_*_*.npz"), key=lambda f: int(f.split("_")[-2]))
    V, PHI, cur = [], [], 0
    for f in parts:
        if cur >= n:
            break
        z = np.load(f)
        assert int(z["lo"]) == cur, (f, cur)
        V.append(z["V"]); PHI.append(z["PHI"]); cur = int(z["hi"])
    return np.concatenate(V)[:n], np.concatenate(PHI)[:n]


def main(name, kind, n_inst=100, R=100):
    V, PHI = load_first(name, kind, n_inst)
    d = PHI.shape[1]
    budgets = fine_budgets(d)
    cid = zlib.crc32(f"{name}_{kind}".encode())
    ref = np.argmax(np.abs(PHI), axis=1)   # stable argsort first element == argmax (first maximum)
    out = {e: np.zeros((n_inst, R, len(budgets)), np.uint8) for e in EST}
    t0 = time.time()
    for i in range(n_inst):
        for r in range(R):
            seed = int(np.random.SeedSequence([cid, i, r]).generate_state(1)[0] % (2 ** 31 - 1))
            res = E.run_estimators(V[i], d, budgets, seed, EST)
            for e in EST:
                phi = res[e]["phi"].astype(np.float32).astype(np.float64)   # run_cell.py stores float32; ties/near-ties at tiny budgets resolve as in the stored scores
                ok = ~np.isnan(phi).any(-1)
                top = topk_order(np.nan_to_num(phi), 1)[:, 0]
                out[e][i, r] = np.where(ok, top == ref[i], 0)
        if i % 10 == 0:
            print(f"{name} {kind} inst {i}/{n_inst} {time.time()-t0:.0f}s", flush=True)
    os.makedirs(f"{WORK}/fine", exist_ok=True)
    np.savez_compressed(f"{WORK}/fine/{name}_{kind}.npz", budgets=budgets, j=J_FINE, n_nominal=budgets, d=d, seconds=time.time() - t0,
                        **{f"top1__{e}": out[e] for e in EST})
    print("done", time.time() - t0)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 100)
