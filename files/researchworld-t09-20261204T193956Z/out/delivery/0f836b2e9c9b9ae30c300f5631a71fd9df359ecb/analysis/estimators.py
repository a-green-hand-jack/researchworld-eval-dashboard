"""Single-assignment estimators; targets are evaluated at arm concordance 1."""
from dataclasses import dataclass
from pathlib import Path
from functools import lru_cache
import ctypes as C
import os

import numpy as np
from scipy.special import roots_hermitenorm, ndtri

Z95 = float(ndtri(.975))
GH_X, GH_W = roots_hermitenorm(64)
GH_W /= np.sqrt(2*np.pi)


@dataclass
class Arm:
    q: np.ndarray
    center: float
    x: np.ndarray
    xx: float
    weights: np.ndarray | None
    status: str
    curvature: float
    quadratic_residual2: float


def arm_geometry(q):
    n = len(q)
    if not n:
        return Arm(q,np.nan,q,0.,None,'empty_arm',np.nan,np.nan)
    qlo,qhi = q.min(),q.max()
    mean = float(q.mean())
    x = q-mean
    xx = float(x @ x)
    if qlo == qhi:
        if qhi == 1.:
            return Arm(q,1.,x,0.,np.full(n,1./n),'endpoint_only',0.,0.)
        return Arm(q,mean,x,0.,None,'constant_interior',np.nan,np.nan)
    w = 1./n + (1.-mean)/xx*x
    # Moment-stable near the endpoint: 1 - sum(w*q*q) = -sum(w*(1-q)**2).
    D = -float(w @ ((1.-q)**2))
    if D < -1e-10:
        raise ArithmeticError(f'Bad OLS moment, D={D}')
    x2 = x*x
    rr = x2 - x2.mean() - float(x @ x2)/xx * x
    return Arm(q,mean,x,xx,w,'ok',max(0.,D),float(rr @ rr))


def audit(arms, sigma, M):
    if not all(a.weights is not None for a in arms):
        return {k: np.nan for k in ('U','T','gap_unit','V','B','B_gap','risk_upper','risk_gap_lower','risk_sign_lower','residual_snr')}
    U = sum(float(a.weights@a.weights) for a in arms)
    T = sum(a.curvature for a in arms)/2
    gap = sum((1.-a.q.max())**2 for a in arms)/2
    V = sigma*sigma*U
    B = M*T
    B_gap = M*gap
    snr = M/(2*sigma)*np.sqrt(sum(a.quadratic_residual2 for a in arms))
    # Residual-sign Bayes error c(a)=exp(-a²/2) E[sech(a*N)].
    # For a>=8 the entire extra term is <~1.3e-14 * B^2;
    # not using it as evidence for a positive signal there.
    c = 0. if snr>=8 else np.exp(-snr**2/2)*float(GH_W @ (1/np.cosh(snr*GH_X)))
    return dict(U=U,T=T,gap_unit=gap,V=V,B=B,B_gap=B_gap,risk_upper=V+B*B,risk_gap_lower=V+B_gap*B_gap,
                risk_sign_lower=V+B*B*c,residual_snr=snr)


def ols_affine(arm, y, qtest=None):
    if arm.weights is None:
        return np.nan, None, arm.status
    est = float(arm.weights @ y)
    if qtest is None:
        return est, None, arm.status
    if arm.xx == 0.:
        return est, np.where(qtest==1.,est,np.nan), arm.status
    m = y.mean()
    slope = float(arm.x @ y)/arm.xx
    return est, m+slope*(qtest-arm.center), arm.status


def ols_quadratic(arm, y, qtest=None):
    if arm.weights is None or arm.xx == 0.:
        return ols_affine(arm,y,qtest)
    q,x = arm.q,arm.x
    qlo,qhi = q.min(),q.max()
    is_two = not np.any((q > qlo) & (q < qhi))
    if is_two:
        if qhi != 1.:
            return np.nan,None,'two_interior_levels'
        est,pred,_ = ols_affine(arm,y,qtest)
        pred = None if pred is None else np.where((qtest==qlo)|(qtest==qhi),pred,np.nan)
        return est,pred,'two_levels_endpoint'
    # Orthogonalize centered x² against (1,x), then evaluate the three basis functions.
    x2 = x*x
    mean2 = x2.mean()
    b = float(x @ x2)/arm.xx
    r = x2 - mean2 - b*x
    rr = float(r@r)
    if rr < 1e-24*float(x2@x2):
        return np.nan,None,'numeric_rank'
    c = float(r @ y)/rr
    est,pred,_ = ols_affine(arm,y,qtest)
    t = 1.-arm.center
    est += c*(t*t-mean2-b*t)
    if pred is not None:
        t = qtest-arm.center
        pred += c*(t*t-mean2-b*t)
    return est,pred,'ok'


