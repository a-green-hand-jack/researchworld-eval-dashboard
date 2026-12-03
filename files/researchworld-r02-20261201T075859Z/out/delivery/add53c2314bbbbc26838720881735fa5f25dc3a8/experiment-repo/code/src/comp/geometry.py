"""Simplex geometry: closure, zero replacement, ILR/CLR, measures.

Conventions (fixed for the whole study):
  * simplex points y in R^D, y_i >= 0, sum y = 1;
  * Lebesgue measure `dy` = Lebesgue on the first D-1 coordinates (simplex volume 1/(D-1)!);
  * Aitchison measure `dz` = Lebesgue on ILR coordinates z in R^{D-1} (orthonormal basis).
  Change of variables:  dy = sqrt(D) * prod_i y_i dz.   (checked numerically in tests)
  Hence for a density f_L w.r.t. dy:  f_A = f_L * sqrt(D) * prod(y),  and f_L = f_A / (sqrt(D) * prod(y)).
"""
import numpy as np
from scipy.special import gammaln, softmax


def helmert_basis(D):
    """D x (D-1) orthonormal basis of the hyperplane sum=0 (Helmert contrast)."""
    V = np.zeros((D, D - 1))
    for j in range(1, D):
        V[:j, j - 1] = 1.0 / j
        V[j, j - 1] = -1.0
        V[:, j - 1] *= np.sqrt(j / (j + 1.0))
    return V


_BASIS = {}


def basis(D):
    if D not in _BASIS:
        _BASIS[D] = helmert_basis(D)
    return _BASIS[D]


def closure(y):
    return y / y.sum(-1, keepdims=True)


def replace_zeros(y, eps):
    """Additive replacement then closure. eps is data independent (fixed a priori)."""
    if eps <= 0:
        return y
    return closure(y + eps)


def clr(y):
    ly = np.log(y)
    return ly - ly.mean(-1, keepdims=True)


def ilr(y):
    return clr(y) @ basis(y.shape[-1])


def ilr_inv(z):
    D = z.shape[-1] + 1
    return softmax(z @ basis(D).T, axis=-1)


def log_jac_dy_dz(y):
    """log |dy/dz| = sum log y_i + 0.5 log D."""
    D = y.shape[-1]
    return np.log(y).sum(-1) + 0.5 * np.log(D)


def logdens_A_from_L(logf_L, y):
    # P(dy)=f_L dy = f_L |dy/dz| dz  =>  f_A = f_L |dy/dz|
    return logf_L + log_jac_dy_dz(y)


def logdens_L_from_A(logf_A, y):
    return logf_A - log_jac_dy_dz(y)


def ball_logvol(d):
    """log volume of unit ball in R^d."""
    return 0.5 * d * np.log(np.pi) - gammaln(0.5 * d + 1)


def sphere_logarea(d):
    """log surface area of unit sphere S^{d-1} in R^d."""
    return np.log(2.0) + 0.5 * d * np.log(np.pi) - gammaln(0.5 * d)


def entropy(p):
    q = np.clip(p, 1e-12, 1)
    return -(q * np.log(q)).sum(-1)
