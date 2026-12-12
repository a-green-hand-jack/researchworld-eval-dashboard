"""Numba kernels: cross-fitted 1-D recalibration h(f) of the score, isotonic or binned.

For each grid value t the kernel computes sufficient statistics of
  psi_i = 1{Y_i <= t}            (is_mean=False)   or  psi_i = Y_i  (is_mean=True),
  a_i   = g_{-k(i)}(x_i; t)       cross-fitted estimate of E[psi | x] (fold k(i) held out),
  b_i   = 1{f_i <= t}             (is_mean=False)   or  b_i = f_i  (is_mean=True),
on the labelled set L, and of  abar_j = (1/K) sum_k g_{-k}(x_j; t), b_j  on the unlabelled set U.
x is the score f (isotonic) or a bin index of f (binned).
"""
import numpy as np
from numba import njit


@njit(cache=True)
def _pava(m, w, ng):
    val = np.empty(ng)
    wt = np.empty(ng)
    cnt = np.empty(ng, np.int64)
    k = 0
    for i in range(ng):
        val[k] = m[i]
        wt[k] = w[i]
        cnt[k] = 1
        k += 1
        while k > 1 and val[k - 2] > val[k - 1]:
            tw = wt[k - 2] + wt[k - 1]
            val[k - 2] = (val[k - 2] * wt[k - 2] + val[k - 1] * wt[k - 1]) / tw
            wt[k - 2] = tw
            cnt[k - 2] += cnt[k - 1]
            k -= 1
    out = np.empty(ng)
    idx = 0
    for b in range(k):
        for _ in range(cnt[b]):
            out[idx] = val[b]
            idx += 1
    return out


@njit(cache=True)
def _interp_sorted(x, gx, fit, ng, j):
    # x ascending across calls; j is a persistent left pointer
    if ng == 1 or x <= gx[0]:
        return fit[0], j
    if x >= gx[ng - 1]:
        return fit[ng - 1], j
    while j < ng - 2 and gx[j + 1] <= x:
        j += 1
    while j > 0 and gx[j] > x:
        j -= 1
    d = gx[j + 1] - gx[j]
    return fit[j] + (fit[j + 1] - fit[j]) * (x - gx[j]) / d, j


@njit(cache=True)
def cross_stats(xL, fL, YL, xU, fU, fold, K, grid, iso, is_mean, dirn):
    """L and U must already be sorted ascending by x. dirn=+1/-1: monotone direction of the isotonic fit (ignored for bins).
    Returns per-grid sufficient statistics."""
    n = xL.shape[0]
    N = xU.shape[0]
    G = grid.shape[0]
    ML = np.zeros((G, 3))
    SL = np.zeros((G, 3, 3))
    MU = np.zeros((G, 2))
    SU = np.zeros((G, 2, 2))
    gx = np.empty(n)
    gs = np.empty(n)
    gw = np.empty(n)
    mm = np.empty(n)
    psi = np.empty(n)
    a = np.empty(n)
    b = np.empty(n)
    abar = np.empty(N)
    bU = np.empty(N)
    for gi in range(G):
        t = grid[gi]
        for i in range(n):
            if is_mean:
                psi[i] = YL[i]
                b[i] = fL[i]
            else:
                psi[i] = 1.0 if YL[i] <= t else 0.0
                b[i] = 1.0 if fL[i] <= t else 0.0
        for j in range(N):
            abar[j] = 0.0
            bU[j] = fU[j] if is_mean else (1.0 if fU[j] <= t else 0.0)
        for k in range(K):
            ng = 0
            for i in range(n):
                if fold[i] == k:
                    continue
                if ng > 0 and xL[i] == gx[ng - 1]:
                    gs[ng - 1] += psi[i]
                    gw[ng - 1] += 1.0
                else:
                    gx[ng] = xL[i]
                    gs[ng] = psi[i]
                    gw[ng] = 1.0
                    ng += 1
            for g in range(ng):
                mm[g] = gs[g] / gw[g]
            if iso:
                if dirn > 0:
                    fit = _pava(mm[:ng].copy(), gw[:ng].copy(), ng)
                else:  # nonincreasing fit
                    fit = -_pava(-mm[:ng], gw[:ng].copy(), ng)
            else:
                fit = mm[:ng].copy()
            j = 0
            for i in range(n):
                if fold[i] == k:
                    v, j = _interp_sorted(xL[i], gx, fit, ng, j)
                    a[i] = v
            j = 0
            for u in range(N):
                v, j = _interp_sorted(xU[u], gx, fit, ng, j)
                abar[u] += v / K
        # L stats
        m0 = 0.0
        m1 = 0.0
        m2 = 0.0
        for i in range(n):
            m0 += psi[i]
            m1 += a[i]
            m2 += b[i]
        m0 /= n
        m1 /= n
        m2 /= n
        ML[gi, 0] = m0
        ML[gi, 1] = m1
        ML[gi, 2] = m2
        for i in range(n):
            d0 = psi[i] - m0
            d1 = a[i] - m1
            d2 = b[i] - m2
            SL[gi, 0, 0] += d0 * d0
            SL[gi, 0, 1] += d0 * d1
            SL[gi, 0, 2] += d0 * d2
            SL[gi, 1, 1] += d1 * d1
            SL[gi, 1, 2] += d1 * d2
            SL[gi, 2, 2] += d2 * d2
        for p in range(3):
            for q in range(p, 3):
                SL[gi, p, q] /= (n - 1)
                SL[gi, q, p] = SL[gi, p, q]
        u0 = 0.0
        u1 = 0.0
        for j in range(N):
            u0 += abar[j]
            u1 += bU[j]
        u0 /= N
        u1 /= N
        MU[gi, 0] = u0
        MU[gi, 1] = u1
        for j in range(N):
            d0 = abar[j] - u0
            d1 = bU[j] - u1
            SU[gi, 0, 0] += d0 * d0
            SU[gi, 0, 1] += d0 * d1
            SU[gi, 1, 1] += d1 * d1
        for p in range(2):
            for q in range(p, 2):
                SU[gi, p, q] /= (N - 1)
                SU[gi, q, p] = SU[gi, p, q]
    return ML, SL, MU, SU
