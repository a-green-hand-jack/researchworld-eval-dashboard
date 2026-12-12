"""One-assignment estimators and endpoint evidence."""
from dataclasses import dataclass
import math

from numba import njit
import numpy as np
from scipy.special import roots_legendre

TOL = 2e-13  # numerical equality for repeated exposure levels, also for the two-hop map
_GX, _GW = roots_legendre(64)
_GX = 5*(_GX+1)  # positive half of Gaussian integration, up to 10 sd
_GW = 10*_GW*np.exp(-_GX**2/2)/np.sqrt(2*np.pi)


def sign_posterior_variance(a):
    # E[sech^2(a^2+aN)] = exp(-a^2/2) E[sech(aN)] by the symmetric mixture density.
    s = a*_GX
    return np.exp(-a*a/2)*np.dot(_GW, 2*np.exp(-s)/(1+np.exp(-2*s)))


@dataclass
class Arm:
    q: np.ndarray
    endpoint: np.ndarray | None
    status: str
    qbar: float
    x: np.ndarray
    ss: float
    quad: np.ndarray | None
    u_quad: float
    w_quad: np.ndarray | None
    status_quad: str
    second_resid: np.ndarray | None


def arm_geometry(q, quadratic=True):
    n = len(q)
    if not n:
        return Arm(q, None, 'empty', np.nan, q, 0., None, np.nan, None, 'empty', None)
    qbar = q.mean()
    x = q-qbar
    ss = x@x
    xx = 1-qbar
    if np.ptp(q) <= TOL:
        if abs(xx) <= TOL:
            w = np.full(n, 1/n)
            return Arm(q, w, 'endpoint_only', qbar, x, 0., None, np.nan, w, 'endpoint_only', np.zeros(n))
        return Arm(q, None, 'constant_interior', qbar, x, 0., None, np.nan, None, 'constant_interior', None)
    w = 1/n + xx*x/ss
    # residual of the squared feature after projection onto 1 and q
    x2 = x*x
    x2bar = x2.mean()
    sl = x@x2/ss
    r2 = x2-x2bar-sl*x
    sr = r2@r2
    if not quadratic:
        return Arm(q, w, 'ok', qbar, x, ss, None, np.nan, None, 'not_run', r2)
    if np.max(np.abs(r2)) <= TOL:
        at_endpoint = np.abs(q-1.) <= TOL
        if np.any(at_endpoint):
            return Arm(q, w, 'ok', qbar, x, ss, None, np.nan, at_endpoint/at_endpoint.sum(), 'two_levels_endpoint', r2)
        return Arm(q, w, 'ok', qbar, x, ss, None, np.nan, None, 'two_levels_interior', r2)
    u = xx*xx-x2bar-sl*xx
    return Arm(q, w, 'ok', qbar, x, ss, np.array([x2bar, sl, sr]), u, w + (u/sr)*r2, 'ok', r2)


def arm_factual(g, y, qt, quad=False):
    if not len(y):
        return None
    if len(qt) == 0:
        return np.empty(0)
    if g.ss == 0 or (quad and g.quad is None):
        # A Moore-Penrose extension to unseen feature levels is not a unique prediction.
        if not np.all(np.min(abs(qt[:, None]-np.unique(g.q)[None, :]), axis=1) <= TOL):
            return None
    xt = qt-g.qbar
    out = y.mean() + (xt*(g.x@y/g.ss) if g.ss else 0.*qt)
    if quad and g.quad is not None:
        mean_x2, slope_x2, sr = g.quad
        out += (xt**2-mean_x2-slope_x2*xt)*(g.second_resid@y/sr)
    return out


def geom_metrics(geom, sigma, curvature):
    if any(g.endpoint is None for g in geom):
        return dict(U=np.nan, T=np.nan, gap_T=np.nan, residual_unit_norm=np.nan,
                    D0=np.nan, D1=np.nan, V=np.nan, B=np.nan, B_gap=np.nan,
                    upper_mse=np.nan, gap_lower_mse=np.nan, residual_lower_mse=np.nan)
    U = sum(g.endpoint@g.endpoint for g in geom)
    Ds = [max(0., 1.-g.endpoint@(g.q**2)) for g in geom]
    T = sum(Ds)/2
    gap_T = sum((1.-g.q.max())**2 for g in geom)/2
    residual_unit_norm = math.sqrt(sum(g.second_resid@g.second_resid for g in geom))/2
    B = curvature*T
    B_gap = curvature*gap_T
    V = sigma**2*U
    return dict(U=U, T=T, gap_T=gap_T, residual_unit_norm=residual_unit_norm, D0=Ds[0], D1=Ds[1],
                V=V, B=B, B_gap=B_gap, upper_mse=V+B**2, gap_lower_mse=V+B_gap**2,
                residual_lower_mse=V + B**2*sign_posterior_variance(curvature*residual_unit_norm/sigma))


def _rank_status(statuses):
    return '+'.join(statuses)


def arm_interaction(q, score, y):
    x = q-1
    X = np.column_stack((np.ones(len(x)), x, x*score))
    if not len(x):
        return np.nan, 'empty'
    u, s, v = np.linalg.svd(X, full_matrices=False)
    keep = s > max(X.shape)*s[0]*np.finfo(float).eps
    t = np.array([1., 0., 0.])
    vv = v[keep]
    proj = vv @ t
    if np.linalg.norm(t-vv.T@proj) > 1e-9:
        return np.nan, 'intercept_not_estimable'
    return (proj/s[keep])@(u[:, keep].T@y), 'ok' if np.all(keep) and len(s) == 3 else 'rank_def_endpoint'


