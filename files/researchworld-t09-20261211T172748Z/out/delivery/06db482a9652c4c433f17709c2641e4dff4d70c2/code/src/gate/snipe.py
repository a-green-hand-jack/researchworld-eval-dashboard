"""Low-order interpolation estimators (SNIPE) as linear functionals of the outcome, their exact expectation under Bernoulli(p) from the realised
degrees, and the closed-neighbourhood mass of the diffusion mechanism.
With x_j = (z_j - p) / (p (1 - p)), S_i = sum_{j in N_i + i} x_j and Q_i = sum_{j in N_i + i} x_j^2 (Cortez-Rodriguez, Eichhorn, Yu 2023, eq. 4.4):
  SNIPE(1) = (1/n) sum_i Y_i S_i;  SNIPE(2) = (1/n) sum_i Y_i [S_i + (1 - 2p)(S_i^2 - Q_i) / 2].
Under cluster designs the clusters are the units (Eichhorn et al. 2024, eq. 15): S_i sums x_C over the clusters that contain i or a neighbour of i.
No random numbers are used here."""
import numpy as np
import scipy.sparse as sp
from scipy.stats import binom

from . import mech


def weights(A, z, p):
    """w1, w2 with SNIPE(beta) = w_beta' y; A: adjacency of the observed graph (0/1)"""
    v = p * (1 - p)
    x = (z - p) / v
    S = x + A @ x
    Q = x * x + A @ (x * x)
    n = len(z)
    return S / n, (S + (1 - 2 * p) * (S * S - Q) / 2) / n


def cluster_incidence(A, labels):
    """n x K 0/1 matrix: cluster C is touched by the closed neighbourhood of unit i"""
    n, K = A.shape[0], int(labels.max()) + 1
    B = sp.csr_matrix((np.ones(n), (np.arange(n), labels)), shape=(n, K))
    M = ((A + sp.identity(n)) @ B).tocsr()
    M.data[:] = 1.0
    return M


def cluster_weights(M, labels, z, p):
    """SNIPE(1) with clusters as units; z is constant within a cluster"""
    K = M.shape[1]
    zc = np.zeros(K)
    zc[labels] = z
    return (M @ ((zc - p) / (p * (1 - p)))) / len(z)


def _part(m, s, z, f, B, dbar):
    if m == "0":
        return z
    if m == "a":
        return (1 - s) * z + s * f
    if m == "b":
        return (1 - s) * z + s * B / dbar
    if m == "c":
        return (1 - s) * z + s * mech.g_sat(f)
    if m == "d":
        return (1 - s) * z + s * mech.thr(f)
    if m == "f":
        return (1 - s) * z + 0.5 * s * f + 0.5 * s * z * f
    if m == "g":
        return (1 - s) * z + s * mech.g_conv(f)
    if m == "h":
        return (1 - s) * z + s * mech.g_sig(f)
    return None


def expected_bias(deg, dbar, cols, p, tau):
    """Exact E[SNIPE(beta)] / tau - 1, beta = 1, 2 (rows), per outcome column, under Bernoulli(p) when the estimator and the response use the same graph,
    from the realised degrees: unit i has B_i ~ Binomial(d_i, p) treated neighbours independent of its own z_i, and the unit baseline drops out
    (it is independent of z and E[S] = E[pair terms] = 0). Mechanism (e) is not a function of (z_i, B_i): NaN here (see closed_mass)."""
    v = p * (1 - p)
    ud, cnt = np.unique(deg.astype(int), return_counts=True)
    tot = np.zeros((2, len(cols)))
    for d, c in zip(ud, cnt):
        B = np.arange(d + 1)
        pm = binom.pmf(B, d, p)
        f = B / max(d, 1)
        T = (B - d * p) / v
        QN = (B * (1 - p) ** 2 + (d - B) * p ** 2) / v ** 2
        pair = (T * T - QN) / 2
        for z, pz in ((0.0, 1 - p), (1.0, p)):
            x = (z - p) / v
            S1 = x + T
            S2 = S1 + (1 - 2 * p) * (x * T + pair)
            for j, (m, s) in enumerate(cols):
                Y = _part(m, s, z, f, B, dbar)
                if Y is None:
                    continue
                tot[0, j] += c * pz * (pm * Y * S1).sum()
                tot[1, j] += c * pz * (pm * Y * S2).sum()
    out = tot / len(deg) / tau[None, :] - 1
    for j, (m, s) in enumerate(cols):
        if m == "e":
            out[:, j] = np.nan
    return out


def closed_mass(W, Aobs, kmax=30, block=400):
    """m_k = (1/n) sum_i sum_{j in N_i + i} (W^k)_ij, k = 0..kmax (W: row-normalised adjacency of the true graph, Aobs: observed adjacency)"""
    n = W.shape[0]
    M = (Aobs + sp.identity(n)).tocsc()
    mk = np.zeros(kmax + 1)
    for s0 in range(0, n, block):
        cols = np.arange(s0, min(n, s0 + block))
        rows, cb = M[:, cols].nonzero()
        E = np.zeros((n, len(cols)))
        E[cols, np.arange(len(cols))] = 1.0
        for k in range(kmax + 1):
            if k:
                E = W @ E
            mk[k] += E[rows, cb].sum()
    return mk / n


def expected_bias_e(mk, rho):
    """(e): SNIPE(1) and SNIPE(2) are linear in z within the closed neighbourhood only: E[tau_hat] = (1 - rho) sum_k rho^k m_k, tau = 1 - rho^(kmax+1)"""
    k = np.arange(len(mk))
    return (1 - rho) * (rho ** k * mk).sum() / ((1 - rho) * (rho ** k).sum()) - 1
