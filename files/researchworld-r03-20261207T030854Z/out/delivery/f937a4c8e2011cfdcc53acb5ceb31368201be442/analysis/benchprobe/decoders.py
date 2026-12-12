"""Shared bounded affine and independent Soft-Impute ridge-fold-in decoders."""
from dataclasses import dataclass
import numpy as np
from scipy.linalg import qr

SHRINK = (0.0, 0.02, 0.05, 0.1, 0.2, 0.4, 0.7, 1.0)
RANKS = (1, 2, 3, 5, 8, 12, 16)
SOFT = (0.0, 0.025, 0.08, 0.2)
RIDGE = (0.003, 0.012, 0.05, 0.2, 0.8)
SOFT_ITERS = 120
SOFT_TOL = 2e-5


def family_weights(families):
    groups, inv, counts = np.unique(families, return_inverse=True, return_counts=True)
    if not len(groups):
        raise ValueError('empty family-weight denominator')
    return 1. / (len(groups) * counts[inv])


def moments(x, families):
    """Available-cell means and pairwise global-mean-centered second moments.

    Each family has equal complete-history row weight prior to available-cell
    conditioning. Fewer than 3 joint observations sets off-diagonal moment to 0.
    """
    w = family_weights(families)
    mask = np.isfinite(x)
    avail = w @ mask
    if (avail <= 0).any():
        raise ValueError('cannot fit decoder: some tasks have no historic recording')
    mu = (w @ np.where(mask, x, 0.)) / avail
    dx = np.where(mask, x - mu, 0.)
    mw = w[:, None] * mask
    overlap = mask.astype(float).T @ mw
    counts = mask.astype(np.int32).T @ mask.astype(np.int32)
    c = dx.T @ (w[:, None] * dx)
    np.divide(c, overlap, out=c, where=overlap > 0)
    c[counts < 3] = 0.
    return mu, (c + c.T) * 0.5, counts


def covariance(c, shrink):
    diag = np.diag(c)
    unreg = (1. - shrink) * c + shrink * np.diag(diag)
    ev, vec = np.linalg.eigh(unreg)
    floor = max(1e-8, 1e-5 * diag.max())
    sigma = (vec * np.maximum(ev, floor)) @ vec.T
    return (sigma + sigma.T) * .5, (float(ev[0]), int((ev < floor).sum()), floor)


@dataclass(frozen=True)
class Gaussian:
    mu: np.ndarray
    cov: np.ndarray
    shrink: float

    def gain(self, subset):
        s = np.asarray(subset, dtype=int)
        return np.linalg.solve(self.cov[np.ix_(s, s)], self.cov[s, :])

    def predict(self, subset, acquired):
        s = np.asarray(subset, dtype=int)
        return (acquired - self.mu[s]) @ self.gain(s) + self.mu

    def conditional(self, subset):
        s = np.asarray(subset, dtype=int)
        h = self.cov - self.cov[:, s] @ self.gain(s)
        h[s, :] = 0.
        h[:, s] = 0.
        return (h + h.T) * .5


def softimpute(x, mu, families, rank, fraction):
    """Family-weighted Soft-Impute via SVD of the filled weighted residual.

    X centered on available-cell task means. Row scaling by sqrt(w/mean(w))
    applies family weights to observed residual squares before nuclear norm
    shrinkage. Use orthonormal surviving task loadings for QR and fold-in.
    The routine returns the final iterate, including residual diagnostics if
    the fixed (common) iteration cap is reached.
    """
    mask = np.isfinite(x)
    obs = np.where(mask, x - mu, 0.) * np.sqrt(len(x) * family_weights(families))[:, None]
    old = np.zeros_like(obs)
    base = np.sqrt(max(0., np.linalg.eigvalsh(obs.T @ obs)[-1]))
    tau = fraction * base
    scale = max(np.linalg.norm(obs), 1e-14)
    step = np.inf
    for it in range(1, SOFT_ITERS + 1):
        filled = np.where(mask, obs, old)
        # The task-by-task Gram is small on these panels. Work only on its
        # nondegenerate eigenvectors, not on the larger model-by-model Gram.
        ev, vv = np.linalg.eigh(filled.T @ filled)
        val = np.sqrt(np.maximum(ev[-rank:][::-1], 0.))
        vv = vv[:, -rank:][:, ::-1]
        keep = val > max(tau, 1e-7 * base, 1e-14)
        v = vv[:, keep]
        fac = 1. - tau / val[keep]
        updated = ((filled @ v) * fac) @ v.T
        step = np.linalg.norm(updated - old) / scale
        old = updated
        if step < SOFT_TOL or mask.all():
            break
    observed_resid = np.where(mask, obs - old, 0.)
    return v, {'iterations': it, 'completed_rank': v.shape[1], 'relative_last_step': step,
               'converged': bool(step < SOFT_TOL or mask.all()), 'weighted_observed_sse': float((observed_resid**2).sum()),
               'singular_threshold': float(tau)}