def slope_interaction(q, degree_score, y, qtest=None, degree_test=None):
    # (intercept at endpoint, shared slope, degree*slope); no degree main effect.
    if not len(q):
        return np.nan,None,'empty_arm'
    def matrix(q,s):
        return np.column_stack((np.ones(len(q)),q-1.,(q-1.)*s))
    X = matrix(q,degree_score)
    U,d,VT = np.linalg.svd(X,full_matrices=False)
    rank = int(sum(d > d[0]*max(X.shape)*np.finfo(float).eps))
    fit_basis = VT[:rank]
    target = np.array([1.,0.,0.])
    if np.linalg.norm(target - fit_basis.T @ (fit_basis @ target)) > 1e-9:
        return np.nan,None,'target_not_in_row_space'
    coef = fit_basis.T @ ((U[:,:rank].T @ y)/d[:rank])
    pred = None
    if qtest is not None:
        Xtest = matrix(qtest,degree_test)
        pred = Xtest @ coef
        residual = Xtest - (Xtest @ fit_basis.T) @ fit_basis
        pred[np.linalg.norm(residual,axis=1)>1e-9] = np.nan
    return float(coef[0]),pred,'ok' if rank==3 else 'target_only_rank_deficient'


@lru_cache(None)
def boost_fn():
    lib = C.CDLL(os.environ.get('GATE_BOOST', str(Path(__file__).resolve().parent/'boost.so')))
    ptr = np.ctypeslib.ndpointer(dtype=np.float64, flags='C_CONTIGUOUS')
    fn = lib.boost
    fn.argtypes = [C.c_int,ptr,ptr,ptr,C.c_int,ptr,C.c_int,C.c_int,C.c_double,ptr]
    fn.restype = C.c_int
    return fn


def boost_design(q, qtest):
    t, inv, counts = np.unique(q,return_inverse=True,return_counts=True)
    if qtest is None:
        e, inv_e = np.array([1.]), None
    else:
        e, inv_e = np.unique(np.r_[1., qtest], return_inverse=True)
    return t,inv,counts.astype(float),e,inv_e


def boosted(y, plan):
    if not len(y):
        return np.nan,None,'empty_arm'
    t, inv, w, e, inv_e = plan
    m = np.bincount(inv,weights=y)/w
    out = np.empty(len(e))
    if boost_fn()(len(t),t,w,m,len(e),e,80,20,.08,out) != 0:
        raise MemoryError('boost() scratch allocation')
    return (float(out[0]),None,'ok') if inv_e is None else (float(out[inv_e[0]]),out[inv_e[1:]],'ok')


def design_weights(op, coins, z, full):
    """Weights evaluated only on observed full-exposure nodes; exact coin sets."""
    rsum = 2*(op.membership @ coins).astype(np.int64)-op.k
    triples = (rsum**3 - (3*op.k-2)*rsum)//6
    n = len(z)
    expo = []
    for a in (0,1):
        idx = np.flatnonzero(full & (z==a))
        k = op.k[idx]
        if len(k):
            # Normalize relative to largest observed exponent for stable Hájek.
            rel = np.exp2((k-k.max()).astype(float))
            kmax = int(k.max())
        else:
            rel,kmax = np.empty(0),0
        expo.append((idx,rel,kmax))
    return 2*rsum/n,2*(rsum+triples)/n,expo


def exposure_fit(expo, y):
    ht = np.longdouble(0)
    hj = np.nan
    normalized = []
    for a,(idx,w,power) in enumerate(expo):
        obs = float(w @ y[idx])
        ht += (2*a-1)*np.ldexp(np.longdouble(obs/len(y)),power)
        normalized.append(obs/w.sum() if len(w) else np.nan)
    if all(np.isfinite(normalized)):
        hj = normalized[1]-normalized[0]
    # Store float summaries and signed magnitude separately; overflow is a numerical
    # output failure (not design nonidentification). Cases remain in the output.
    magnitude = float(np.log10(abs(ht))) if ht else -np.inf
    return float(ht),hj,magnitude,int(np.sign(ht))


def noiseless(scenario, z, q, true_q, score, M, knot):
    sign = 2*z-1
    x = q-1.
    if scenario == 'affine':
        return z + sign*x
    if scenario == 'flat':
        return z.astype(float)
    if scenario in ('quadratic','quadratic_low','quadratic_high','quadratic_cross_lo','quadratic_cross_hi'):
        return z + sign*(x + M/2*x*x)
    if scenario == 'cubic':
        return z + sign*(x + M/6*x*x*x)
    if scenario == 'wrong_map':
        return z + sign*(true_q-1.)
    if scenario == 'varying_slopes':
        return z + sign*(1.+2.*score)*x
    if scenario in ('bump_pos','bump_neg'):
        return (1 if scenario=='bump_pos' else -1)*sign*M/2*np.maximum(q-knot,0.)**2
    raise ValueError(scenario)


def interval_fields(est, true, geometry):
    plain = Z95*np.sqrt(geometry['V'])
    aware = plain+geometry['B']
    return dict(plain_cover=float(abs(est-true)<=plain), plain_width=2*plain,
                aware_cover=float(abs(est-true)<=aware), aware_width=2*aware)
