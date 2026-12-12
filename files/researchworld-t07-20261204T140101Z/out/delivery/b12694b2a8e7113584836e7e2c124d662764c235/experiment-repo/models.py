"""Source-trained binary 2PL, anchors, and source-score regression."""
from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logit
from sklearn.cluster import KMeans
from sklearn.utils.extmath import randomized_svd
import torch


def single_thread():
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)


@dataclass
class ItemModel:
    slope: np.ndarray  # items × dimensions in unit source-covariance ability coordinates
    intercept: np.ndarray

    def features(self):
        return np.column_stack([self.slope, self.intercept])

    def probabilities(self, ability, items=None):
        a, d = (self.slope, self.intercept) if items is None else (self.slope[items], self.intercept[items])
        return expit(ability @ a.T + d)

    def totals(self, ability, batch=512):
        # Bound peak allocation if many draw-specific ability vectors are evaluated.
        return np.concatenate([self.probabilities(ability[i:i+batch]).sum(axis=1)
                               for i in range(0, len(ability), batch)])


def fit_irt(source, dim, seed, *, steps=240):
    """Joint Gaussian-penalized log likelihood via analytic gradient and L-BFGS.

    Dimensional coordinates are mapped into a centered, approximately whitened
    source ability scale before selection/fitting new abilities; logits are preserved.
    """
    m, n = source.shape
    target = torch.from_numpy(np.ascontiguousarray(source, dtype=np.float32))
    d0 = logit((source.sum(axis=0) + 0.5) / (m + 1.0))
    row = logit((source.sum(axis=1) + 0.5) / (n + 1.0))
    row -= row.mean()
    a0 = np.zeros((n, dim), dtype=np.float32)
    t0 = np.zeros((m, dim), dtype=np.float32)
    a0[:, 0] = .7
    t0[:, 0] = row
    if dim > 1:
        residual = source - expit(d0 + row[:, None])
        u, s, vt = randomized_svd(residual.astype(np.float32), n_components=dim-1, n_iter=4,
                                 random_state=seed)
        a0[:, 1:] = vt.T * np.sqrt(s)
        t0[:, 1:] = u * np.sqrt(s)
    raw0 = np.r_[d0, a0.ravel(), t0.ravel()]
    # Relative row-vs-column penalty compensates for different records per parameter.
    pa, pt, pd = 2., 2. * n / m, .5

    @torch.no_grad()
    def fun(x):
        v = torch.from_numpy(x.astype(np.float32))
        d = v[:n]
        a = v[n:n+n*dim].reshape(n, dim)
        t = v[n+n*dim:].reshape(m, dim)
        z = torch.addmm(d, t, a.T)
        loss = torch.nn.functional.binary_cross_entropy_with_logits(z, target, reduction='sum')
        loss = (loss.double() + (pa * a.square().sum() + pt * t.square().sum() + pd * d.square().sum()) / 2)
        p = z.sigmoid_().sub_(target)
        grad = torch.cat([p.sum(dim=0) + pd*d, (p.T @ t + pa*a).flatten(), (p @ a + pt*t).flatten()])
        # Normalize for comparable stopping across panels without moving the optimum.
        return float(loss) / (m*n), grad.numpy().astype(np.float64) / (m*n)

    opt = minimize(fun, raw0.astype(np.float64), method='L-BFGS-B', jac=True,
                   options=dict(maxiter=steps, ftol=2e-7, gtol=1e-7, maxls=30, maxcor=12))
    if not np.isfinite(opt.fun) or not np.all(np.isfinite(opt.x)):
        raise RuntimeError(f'invalid IRT fit: {opt.message}')
    d = opt.x[:n].copy()
    a = opt.x[n:n+n*dim].reshape(n, dim)
    t = opt.x[n+n*dim:].reshape(m, dim)
    center = t.mean(axis=0)
    eig, q = np.linalg.eigh(np.atleast_2d(np.cov(t, rowvar=False)))
    transform = (q * np.sqrt(np.maximum(eig, 1.e-3))) @ q.T
    model = ItemModel(a @ transform, d + a @ center)
    diag = dict(dim=dim, iterations=int(opt.nit), function_calls=int(opt.nfev), converged=bool(opt.success),
                message=str(opt.message), loss=float(opt.fun), gradient_inf=float(np.max(np.abs(opt.jac))),
                ability_eigenvalues=eig.tolist())
    return model, diag


