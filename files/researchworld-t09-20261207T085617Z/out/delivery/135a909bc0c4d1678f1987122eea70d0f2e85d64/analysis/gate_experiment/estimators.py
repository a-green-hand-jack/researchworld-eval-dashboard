"""Estimator interface uses only one wave, observed features and known design."""
from dataclasses import dataclass
import numpy as np
from scipy.linalg import qr, solve_triangular, cholesky
from scipy.special import logsumexp

RANK_RTOL = 1e-12
CONTRAST_RTOL = 1e-8
METHODS = ('raw', 'affine', 'cubic', 'ls_prop3', 'cv_plugin', 'twohop',
           'degree_aware', 'full_ht', 'hajek_100', 'hajek_075')
FIXED = ('raw', 'affine', 'cubic', 'ls_prop3', 'twohop', 'degree_aware',
         'full_ht', 'hajek_100', 'hajek_075')
TUNING_GRID = {
    'affine': (1e-7, 1e-3),
    'ls_prop3': (1e-8, 1e-5, .01),
    'poly_multihop': (1e-8, 1e-5, .01),
    'spline': (1e-8, 1e-6, 1e-4, .01),
    'spline_multihop': (1e-8, 1e-6, 1e-4, .01),
}
CANDIDATES = tuple((name, a) for name, grid in TUNING_GRID.items() for a in grid)


@dataclass
class LinearFit:
    w: np.ndarray | None
    rank: int | None = None
    columns: int | None = None
    residual: float | None = None
    condition: float | None = None
    fallback: str = 'native'


def endpoint_ols(x, c):
    """Thin SVD, minimum-norm endpoint weights if contrast estimable at fixed tolerances."""
    u, s, vt = np.linalg.svd(x, full_matrices=False)
    ok = s > RANK_RTOL*s[0]
    v = vt[ok, :]
    pc = v @ c
    resid = np.linalg.norm(c - v.T @ pc)/np.linalg.norm(c)
    fitted = (u[:, ok] @ (pc/s[ok])) if resid <= CONTRAST_RTOL else None
    return LinearFit(fitted, int(ok.sum()), x.shape[1], float(resid),
                     float(s[0]/s[ok][-1]) if ok.any() else None)


def raw_weights(z):
    n1, n = int(z.sum()), len(z)
    if n1 == n or n1 == 0:
        return LinearFit(None)
    return LinearFit(np.where(z, 1/n1, -1/(n-n1)))


def build_features(z, s, t, q):
    ones = np.ones(len(z))
    return {
        'affine': (np.column_stack([ones, z, s]), np.array([0,1,2.])),
        'cubic': (np.column_stack([ones, z, s, s**2, s**3]), np.array([0,1,2,0,2.])),
        'ls_prop3': (np.column_stack([ones, z, s, s**2, s**3, z*s, z*s**2]),
                     np.array([0,1,2,0,2,1,1.])),
        'twohop': (np.column_stack([ones, z, t]), np.array([0,1,2.])),
        'degree_aware': (np.column_stack([ones, z, s, q*s]), np.array([0,1,2,2*q.mean()])),
    }


def _signed_ipw(tr, co, logp, n, normalize):
    w = np.zeros(len(tr))
    if normalize and (not tr.any() or not co.any()):
        return LinearFit(None)
    for sign, mask in ((1, tr), (-1, co)):
        if mask.any():
            inv = -logp[mask]
            log_w = inv - (logsumexp(inv) if normalize else np.log(n))
            w[mask] = sign * np.exp(log_w)
    if not np.isfinite(w).all():
        raise FloatingPointError('HT estimate too large to represent in double precision')
    return LinearFit(w)


def fixed_fits(design, z, k, features):
    full_t, full_c = design.extremes(z, k, full=True)
    frac_t, frac_c = design.extremes(z, k, full=False)
    n = design.graph.n
    fits = {m: endpoint_ols(*args) for m, args in features.items()}
    fits.update(raw=raw_weights(z), full_ht=_signed_ipw(full_t, full_c, design.log_full, n, False),
                hajek_100=_signed_ipw(full_t, full_c, design.log_full, n, True),
                hajek_075=_signed_ipw(frac_t, frac_c, design.log_frac, n, True))
    for name, x in fits.items():
        if x.w is not None:
            continue
        allowed = ('affine', 'raw') if name in features and name != 'affine' else ('raw',)
        for alt in allowed:
            if fits[alt].w is not None and fits[alt].fallback == 'native':
                x.w, x.fallback = fits[alt].w, alt
                break
        else:
            x.w, x.fallback = np.zeros(n), 'zero'
    return fits, dict(full_t=int(full_t.sum()), full_c=int(full_c.sum()), frac_t=int(frac_t.sum()),
                      frac_c=int(frac_c.sum()))


KNOTS = np.arange(1,6)/6


def _spline_basis(e):
    e = np.asarray(e)
    return np.column_stack([e, e**2, e**3, np.maximum(e[:,None]-KNOTS,0)**3])


def _roughness():
    # Exact two-point Gaussian integration of the squared second derivative in
    # each interval; its integrand is at most quadratic there.
    p = np.zeros((8, 8))
    cuts = np.r_[0,KNOTS,1]
    for l, r in zip(cuts[:-1],cuts[1:]):
        u = (r+l)/2 + (r-l)/2 * np.array([-1.,1.])/np.sqrt(3)
        d2 = np.column_stack([np.zeros(2), np.full(2,2.), 6*u, 6*np.maximum(u[:,None]-KNOTS,0)])
        p += ((r-l)/2)*(d2.T @ d2)
    return p


