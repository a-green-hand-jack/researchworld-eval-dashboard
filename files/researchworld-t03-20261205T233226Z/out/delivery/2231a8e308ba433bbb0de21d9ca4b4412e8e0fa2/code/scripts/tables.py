"""Step 2: exact value tables and Shapley values for instances [lo, hi) of one cell.
usage: tables.py DATASET MODEL LO HI  -> $WORK/tables/DATASET_MODEL_{LO}_{HI}.npz
"""
import os, sys, pickle, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np
from shapstab import game

WORK = os.environ.get("SHAPSTAB_WORK", "/hutian/work")


def main(name, kind, lo, hi):
    P = pickle.load(open(f"{WORK}/prep/{name}.pkl", "rb"))
    d, B, m, I = P["d"], P["B"], P["models"][kind], P["inst"][kind]
    pc = game.popcount(d, d)
    V = np.zeros((hi - lo, 1 << d)); PHI = np.zeros((hi - lo, d)); t0 = time.time()
    for a, i in enumerate(range(lo, hi)):
        V[a] = game.value_table(m.predict, I["X"][i], B)
        PHI[a] = game.exact_shapley(V[a], d, pc)
        print(f"{name} {kind} inst {i} done {time.time()-t0:.0f}s", flush=True)
    os.makedirs(f"{WORK}/tables", exist_ok=True)
    np.savez(f"{WORK}/tables/{name}_{kind}_{lo}_{hi}.npz", V=V, PHI=PHI, lo=lo, hi=hi, seconds=time.time() - t0)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