@njit(cache=True)
def _split(pn, pr, lo, hi, min_leaf):
    mid, best = -1, 0.0
    n, total = pn[hi]-pn[lo], pr[hi]-pr[lo]
    for i in range(lo+1, hi):
        nl = pn[i]-pn[lo]
        nr = n-nl
        if nl < min_leaf or nr < min_leaf:
            continue
        left = (pr[i]-pr[lo])/nl
        right = (pr[hi]-pr[i])/nr
        gain = nl*nr/n*(left-right)**2
        if gain > best:
            best, mid = gain, i
    return mid


@njit(cache=True)
def boost_1d(levels, counts, sums, target, iterations=80, rate=.08, min_leaf=8):
    """Exact depth-2 squared-error boosting; leaf sizes count observations, not bins."""
    m = len(levels)
    pn = np.zeros(m+1)
    pr = np.zeros(m+1)
    pn[1:] = np.cumsum(counts)
    base = np.sum(sums)/pn[m]
    fit = np.full(m, base)
    pred = np.full(len(target), base)
    for _ in range(iterations):
        for j in range(m):
            pr[j+1] = pr[j] + sums[j]-counts[j]*fit[j]
        mid = _split(pn, pr, 0, m, min_leaf)
        if mid < 0:
            break
        il = _split(pn, pr, 0, mid, min_leaf)
        ir = _split(pn, pr, mid, m, min_leaf)
        cuts = np.array([0, il, mid, ir, m])
        l = 0
        ql = -np.inf
        for i in range(1, 5):
            r = cuts[i]
            if r < 0:
                continue
            step = rate*(pr[r]-pr[l])/(pn[r]-pn[l])
            for j in range(l, r):
                fit[j] += step
            qr = (levels[r-1]+levels[r])/2 if r < m else np.inf
            for j in range(len(target)):
                if target[j] > ql and target[j] <= qr:
                    pred[j] += step
            l, ql = r, qr
    return pred


def boost_fit(q, y, qt):
    levels, inverse, counts = np.unique(q, return_inverse=True, return_counts=True)
    sums = np.bincount(inverse, weights=y, minlength=len(levels))
    test, ti = np.unique(qt, return_inverse=True)
    return boost_1d(levels, counts, sums, test)[ti]


def exposure_stats(y, z, full, k):
    est = []
    ratios = []
    for a in (0, 1):
        take = (z == a) & full
        if not np.any(take):
            est.append(0.)
            ratios.append(np.nan)
            continue
        local_k = k[take].astype(int)
        shift = int(local_k.max())
        scale = np.ldexp(np.ones(len(local_k)), local_k-shift)
        total = float(y[take]@scale)
        with np.errstate(over='ignore'):
            est.append(np.ldexp(total/len(y), shift))
        ratios.append(total/scale.sum())
    ht = est[1]-est[0]
    hajek = ratios[1]-ratios[0]
    return (ht, 'ok') if np.isfinite(ht) else (np.nan, 'numerical_overflow'), (
        (hajek, 'ok') if np.isfinite(hajek) else (np.nan, 'missing_full_exposure'))


def snipe_weights(design, coins):
    s = (design.closed @ (2*coins-1)).astype(np.float64)
    k = design.k
    n = len(s)
    return (2/n)*s, (2/n)*(s + (s**3-(3*k-2)*s)/6.)


def fit_methods(methods, y, z, q, full, k, geom, weights, blend, score, factual):
    train_idx = [z == a for a in (0, 1)]
    test_idx = [(factual[0] == a) if factual is not None else np.empty(0, dtype=bool) for a in (0, 1)]
    outcomes = [y[ind] for ind in train_idx]
    if 'ht' in methods or 'hajek' in methods:
        ht, hajek = exposure_stats(y, z, full, k)
    out = {}
    for method in methods:
        if method in ('ht', 'hajek', 'snipe1', 'snipe3'):
            value, status = (ht if method == 'ht' else hajek) if method in ('ht', 'hajek') else (
                weights[method == 'snipe3']@y, 'ok')
            out[method] = (value, status, np.nan)
            continue
        values, statuses, fact_sse = [], [], 0.
        for a in (0, 1):
            ya, g = outcomes[a], geom[a]
            est, fa, status = np.nan, None, 'empty'
            qt = factual[1][test_idx[a]] if factual is not None else np.empty(0)
            if len(ya):
                if method in ('affine', 'quadratic', 'map_oracle'):
                    if method == 'map_oracle':
                        g = arm_geometry(blend[train_idx[a]], quadratic=False)
                        qt = factual[2][test_idx[a]] if factual is not None else np.empty(0)
                    w = g.w_quad if method == 'quadratic' else g.endpoint
                    status = g.status_quad if method == 'quadratic' else g.status
                    if w is not None:
                        est = w@ya
                    if factual is not None:
                        fa = arm_factual(g, ya, qt, quad=(method == 'quadratic'))
                elif method == 'slope_oracle':
                    est, status = arm_interaction(g.q, score[train_idx[a]], ya)
                elif method == 'dim':
                    est, status = ya.mean(), 'ok'
                    fa = np.full(len(qt), est)
                elif method == 'boost':
                    pred = boost_fit(g.q, ya, np.r_[1., qt])
                    est, status = pred[0], 'ok'
                    fa = pred[1:]
                else:
                    raise ValueError(method)
            if factual is not None and len(qt):
                if fa is None:
                    fact_sse = np.nan
                else:
                    residual = fa-factual[3][test_idx[a]]
                    fact_sse += residual@residual
            values.append(est)
            statuses.append(status)
        estimate = values[1]-values[0]
        pred_mse = fact_sse/len(y) if factual is not None else np.nan
        out[method] = (estimate, _rank_status(statuses), pred_mse)
    return out
