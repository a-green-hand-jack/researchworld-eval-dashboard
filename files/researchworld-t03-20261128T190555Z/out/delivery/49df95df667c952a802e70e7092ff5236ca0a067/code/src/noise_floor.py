"""Noise floors for E4: how much does phi*(x) itself move when the *background draw* or the *trained model* changes?

mode bg      : model fixed (the grid's model); R_b fresh backgrounds B_r (|B|=nb, drawn from the training split);
               phi*(x;B_r) for every instance of the grid cell.
mode retrain : background fixed (the grid's B); R_s retrained models (seeds 0..R_s-1; LR, which is deterministic,
               is refit on a random 80% subsample of the training split); phi*(x; B, f_s). Models whose test AUC is
               more than `--auc_tol` below seed 0's are recorded and flagged (kept out of the floor in analysis).
phi* is exact enumeration for d <= `--max_exact_d`, otherwise the mean of two independent antithetic-permutation
runs of `--perms` permutations (its SE is stored; it only inflates the floor, i.e. makes it conservative).
usage: python noise_floor.py --dataset german@12 --model gbdt --mode bg --n_inst 100 --R 20
"""
import argparse, json, os, sys, time
import numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(__file__))
from run_cell import setup, seed_of
from models import fit_model, predict_fn
from game import Game, exact_shapley
import estimators as E
from sklearn.metrics import roc_auc_score

_S = {}


def phi_star(f, x, B, d, perms, max_exact_d, key):
    g = Game(f, x, B)
    if d <= max_exact_d:
        return exact_shapley(g, max_d=max_exact_d), np.zeros(d)
    o = [E.permutation_antithetic_fast(Game(f, x, B), perms, np.random.default_rng(seed_of("nf", key, j))) for j in range(2)]
    return 0.5 * (o[0]["phi"] + o[1]["phi"]), 0.5 * np.sqrt(o[0]["se"] ** 2 + o[1]["se"] ** 2)


def work(args):
    mode, r, ix = args
    S, a = _S["S"], _S["a"]
    X, y, d = S["X"], S["y"], S["X"].shape[1]
    key = (a.dataset, a.model, mode, r, int(ix))
    if mode == "bg":
        rng = np.random.default_rng(seed_of("bgfloor", a.dataset, r))
        B = X[S["tr"]][rng.choice(len(S["tr"]), a.nb, replace=False)]
        f = S["f"]
    else:
        B = S["B"]; f = _S["models"][r]
    return phi_star(f, X[ix], B, d, a.perms, a.max_exact_d, key)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset"); ap.add_argument("--model"); ap.add_argument("--mode", choices=["bg", "retrain"])
    ap.add_argument("--n_inst", type=int, default=100); ap.add_argument("--R", type=int, default=20)
    ap.add_argument("--nb", type=int, default=50); ap.add_argument("--perms", type=int, default=1500)
    ap.add_argument("--max_exact_d", type=int, default=16); ap.add_argument("--auc_tol", type=float, default=0.01)
    ap.add_argument("--procs", type=int, default=2)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "raw_floor"))
    a = ap.parse_args()
    cell = f"{a.dataset}_{a.model}_{a.mode}"
    os.makedirs(a.out, exist_ok=True)
    fp = f"{a.out}/{cell}.npz"
    if os.path.exists(fp): print("exists", fp); return
    t0 = time.time()
    S = setup(a.dataset, a.model, 0, a.nb, a.n_inst); _S.update(S=S, a=a)
    X, y = S["X"], S["y"]
    d = X.shape[1]; aucs = []
    if a.mode == "retrain":
        rs = np.random.default_rng(seed_of("subsample", a.dataset))
        models = []
        for s in range(a.R):
            tr = S["tr"]
            if a.model == "lr":
                tr = rs.choice(tr, int(0.8 * len(tr)), replace=False)
            m = fit_model(a.model, X[tr], y[tr], S["cat"], s)
            models.append(predict_fn(m)); aucs.append(roc_auc_score(y[S["te"]], models[-1](X[S["te"]])))
        _S["models"] = models
    jobs = [(a.mode, r, ix) for ix in S["inst"] for r in range(a.R)]
    with Pool(a.procs, initializer=lambda: _S.update(S=S, a=a, models=_S.get("models"))) as p:
        res = p.map(work, jobs, chunksize=4)
    n = len(S["inst"])
    phi = np.array([r_[0] for r_ in res]).reshape(n, a.R, d)
    se = np.array([r_[1] for r_ in res]).reshape(n, a.R, d)
    np.savez(fp, phi=phi, se=se, auc=np.array(aucs), inst=S["inst"], d=d, mode=a.mode, exact=d <= a.max_exact_d,
             perms=a.perms, auc0=S["auc"])
    print(f"[{cell}] done {time.time()-t0:.0f}s n={n} R={a.R} d={d} exact={d <= a.max_exact_d}", flush=True)


if __name__ == "__main__":
    main()