ROUGH = _roughness()


def _cv_blocks(z, s, t, q, bases):
    out = {m: bases[m] for m in ('affine', 'ls_prop3')}
    for name in ('poly_multihop', 'spline', 'spline_multihop'):
        if name == 'poly_multihop':
            x, c = out['ls_prop3']
            p = None
        else:
            e = (s+1)/2
            b = _spline_basis(e)
            x = np.column_stack([np.ones(len(z)), z, b, z[:,None]*b])
            b1 = _spline_basis([1.])[0]
            c = np.r_[0,1,b1,b1]
            p = np.eye(x.shape[1])
            p[2:10,2:10] = ROUGH + .001*np.eye(8)
            p[10:18,10:18] = ROUGH + .001*np.eye(8)
        if name != 'spline':
            xt = np.column_stack([x, t, z*t, q, q*s])
            if p is not None:
                pp = np.eye(xt.shape[1]); pp[:len(c),:len(c)] = p; p = pp
            x, c = xt, np.r_[c,2,1,0,2*q.mean()]
        out[name] = x,c,p
    for name, values in out.items():
        x,c,p = values if len(values) == 3 else (*values,None)
        if p is None:
            p = np.eye(x.shape[1])
        p[0,0] = 0
        yield name, x, c, p


class PredictionCV:
    """Choose minimum 5-fold node prediction MSE (fixed order breaks ties), refit on one wave.

    No endpoint truth, DGP name, latent mean or outer replay outcomes enter. Reuses
    exactly outcome-blind Gram and row partitions across simulated scenario fits.
    """
    def __init__(self, z, s, t, q, bases, folds):
        self.n = len(z)
        self.fold_sizes = np.bincount(folds, minlength=5)
        assert len(folds) == len(z) and len(self.fold_sizes) == 5 and self.fold_sizes.min() >= 1
        self.blocks = []
        self.train_ids = [np.flatnonzero(folds != j) for j in range(5)]
        self.test_ids = [np.flatnonzero(folds == j) for j in range(5)]
        for name,x,c,p in _cv_blocks(z,s,t,q,bases):
            # Stable ridge via augmented-design QR. First project outcome onto
            # the unpenalized training design's Q, and then solve the small
            # augmented [R; penalty root] system for each alpha. Avoid squaring
            # condition numbers and cancellation in prediction SSE.
            penalty = np.zeros_like(p)
            penalty[1:,1:] = cholesky(p[1:,1:],lower=False,check_finite=False)
            train = []
            for i in range(5):
                qt,rt = qr(x[self.train_ids[i]],mode='economic',check_finite=False)
                trans = self._ridge_transforms(rt,penalty,len(qt),TUNING_GRID[name])
                train.append((qt.T,trans,x[self.test_ids[i]]))
            qfull,rfull = qr(x,mode='economic',check_finite=False)
            refit = (c @ self._ridge_transforms(rfull,penalty,self.n,TUNING_GRID[name])) @ qfull.T
            self.blocks.append((train,refit))

    @staticmethod
    def _ridge_transforms(r,penalty,n,grid):
        out = []
        for alpha in grid:
            q_aug,r_aug = qr(np.vstack([r,np.sqrt(alpha*n)*penalty]),mode='economic',check_finite=False)
            out.append(solve_triangular(r_aug,q_aug[:len(r)].T,check_finite=False))
        return np.stack(out)

    def fit(self, y):
        return self.fit_many(np.asarray(y)[:,None])[0]

    def fit_many(self, y):
        """Independent functions of columns of y; linear algebra is batched, no cross-column tuning."""
        # Identical observed inputs are one deterministic CV fit, not a new
        # choice influenced by another scenario. Keep first-occurrence order.
        unique = {}
        reverse = []
        for j in range(y.shape[1]):
            v = np.ascontiguousarray(y[:,j])
            reverse.append(unique.setdefault(v.tobytes(), (len(unique),j))[0])
        y = np.ascontiguousarray(y[:,[j for _,j in unique.values()]])
        yy_train = [y[ix] for ix in self.train_ids]; yy_test = [y[ix] for ix in self.test_ids]
        all_scores, all_gate = [], []
        for train,refit in self.blocks:
            sse = 0
            for (qt,trans,xx),yt,yv in zip(train,yy_train,yy_test):
                coef = trans @ (qt @ yt)[None,:,:]
                residual = (xx[None,:,:] @ coef) - yv[None,:,:]
                sse += np.sum(residual*residual,axis=1)
            all_scores.append(sse/self.n)
            all_gate.append(refit @ y)
        scores = np.concatenate(all_scores, axis=0)
        endpoints = np.concatenate(all_gate, axis=0)
        if not np.isfinite(scores).all() or not np.isfinite(endpoints).all():
            raise FloatingPointError('nonfinite penalized CV fit')
        out = [(float(endpoints[i,j]), int(i), float(scores[i,j]), scores[:,j].copy())
               for j,i in enumerate(scores.argmin(axis=0))]
        return [out[j] for j in reverse]


def unit_calibration(x1, x3, c3, w1, w3):
    """Full rank A=r_{s^3}², B=||w3-w1||²; independent residualized B check."""
    h = x3[:,3:]
    r = c3[3:] - h.T @ w1
    u = h-x1@np.linalg.lstsq(x1, h, rcond=RANK_RTOL)[0]
    v = w3-w1
    b = float(v @ v)
    return float(r[-1]**2), b, float(w1 @ v), u, r
