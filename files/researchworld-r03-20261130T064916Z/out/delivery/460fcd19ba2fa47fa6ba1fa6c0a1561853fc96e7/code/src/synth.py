"""Synthetic factor-model matrices with known (Lambda, Psi) and theory curves."""
import numpy as np
from fa import FA


def make_params(spectrum, N, rho1, rng, psi_spread=(0.5, 1.5)):
    """Return L (N,r), psi (N,) with unit-mean-ish noise; factor i has SNR rho_i = ||l_i||^2 / mean(psi)."""
    psi = rng.uniform(*psi_spread, N); pb = psi.mean()
    if spectrum == "one":
        rho = np.array([rho1]); U = rng.normal(size=(N, 1))
    elif spectrum == "block":
        r = 4; rho = np.full(r, rho1)
        U = np.zeros((N, r)); idx = np.array_split(rng.permutation(N), r)
        for i, ix in enumerate(idx): U[ix, i] = 1.0
    elif spectrum.startswith("power"):
        a = float(spectrum[5:] or 1); r = 8
        rho = rho1 * np.arange(1, r + 1) ** (-2.0 * a); U = rng.normal(size=(N, r))
    else:
        raise ValueError(spectrum)
    U, _ = np.linalg.qr(U)
    L = U * np.sqrt(rho * pb)
    return L, psi, rho


def sample(L, psi, M, rng):
    N, r = L.shape
    return rng.normal(size=(M, r)) @ L.T + rng.normal(size=(M, N)) * np.sqrt(psi)


def bayes_err_curve(L, psi, S_list):
    """expected per-target MSE of the Bayes predictor for each S (targets = complement)."""
    N, r = L.shape
    out = []
    for S in S_list:
        P = np.linalg.inv(np.eye(r) + L[S].T @ (L[S] / psi[S][:, None]))
        T = np.setdiff1d(np.arange(N), S)
        out.append((psi[T].sum() + np.trace(L[T].T @ L[T] @ P)) / len(T))
    return np.array(out)


def effective_params(L, psi, rho, M, N_eff=None):
    """Finite-history 'effective model' of the BBP conjecture: factors with rho <= sqrt(N/M) are unrecoverable
    (their variance becomes noise); the others keep their direction with squared overlap
    a^2 = (1 - c/rho^2)/(1 + c/rho), the lost part (1-a^2) l_ij^2 becomes noise. c = N/M.
    Factors are the columns of L (orthogonal by construction)."""
    N = L.shape[0]; c = (N_eff or N) / M
    keep = []; psi_e = psi.copy(); cols = []
    for i in range(L.shape[1]):
        if rho[i] <= np.sqrt(c):
            psi_e += L[:, i] ** 2
        else:
            a2 = (1 - c / rho[i] ** 2) / (1 + c / rho[i])
            cols.append(np.sqrt(a2) * L[:, i]); psi_e += (1 - a2) * L[:, i] ** 2
    Le = np.array(cols).T if cols else np.zeros((N, 0))
    return Le, psi_e
