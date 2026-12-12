"""Synthetic check of the leverage prediction for rank-r fold-in (synthetic data, not benchmark results).

Model: Z = U V^T + sigma * E, with N tasks, rank r, noise on observed cells only.
Fold-in for a held-out row: least squares on the k revealed tasks S, then predict every task.
Theory (fixed V, Gaussian noise): expected squared error on unrevealed task j, against the
noiseless truth, is sigma^2 * v_j^T (V_S^T V_S)^-1 v_j. Averaged over unrevealed tasks j.
This script compares that prediction with the simulated error for random S and for the
A-optimal and pivoted-QR selections.
"""

import sys

import numpy as np
from scipy.linalg import qr

sys.path.insert(0, "/hutian/repo/src")
from common import order_aopt  # noqa: E402


def leverage_error(V, S, sigma2):
    VS = V[S]
    M = VS.T @ VS
    Minv = np.linalg.inv(M)
    mask = np.ones(V.shape[0], bool)
    mask[S] = False
    lev = np.einsum("jr,rs,js->j", V[mask], Minv, V[mask])
    return sigma2 * lev.mean()


def simulate(N=188, r=5, k_list=(5, 8, 16, 32, 64), sigma=0.5, coherent=False, reps=5, seed=0, true_basis=False,
             sigma_train=None, sigma_test=None, n_train=300):
    # sigma_train: noise on the training rows (sets the estimated basis); sigma_test: noise on the held-out rows;
    # n_train: number of training rows (the held-out rows are the other 100)
    sigma_train = sigma if sigma_train is None else sigma_train
    sigma_test = sigma if sigma_test is None else sigma_test
    rng = np.random.default_rng(seed)
    out = []
    for rep in range(reps):
        V = rng.normal(size=(N, r))
        if coherent:
            # a few tasks dominate the loadings: high leverage concentrated on a subset
            V[: N // 10] *= 4.0
        Q, _ = np.linalg.qr(V)
        V = Q  # orthonormal columns, as a rank-r right-singular basis
        U = rng.normal(size=(n_train + 100, r))
        Z_clean = U @ V.T
        scale = np.r_[np.full(n_train, sigma_train), np.full(Z_clean.shape[0] - n_train, sigma_test)][:, None]
        Z = Z_clean + scale * rng.normal(size=Z_clean.shape)
        Vhat = np.linalg.svd(Z[:n_train], full_matrices=False)[2][:r].T  # estimated from training rows
        aopt_order = order_aopt(Z[:n_train], r=r)
        pivqr_order = qr(Vhat.T, pivoting=True)[2]
        random_order = rng.permutation(N)
        for k in k_list:
            sel = {
                "random": random_order[:k],
                "aopt": aopt_order[:k],
                "pivqr": pivqr_order[:k],
            }
            for name, S in sel.items():
                B = V if true_basis else Vhat  # true_basis: the theory's fixed-V case, without basis estimation error
                VS = B[S]
                C = np.linalg.solve(VS.T @ VS + 1e-9 * np.eye(r), VS.T @ Z[n_train:, S].T)  # r x m
                pred = (B @ C).T
                mask = np.ones(N, bool)
                mask[S] = False
                sim = np.mean((pred[:, mask] - Z_clean[n_train:][:, mask]) ** 2)
                theo = leverage_error(B, S, sigma_test ** 2)
                out.append((rep, k, name, sim, theo))
    return out


if __name__ == "__main__":
    import pandas as pd

    for true_basis in [False, True]:
        for coherent in [False, True]:
            rows = simulate(coherent=coherent, true_basis=true_basis)
            df = pd.DataFrame(rows, columns=["rep", "k", "selector", "simulated_mse", "leverage_prediction"])
            df["ratio"] = df.simulated_mse / df.leverage_prediction
            g = df.groupby(["k", "selector"])[["simulated_mse", "leverage_prediction", "ratio"]].agg(
                {"simulated_mse": "mean", "leverage_prediction": "mean", "ratio": ["median", "min", "max"]}
            ).round(4)
            print("true basis" if true_basis else "estimated basis", "coherent" if coherent else "incoherent")
            print(g)
    # Decomposition of the estimated-basis error: the basis term (training rows noisy, held-out rows clean)
    # and the fold-in noise term (training rows clean, so the estimated basis is the true one)
    for coherent in [False, True]:
        for label, (s_tr, s_te) in {"basis only": (0.5, 0.0), "fold-in noise only": (0.0, 0.5)}.items():
            rows = simulate(coherent=coherent, sigma_train=s_tr, sigma_test=s_te)
            df = pd.DataFrame(rows, columns=["rep", "k", "selector", "simulated_mse", "leverage_prediction"])
            g = df.groupby(["k", "selector"])["simulated_mse"].agg(["mean", "median"]).round(4)
            print("decomposition", label, "coherent" if coherent else "incoherent")
            print(g.unstack("selector").round(4))
    # Training-size scan of the estimated-basis error: total = fold-in noise term (sigma^2 * mean leverage on Vhat)
    # + basis term (training noise only); the basis term is the part the leverage formula does not contain
    scan = []
    for n_train in [100, 300, 1000, 3000]:
        for coherent in [False, True]:
            total = pd.DataFrame(simulate(coherent=coherent, sigma_train=0.5, sigma_test=0.5, n_train=n_train, reps=10,
                                          k_list=(8, 16, 32, 64)),
                                 columns=["rep", "k", "selector", "simulated_mse", "leverage_prediction"])
            basis = pd.DataFrame(simulate(coherent=coherent, sigma_train=0.5, sigma_test=0.0, n_train=n_train, reps=10,
                                          k_list=(8, 16, 32, 64)),
                                 columns=["rep", "k", "selector", "simulated_mse", "leverage_prediction"])
            m = total.groupby(["k", "selector"]).agg(total=("simulated_mse", "mean"), noise_term=("leverage_prediction", "mean"))
            m = m.join(basis.groupby(["k", "selector"]).agg(basis_term=("simulated_mse", "mean")))
            m["ratio"] = m.total / (m.noise_term + m.basis_term)
            m["n_train"] = n_train
            m["coherent"] = coherent
            scan.append(m.reset_index())
    print("training-size scan, estimated basis (10 reps; ratio = total / (noise_term + basis_term))")
    print(pd.concat(scan)[lambda d: d.selector != "random"].round(5).to_string(index=False))