@dataclass(frozen=True)
class LowRank:
    mu: np.ndarray
    basis: np.ndarray
    ridge: float
    rank_cap: int
    fraction: float

    def gain(self, subset):
        v = self.basis[np.asarray(subset, dtype=int)]
        return v @ np.linalg.solve(v.T @ v + self.ridge * np.eye(v.shape[1]), self.basis.T)

    def predict(self, subset, acquired):
        s = np.asarray(subset, dtype=int)
        return (acquired - self.mu[s]) @ self.gain(s) + self.mu

    def probes(self, candidates, max_k):
        """Businger–Golub QR through effective candidate rank, ridge-D beyond it."""
        cand = np.asarray(candidates, dtype=int)
        v = self.basis[cand]
        p = v.shape[1]
        if p:
            sv = np.linalg.svd(v, compute_uv=False)
            eps = max(v.shape) * np.finfo(float).eps * sv[0]
            rank = int(np.sum(sv > eps))
            # Explicit column-pivoted modified Gram-Schmidt on V_C^T; 
            # reorthogonalize each residual against the chosen direction.
            # A stable canonical tie within 1e-13 (squared norm units) is specified.
            resid = v.copy()
        else:
            rank = 0
            eps = 0.
            resid = v.copy()
        remaining = np.ones(len(cand), dtype=bool)
        ans, increments = [()], []
        system = self.ridge * np.eye(p)
        for q in range(max_k):
            avail = np.flatnonzero(remaining)
            if q < rank:
                crit = np.sum(resid[avail]**2, axis=1)
            elif p:
                crit = np.sum(v[avail] * np.linalg.solve(system, v[avail].T).T, axis=1)
            else:
                crit = np.zeros(len(avail))
            best = crit.max()
            tol = 8 * np.finfo(float).eps * max(float(abs(best)), np.finfo(float).tiny)
            j = avail[np.flatnonzero(crit >= best - tol)[0]]
            inc = np.log1p(v[j] @ np.linalg.solve(system, v[j])) if p else 0.
            increments.append(float(inc))
            ans.append(ans[-1] + (int(cand[j]),))
            remaining[j] = False
            if q < rank:
                direction = resid[j] / np.linalg.norm(resid[j])
                for _ in range(2):
                    resid -= (resid @ direction)[:, None] * direction
                resid[j] = 0.
            system += np.outer(v[j], v[j])
        return ans, {'candidate_effective_rank': rank, 'rank_tol': float(eps),
                     'ridge_d_log_increments': increments}


def score_clipped(y, predicted):
    return ((np.clip(predicted, 0., 1.) - y)**2).mean(axis=1)


def loss_masks(decoder, x, trials):
    """Average losses on common score-blind subsets, using only each acquired X_S."""
    total = np.zeros(len(x))
    for s, t in trials:
        total += score_clipped(x[:, t], decoder.predict(s, x[:, s])[:, t])
    return total / len(trials)


def decomposed_mse(mu_p, s_p, mu_q, s_q, seen, targets):
    """Unclipped test risk = oracle residual + transferred intercept + slope losses."""
    s, t = np.asarray(seen, dtype=int), np.asarray(targets, dtype=int)
    p = np.linalg.solve(s_p[np.ix_(s, s)], s_p[np.ix_(s, t)]).T
    q = np.linalg.solve(s_q[np.ix_(s, s)], s_q[np.ix_(s, t)]).T
    residual = s_q[np.ix_(t, t)] - q @ s_q[np.ix_(s, t)]
    intercept = mu_q[t] - mu_p[t] - p @ (mu_q[s] - mu_p[s])
    diff = p - q
    return np.asarray([np.trace(residual), intercept @ intercept, np.trace(diff @ s_q[np.ix_(s, s)] @ diff.T)]) / len(t)
