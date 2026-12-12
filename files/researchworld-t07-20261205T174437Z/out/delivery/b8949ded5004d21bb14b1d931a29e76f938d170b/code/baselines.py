"""Binary response clustering and practical one-benchmark multidimensional 2PL."""
from dataclasses import dataclass

import numpy as np
from scipy.linalg import svd
from scipy.optimize import minimize
from scipy.special import expit, logit
from sklearn.cluster import KMeans
from sklearn.utils.extmath import randomized_svd

from audit import impute
from splits import equal_group_weights, seed

DIMS = (2, 5, 10, 15)
IRT_MAX_ITER = 160
IRT_PEN_THETA = 1.0
IRT_PEN_ALPHA = 1.0
IRT_PEN_INTERCEPT = 1 / 16


def cluster(features, b, s, restarts, dedup):
    """Weighted nearest-centroid members; enforce b disjoint nonempty clusters."""
    points = np.asarray(features, dtype=np.float32, order='C')
    if dedup:
        distinct, inverse, counts = np.unique(points, axis=0, return_inverse=True, return_counts=True)
    else:
        distinct, inverse, counts = points, np.arange(len(points)), np.ones(len(points), dtype=int)
    n_clusters = min(len(distinct), b)
    model = KMeans(n_clusters=n_clusters, n_init=restarts, max_iter=150, tol=1e-4,
                   algorithm='lloyd', random_state=s).fit(distinct, sample_weight=counts)
    labels = model.labels_[inverse]
    # With coincident centers or fewer than b unique feature vectors, split items
    # deterministically from a nonsingleton cluster, preferring high distortion.
    centers = list(model.cluster_centers_) + [None] * (b - n_clusters)
    observed = np.bincount(labels, minlength=b)
    d = np.einsum('ij,ij->i', points - model.cluster_centers_[labels], points - model.cluster_centers_[labels])
    repair = 0
    for c in np.flatnonzero(observed == 0):
        item = np.argmax(np.where(observed[labels] > 1, d, -np.inf))
        observed[labels[item]] -= 1
        labels[item] = c
        observed[c] = 1
        centers[c] = points[item]
        repair += 1
    order = np.lexsort((np.arange(len(labels)), d, labels))
    # Recompute the assigned centroid only after non-Lloyd empty/duplicate repair.
    if repair:
        out = []
        for c in range(b):
            members = np.flatnonzero(labels == c)
            delta = points[members] - points[members].mean(axis=0)
            out.append(members[np.argmin(np.einsum('ij,ij->i', delta, delta))])
        ids = np.array(out)
    else:
        ids = order[np.r_[0, np.cumsum(observed)[:-1]]]
    assert len(set(ids)) == b and np.array_equal(labels[ids], np.arange(b))
    return ids, observed / len(points), dict(iterations=int(model.n_iter_), inertia=float(model.inertia_),
                                           repairs=repair, clusters=b, fitted_clusters=n_clusters)


@dataclass(frozen=True)
class IRT:
    discrimination: np.ndarray
    intercept: np.ndarray
    meta: dict

    def features(self):
        return np.c_[self.discrimination, self.intercept]

    def predict(self, bits, items):
        """Only queried bits supplied; regularized Newton solves target abilities."""
        a, offset = self.discrimination[items], self.intercept[items]
        t = np.zeros((len(bits), a.shape[1]))
        pen = np.eye(a.shape[1]) * IRT_PEN_THETA
        outer_a = (a[:, :, None] * a[:, None, :]).reshape(len(a), -1)
        y = bits.astype(float)

        def obj(tt):
            eta = tt @ a.T + offset
            return (np.logaddexp(0, eta) - eta * y).sum(axis=1) + IRT_PEN_THETA / 2 * (tt**2).sum(axis=1)

        n_it = 60
        for it in range(n_it):
            p = expit(t @ a.T + offset)
            gradient = (p - y) @ a + IRT_PEN_THETA * t
            if np.abs(gradient).max() < 1e-7:
                n_it = it
                break
            H = ((p * (1 - p)) @ outer_a).reshape(len(bits), a.shape[1], a.shape[1]) + pen
            delta = np.linalg.solve(H, gradient[..., None])[..., 0]
            prev = obj(t)
            eta = np.ones((len(t), 1))
            new = t - delta
            for _ in range(30):
                bad = obj(new) > prev + 1e-12
                if not np.any(bad):
                    break
                eta[bad] /= 2
                new = t - delta * eta
            t = new
        grad_inf = float(np.abs((expit(t @ a.T + offset) - y) @ a + IRT_PEN_THETA * t).max(initial=0))
        return expit(t @ self.discrimination.T + self.intercept), dict(iterations=n_it, gradient_inf=grad_inf,
                   all_zero=int((bits.sum(axis=1) == 0).sum()), all_one=int((bits.sum(axis=1) == len(items)).sum()))


