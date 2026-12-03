"""Shared experiment helpers: pair sets, per-pair records, noise (P0) simulations."""
from __future__ import annotations

import numpy as np

from . import attack as atk
from . import bt, data

THREADS_NOTE = "run with OMP_NUM_THREADS=1"


def full_fit(des, cnt, beta0=None):
    n = cnt.sum(1); S = cnt @ des.levels
    beta, ok = bt.fit(des, n, S, beta0)
    return beta, ok


def se_matrix(des, beta, cnt, kind="robust"):
    """SE (natural log-odds units) of every pairwise gap, matrix [K, K]; kind 'robust' = sandwich, 'model' = H^+."""
    Hp, V, _ = bt.covariances(des, beta, cnt)
    C = V if kind == "robust" else Hp
    d = np.diag(C)[: des.K]
    W = d[:, None] + d[None, :] - 2 * C[: des.K, : des.K]
    return np.sqrt(np.maximum(W, 1e-300))


wald = se_matrix  # kept for older scripts: the SE used for z is the robust one


def pair_set(order: np.ndarray, top: int, dists=(1, 2, 3), top1_challengers: int = 6, all_pairs: bool = False):
    """Pairs (i, j) with i ranked above j.  order = entity indices by descending score."""
    pairs = {}
    t = min(top, len(order))
    if all_pairs:
        for a in range(t):
            for b in range(a + 1, t):
                pairs[(a, b)] = 1
    else:
        for a in range(t):
            for d in dists:
                if a + d < t:
                    pairs[(a, a + d)] = 1
    for b in range(1, min(top1_challengers, len(order))):
        pairs[(0, b)] = 1
    return [(int(order[a]), int(order[b]), a + 1, b + 1) for (a, b) in sorted(pairs)]


def n_involving(des, cnt, i, j):
    m = (des.ca == i) | (des.cb == i) | (des.ca == j) | (des.cb == j)
    return float(cnt[m].sum())


def pair_record(des, cnt, beta, i, j, ri, rj, family, objective, frac_cap=0.5, extra=None):
    """One attack with all the quantities the analysis needs."""
    n = cnt.sum(1)
    Hp, V, _ = bt.covariances(des, beta, cnt)
    v = bt.contrast(des, i, j)
    gap = float(v @ beta); se = float(np.sqrt(v @ V @ v)); se_model = float(np.sqrt(v @ Hp @ v))
    npair = n_involving(des, cnt, i, j)
    kcap = int(np.ceil(frac_cap * npair))
    r = atk.attack(des, cnt, i, j, family, objective, kcap=kcap, beta0=beta)
    rec = dict(i=des.names[i], j=des.names[j], rank_i=ri, rank_j=rj, family=family, objective=objective,
               gap_elo=gap * bt.ELO, se_elo=se * bt.ELO, se_model_elo=se_model * bt.ELO, z=gap / se, N=float(n.sum()), n_pair=npair,
               status=r.status, k=r.k, k_greedy=r.k_greedy, kcap=kcap, n_illposed=r.n_illposed, n_refits=r.n_refits,
               phi_final=r.phi_final)
    if objective == "flip" and family != "inject":
        a = atk.amip(des, cnt, i, j, family, beta0=beta)
        if a is not None:
            rec.update(k_amip=a["k_pred"], amip_set_flips=a["set_flips"], k_se=a["k_se"])
    if extra:
        rec.update(extra)
    return rec


# ---------------------------------------------------------------------------
# P0: random perturbations of k comparisons
# ---------------------------------------------------------------------------
def random_perturb(cnt0: np.ndarray, k: int, family: str, rng) -> np.ndarray:
    """Touch k comparisons chosen uniformly from all comparisons.  family 'delete'
    removes them; 'relabel' moves each to a uniformly chosen *other* level."""
    C, L = cnt0.shape
    cells = cnt0.reshape(-1).astype(np.int64)
    take = rng.multivariate_hypergeometric(cells, k).reshape(C, L)
    cnt = cnt0 - take
    if family == "relabel":
        # moved comparisons go to a uniformly chosen other level (L is 2 or 3)
        if L == 2:
            cnt[:, 0] += take[:, 1]; cnt[:, 1] += take[:, 0]
        else:
            for l in range(3):
                o1, o2 = [m for m in range(3) if m != l]
                s1 = rng.binomial(take[:, l], 0.5)
                cnt[:, o1] += s1; cnt[:, o2] += take[:, l] - s1
    return cnt


def bootstrap_counts(cnt0: np.ndarray, rng) -> np.ndarray:
    N = int(cnt0.sum())
    return rng.multinomial(N, (cnt0 / N).reshape(-1)).reshape(cnt0.shape).astype(float)


def noise_flip_curves(des, cnt0, beta0, pairs, ks, family, draws, rng, z_crit=1.96):
    """For every k, over `draws` random perturbations, the fraction of draws in which
    'i above j' is overturned (theta_i <= theta_j) and in which 'i significantly above j' is lost.
    k = 0 with family 'bootstrap' is the multinomial bootstrap."""
    I = np.array([p[0] for p in pairs]); J = np.array([p[1] for p in pairs])
    out = []
    beta = beta0
    for k in ks:
        flips = np.zeros(len(pairs)); lostsig = np.zeros(len(pairs)); ok_n = 0
        for _ in range(draws):
            cnt = bootstrap_counts(cnt0, rng) if family == "bootstrap" else random_perturb(cnt0, int(k), family, rng)
            n = cnt.sum(1); S = cnt @ des.levels
            b, ok = bt.fit(des, n, S, beta0)
            if not ok:
                continue
            ok_n += 1
            gap = b[I] - b[J]
            _, V, _ = bt.covariances(des, b, cnt)
            if V is None:
                continue
            d = np.diag(V)
            se = np.sqrt(np.maximum(d[I] + d[J] - 2 * V[I, J], 1e-300))
            flips += gap <= 0
            lostsig += gap / se <= z_crit
        out.append(dict(k=int(k), family=family, ok_draws=ok_n, p_flip=(flips / max(ok_n, 1)), p_lostsig=(lostsig / max(ok_n, 1))))
    return out


def k_grid(N: int, frac_max: float = 0.3, n: int = 18):
    g = np.unique(np.round(np.geomspace(1, frac_max * N, n)).astype(int))
    return g


# ---------------------------------------------------------------------------
# Subsampling and the synthetic BT control
# ---------------------------------------------------------------------------
def subsample_counts(cnt0: np.ndarray, N: int, rng) -> np.ndarray:
    """Uniform subsample of N comparisons without replacement."""
    C, L = cnt0.shape
    return rng.multivariate_hypergeometric(cnt0.astype(np.int64).reshape(-1), N).reshape(C, L).astype(float)


def synth_counts(des, beta_true: np.ndarray, tie_rate: float, N: int, share: np.ndarray, rng) -> np.ndarray:
    """SYNTHETIC data.  N comparisons spread over the classes with probabilities `share`
    (the real comparison graph); outcome of each comparison: tie with probability tie_rate
    (only when the convention has ties), else win/loss from the BT model.  E[level] = sigma(gap)."""
    C = len(share)
    nc = rng.multinomial(N, share)
    p = bt.sigmoid(des.X @ beta_true)
    L = len(des.levels)
    if L == 3:
        probs = np.stack([(1 - tie_rate) * (1 - p), np.full(C, tie_rate), (1 - tie_rate) * p], 1)
    else:
        probs = np.stack([1 - p, p], 1)
    cnt = np.zeros((C, L))
    for c in range(C):
        if nc[c]:
            cnt[c] = rng.multinomial(nc[c], probs[c])
    return cnt
