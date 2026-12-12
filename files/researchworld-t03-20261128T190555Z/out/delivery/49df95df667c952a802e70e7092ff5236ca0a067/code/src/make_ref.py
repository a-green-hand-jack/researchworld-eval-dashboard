"""Converged reference phi* for a cell (two independent antithetic-permutation replicates of `--perms` permutations each).

Used for XGBoost cells with d > 12: shap's TreeExplainer(model_output="probability") is NOT the exact Shapley value of the
probability game (relative L2 gap ~7% vs enumeration at d=12, see results/summary/e0_treeshap_vs_exact.csv), so it is not
used as the target there. The TreeSHAP array of the cell is kept as ref_treeshap.npz.
usage: python make_ref.py --dataset german --model gbdt --mseed 0 --perms 3000 [--tag _hi]
"""
import argparse, json, os, shutil, sys, time
import numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(__file__))
from run_cell import setup, seed_of
from game import Game
import estimators as E

_S = {}


def work(args):
    ix, P, cellkey = args
    S = _S["S"]; f, B, X = S["f"], S["B"], S["X"]
    if P == 0:   # exact enumeration
        from game import exact_shapley
        ph = exact_shapley(Game(f, X[ix], B), max_d=22)
        return ph, ph, np.zeros_like(ph)
    outs = [E.permutation_antithetic_fast(Game(f, X[ix], B), P, np.random.default_rng(seed_of("ref2", cellkey, int(ix), j)))
            for j in range(2)]
    return outs[0]["phi"], outs[1]["phi"], 0.5 * np.sqrt(outs[0]["se"] ** 2 + outs[1]["se"] ** 2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset"); ap.add_argument("--model"); ap.add_argument("--mseed", type=int, default=0)
    ap.add_argument("--n_inst", type=int, default=100); ap.add_argument("--nb", type=int, default=50)
    ap.add_argument("--perms", type=int, default=3000, help="0 = exact enumeration"); ap.add_argument("--tag", default="")
    ap.add_argument("--procs", type=int, default=2)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "raw"))
    a = ap.parse_args()
    cell = f"{a.dataset}_{a.model}_s{a.mseed}{a.tag}"; out = f"{a.out}/{cell}"
    S = setup(a.dataset, a.model, a.mseed, a.nb, a.n_inst); _S["S"] = S
    d = S["X"].shape[1]
    old = np.load(f"{out}/ref.npz", allow_pickle=True)
    if not os.path.exists(f"{out}/ref_treeshap.npz"): shutil.copy(f"{out}/ref.npz", f"{out}/ref_treeshap.npz")
    t0 = time.time()
    with Pool(a.procs, initializer=lambda: _S.update(S=S)) as p:
        res = p.map(work, [(ix, a.perms, (a.dataset, a.model, a.mseed)) for ix in S["inst"]], chunksize=2)
    pa = np.array([r[0] for r in res]); pb = np.array([r[1] for r in res]); se = np.array([r[2] for r in res])
    kind = "exact" if a.perms == 0 else "converged"
    np.savez(f"{out}/ref.npz", phi=0.5 * (pa + pb), phi_a=pa, phi_b=pb, kind=np.array([kind] * len(res)), se=se,
             fx=old["fx"], perms=a.perms)
    print(f"[{cell}] converged ref done {time.time()-t0:.0f}s perms=2x{a.perms}", flush=True)


if __name__ == "__main__":
    main()