def irt_path(x, dims, s):
    """Joint L-BFGS logistic matrix factorization, fixed Gaussian penalties.

    SVD of centered source responses yields an informative identity-resolving
    initialization, not a fitted logistic item representation.
    """
    y = np.asarray(x, dtype=float, order='C')
    nr, nc = y.shape
    prior = (y.sum(axis=0) + 0.5) / (nr + 1.)
    rank = max(dims)
    if rank + 8 >= min(y.shape):
        U, S, V = svd(y - y.mean(axis=0), full_matrices=False)
        U, S, V = U[:, :rank], S[:rank], V[:rank]
    else:
        U, S, V = randomized_svd(y - y.mean(axis=0), n_components=rank, n_iter=5, random_state=s)
    T0 = U * (S**.5) * 2
    A0 = V.T * (S**.5) * 2
    offset = logit(prior)
    result = {}
    for d in dims:
        def unpack(ww):
            return ww[:nr*d].reshape(nr, d), ww[nr*d:-nc].reshape(nc, d), ww[-nc:]

        def objective(ww):
            t, a, c = unpack(ww)
            eta = t @ a.T
            eta += c
            negll = (np.log1p(np.exp(-np.abs(eta))) + np.maximum(eta, 0) - y * eta).sum()
            delta = expit(eta, out=eta)
            delta -= y
            gt = delta @ a + IRT_PEN_THETA * t
            ga = delta.T @ t + IRT_PEN_ALPHA * a
            gc = delta.sum(axis=0) + IRT_PEN_INTERCEPT * c
            negll += .5 * (IRT_PEN_THETA * np.square(t).sum() + IRT_PEN_ALPHA * np.square(a).sum()
                            + IRT_PEN_INTERCEPT * np.square(c).sum())
            return negll, np.r_[gt.ravel(), ga.ravel(), gc]

        init = np.r_[T0[:, :d].ravel(), A0[:, :d].ravel(), offset]
        # A bounded-memory optimizer is important for the 12k-item frame.
        op = minimize(objective, init, method='L-BFGS-B', jac=True,
                      options=dict(maxiter=IRT_MAX_ITER, maxcor=10, ftol=2e-8, gtol=1e-4, maxls=30))
        _, a, c = unpack(op.x)
        if not np.isfinite(op.fun) or not np.all(np.isfinite(op.x)):
            raise FloatingPointError(f'Non-finite MAP 2PL solution, d={d}: {op.message}')
        meta = dict(dim=d, iterations=int(op.nit), evals=int(op.nfev), success=bool(op.success),
                    status=int(op.status), stop=str(op.message), gradient_inf=float(np.abs(op.jac).max()),
                    objective_per_bit=float(op.fun / y.size))
        result[d] = IRT(a, c, meta)
    return result


def train_irt(x, group, inner, budgets, fit_seed):
    # First two of the prespecified three source validation folds; reduce a
    # roughly 8x fitting cost while keeping two independent source-fit designs.
    weights = equal_group_weights(group)
    panels = {d: {b: [] for b in budgets} for d in DIMS}
    half = {d: [] for d in DIMS}
    convergence = []
    for f, (tr, val) in enumerate(inner[:2]):
        irts = irt_path(x[tr], DIMS, seed(fit_seed, f, 'init'))
        y = x[val]
        truth = y.mean(axis=1)
        w = weights[val]
        sub = np.sort(np.random.default_rng(seed(fit_seed, f, 'gp_half')).choice(y.shape[1], y.shape[1]//2, replace=False))
        unseen = np.setdiff1d(np.arange(y.shape[1]), sub, assume_unique=True)
        for d, irt in irts.items():
            info = dict(stage='inner', fold=f, **irt.meta, targets=[])
            probs, meta = irt.predict(y[:, sub], sub)
            half[d].append((np.abs((probs[:, unseen] - y[:, unseen]).mean(axis=1)), w))
            info['half_target'] = meta
            for b in budgets:
                a, mass, cm = cluster(irt.features(), b, seed(fit_seed, f, d, b, 'irt_cluster'), 10, True)
                p, meta = irt.predict(y[:, a], a)
                panels[d][b].append((impute(y[:, a], p, a), y[:, a] @ mass, truth, w))
                info['targets'].append(dict(budget=b, cluster=cm, **meta))
            convergence.append(info)
    cells = {}
    for d in DIMS:
        cells[d] = {}
        for b in budgets:
            p, a, y, w = map(np.concatenate, zip(*panels[d][b]))
            w /= w.sum()
            diff = a - p
            denom = w @ (diff**2)
            cells[d][b] = dict(mse=float(w @ ((p - y)**2)), blend_cv=float(np.clip((w @ (diff * (y - p))) / denom, 0, 1))
                               if denom > 1e-15 else 0.)
    chosen = min(DIMS, key=lambda d: sum(cells[d][b]['mse'] for b in budgets))
    ve, w = map(np.concatenate, zip(*half[chosen]))
    bias = float((w @ ve) / w.sum())
    var = float(x.var(axis=0, ddof=1).mean())
    fit = irt_path(x, [chosen], seed(fit_seed, 'outer_init'))[chosen]
    convergence.append(dict(stage='outer', **fit.meta, targets=[]))
    out = {b: dict(dim=chosen, approx_irt_bias=bias, s2=var, gp_weight=bias**2 / (bias**2 + var / (4 * b))
                   if (bias or var) else 0., cv_weight=cells[chosen][b]['blend_cv'],
                   val_mse_by_dim={str(d): cells[d][b]['mse'] for d in DIMS}) for b in budgets}
    return fit, out, convergence
