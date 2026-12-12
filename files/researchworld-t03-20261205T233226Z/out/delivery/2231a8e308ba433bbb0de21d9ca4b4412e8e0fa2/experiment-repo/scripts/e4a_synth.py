"""E4a synthetic interaction family (DESIGN.md 7.1). usage: e4a_synth.py RHO100 SEED   (e.g. 50 1)
Writes tables to $SHAPSTAB_WORK/tables (set SHAPSTAB_WORK to the synthetic work dir BEFORE running), then run_cell + score_cell."""
import os, sys, itertools, time
WORK = os.environ["SHAPSTAB_WORK"]
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src")); sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "analysis"))
import numpy as np
from shapstab import game
D, K, N = 12, 50, 200


def make_model(seed, rho):
    rng = np.random.default_rng(10_000 + seed)
    a = rng.standard_normal(D)
    pairs = list(itertools.combinations(range(D), 2)); cp = rng.standard_normal(len(pairs))
    triples = [tuple(sorted(rng.choice(D, 3, replace=False))) for _ in range(40)]; ct = rng.standard_normal(len(triples))

    def parts(X):
        A = X @ a
        I = sum(c * X[:, i] * X[:, j] for c, (i, j) in zip(cp, pairs)) + sum(c * X[:, i] * X[:, j] * X[:, k] for c, (i, j, k) in zip(ct, triples))
        return A, I
    Xn = np.random.default_rng(20_000 + seed).standard_normal((20000, D)); A0, I0 = parts(Xn)
    ma, sa, mi, si = A0.mean(), A0.std(), I0.mean(), I0.std()

    def predict(X):
        A, I = parts(X)
        return 1 / (1 + np.exp(-2.0 * (np.sqrt(1 - rho) * (A - ma) / sa + np.sqrt(rho) * (I - mi) / si)))
    return predict


def main(rho100, seed):
    rho = rho100 / 100; name, kind = "synth", f"r{rho100:03d}s{seed}"
    f = make_model(seed, rho)
    rng = np.random.default_rng(30_000 + seed)
    X = rng.standard_normal((N, D)); B = rng.standard_normal((K, D))
    pc = game.popcount(D, D); V = np.zeros((N, 1 << D)); PHI = np.zeros((N, D))
    for i in range(N):
        V[i] = game.value_table(f, X[i], B); PHI[i] = game.exact_shapley(V[i], D, pc)
    os.makedirs(f"{WORK}/tables", exist_ok=True)
    np.savez(f"{WORK}/tables/{name}_{kind}_0_{N}.npz", V=V, PHI=PHI, lo=0, hi=N, seconds=0.0)
    import run_cell, score_cell
    run_cell.main(name, kind, 100); score_cell.main(name, kind)


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]))