def target_ability(model, items, answers, penalty):
    """Independent damped Newton MAP for each target using only indexed answers."""
    y = np.asarray(answers, dtype=np.float64)
    a, d = model.slope[items], model.intercept[items]
    dim = a.shape[1]
    t = np.zeros((len(y), dim))
    eye = penalty * np.eye(dim)
    aa = (a[:, :, None] * a[:, None, :]).reshape(len(items), dim*dim)

    def loss(z, theta):
        return (np.logaddexp(0., z) - y*z).sum(axis=1) + penalty * np.sum(theta**2, axis=1) / 2

    for _ in range(40):
        z = t @ a.T + d
        p = expit(z)
        gradient = (p-y) @ a + penalty*t
        if np.max(np.abs(gradient)) < 2.e-8:
            return t
        h = ((p*(1-p)) @ aa).reshape(len(y), dim, dim) + eye
        step = np.linalg.solve(h, gradient[..., None])[..., 0]
        shrink = np.ones(len(t))
        base = loss(z, t)
        for _ in range(25):
            next_t = t - shrink[:, None]*step
            ok = loss(next_t @ a.T + d, next_t) <= base + 1.e-12
            if ok.all():
                break
            shrink[~ok] *= .5
        else:
            raise RuntimeError('target ability line search failed')
        t = next_t
    grad = (expit(t @ a.T + d)-y) @ a + penalty*t
    raise RuntimeError(f'target ability failed tolerance: {np.max(np.abs(grad))}')


def pirt(model, items, answers, penalty):
    t = target_ability(model, items, answers, penalty)
    # Sum the missing probabilities and count each actual answer exactly once.
    q = model.probabilities(t, items)
    return (model.totals(t) - q.sum(axis=1) + answers.sum(axis=1)) / len(model.intercept)


def anchors(features, budget, seed):
    """Nearest member of each K-means cluster; preserve budget in degenerate cases."""
    x = np.ascontiguousarray(features, dtype=np.float32)
    # Identical observations are represented once in clustering with multiplicities.
    unique, first, inv, freq = np.unique(x, axis=0, return_index=True, return_inverse=True, return_counts=True)
    k = min(len(unique), budget)
    if k == len(unique):
        items = first.copy()
        labels = inv.copy()
    else:
        km = KMeans(n_clusters=k, n_init=5, max_iter=150, tol=1.e-4, algorithm='lloyd', random_state=seed)
        km.fit(unique, sample_weight=freq.astype(np.float32))
        ul = km.labels_
        items_list = []
        relabel = np.full(k, -1)
        for h in range(k):
            in_h = np.flatnonzero(ul == h)
            if len(in_h):
                dist = ((unique[in_h] - km.cluster_centers_[h])**2).sum(axis=1)
                best = np.lexsort((first[in_h], dist))[0]
                relabel[h] = len(items_list)
                items_list.append(first[in_h[best]])
        items = np.array(items_list, dtype=int)
        labels = relabel[ul[inv]]
    needed = budget - len(items)
    if needed:
        # Split off certainty representatives from existing clusters; each gets 1/N.
        # Items with identical representations may have distinct target responses.
        new = np.setdiff1d(np.arange(len(x)), items)[:needed]
        labels[new] = np.arange(len(items), budget)
        items = np.r_[items, new]
    w = np.bincount(labels, minlength=budget) / len(x)
    assert len(np.unique(items)) == budget and np.all(w > 0) and np.isclose(w.sum(), 1.)
    return items, w, needed


def ridge_fit(source, items, levels):
    """Ridge with unpenalized intercept, penalty alpha in residual sum of squares."""
    x = source[:, items].astype(np.float64)
    xm = x.mean(axis=0)
    y = source.mean(axis=1)
    x -= xm
    eig, q = np.linalg.eigh(x.T @ x)
    rhs = q.T @ (x.T @ (y-y.mean()))
    w = q @ (rhs[:, None] / (np.maximum(0, eig[:, None]) + np.atleast_1d(levels)[None, :]))
    return y.mean() - xm @ w, w


def forward_items(source, budget):
    """Source-only forward score selection by orthogonalized partial correlation.

    Modified Gram-Schmidt projects centered binary features and centered score off
    the most informative remaining unit direction. Exact ties go by column index.
    """
    x = np.asfortranarray(source, dtype=np.float32)
    x -= x.mean(axis=0)
    y = source.mean(axis=1).astype(np.float32)
    y -= y.mean()
    chosen = np.zeros(x.shape[1], dtype=bool)
    out = []
    for _ in range(budget):
        norms2 = np.einsum('ij,ij->j', x, x)
        corr = x.T @ y
        score = np.divide(corr**2, norms2, out=np.zeros_like(corr), where=norms2 > 1e-8)
        score[chosen] = -1
        i = np.argmax(score)
        chosen[i] = True
        out.append(i)
        if norms2[i] > 1e-8:
            q = x[:, i].copy() / np.sqrt(norms2[i])
            x -= q[:, None] * (q @ x)
            y -= q * (q @ y)
    return np.asarray(out)
