"""Step 3: R independent repeats of the simulated estimators at every budget, for every instance of a cell.
usage: run_cell.py DATASET MODEL [R]  -> $WORK/runs/DATASET_MODEL.npz
Seeds: SeedSequence([crc32(cell), instance, repeat]); the stream of a repeat is shared by 'ks' and 'ks_cl'.
"""
import os, sys, glob, time, zlib
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np
from shapstab import estimators as E

WORK = os.environ.get("SHAPSTAB_WORK", "/hutian/work")
EST = ("ks", "ks_cl", "perm")
J_RANGE = range(-6, 5)
N_ORACLE = 20000


def budget_grid(d):
    return np.array([2 * int(round((2 * d + 2048) * 2.0 ** j / 2)) for j in J_RANGE])


def load_tables(name, kind):
    parts = sorted(glob.glob(f"{WORK}/tables/{name}_{kind}_*_*.npz"), key=lambda f: int(f.split("_")[-2]))
    V, PHI, cur = [], [], 0
    for f in parts:
        z = np.load(f)
        assert int(z["lo"]) == cur, (f, cur)
        V.append(z["V"]); PHI.append(z["PHI"]); cur = int(z["hi"])
    return np.concatenate(V), np.concatenate(PHI)


def main(name, kind, R=100):
    V, PHI = load_tables(name, kind)
    n_inst, d = PHI.shape
    budgets = budget_grid(d)
    cid = zlib.crc32(f"{name}_{kind}".encode())
    B = len(budgets)
    out = {e: {k: np.full((n_inst, R, B, d), np.nan, np.float32) for k in ("phi", "h1", "h2", "se")} for e in EST}
    nn = {e: None for e in EST}
    Cks = np.zeros((n_inst, d, d)); Cperm = np.zeros((n_inst, d, d))
    t0 = time.time()
    pcum = np.cumsum(E.kernel_probs(d))
    for i in range(n_inst):
        for r in range(R):
            seed = int(np.random.SeedSequence([cid, i, r]).generate_state(1)[0] % (2 ** 31 - 1))
            res = E.run_estimators(V[i], d, budgets, seed, EST)
            for e in res:
                for k in ("phi", "h1", "h2", "se"):
                    out[e][k][i, r] = res[e][k]
                nn[e] = res[e]["n"]
        so = int(np.random.SeedSequence([cid, i, 10 ** 6]).generate_state(1)[0] % (2 ** 31 - 1))
        for tag, C in (("ks", Cks), ("perm", Cperm)):
            if tag == "ks":
                U, Z, UU = E._ks_stream(V[i], d, pcum, np.array([N_ORACLE]), so)
            else:
                U, UU = E._perm_stream(V[i], d, np.array([N_ORACLE]), so)
            m_ = U[0] / N_ORACLE
            C[i] = (UU[0] - N_ORACLE * np.outer(m_, m_)) / (N_ORACLE - 1)
        if i % 20 == 0:
            print(f"{name} {kind} inst {i}/{n_inst} {time.time()-t0:.0f}s", flush=True)
    save = dict(budgets=budgets, PHI=PHI, R=R, Cu_ks=Cks, Cu_perm=Cperm, N_ORACLE=N_ORACLE,
                dv=V[:, -1] - V[:, 0], v0=V[:, 0], seconds=time.time() - t0)
    for e in EST:
        for k in ("phi", "h1", "h2", "se"):
            save[f"{e}_{k}"] = out[e][k]
        save[f"{e}_n"] = nn[e]
    os.makedirs(f"{WORK}/runs", exist_ok=True)
    np.savez_compressed(f"{WORK}/runs/{name}_{kind}.npz", **save)
    print("done", time.time() - t0)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 100)
