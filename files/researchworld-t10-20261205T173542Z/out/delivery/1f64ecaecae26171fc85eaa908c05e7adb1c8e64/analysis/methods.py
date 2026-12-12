"""Estimators receive only draws (Y_L, S_L, S_U); batch axis indexes independent draws."""
from collections import namedtuple
from itertools import combinations

import numpy as np
from scipy.special import betaincinv, ndtri

from design import ALPHA, F, KNOTS, STRATA, T_GRID

Z95 = ndtri(1-ALPHA/2)
AFFINE_MIN_VAR = 1e-12
GRAM_MIN_EIG = 1e-12
GRAM_REL_EIG = 1e-8
OLS_REL_SINGULAR = 1e-8
STRATA_MIN_LABELS = 8
STRATA_MIN_REL_SD = .25


class FitError(RuntimeError):
    """Explicit failure on unsupported fit input, not a fallback."""


def divide(a, b, where=None):
    if where is None:
        where = b != 0
    return np.divide(a, b, out=np.zeros(np.broadcast_shapes(np.shape(a), np.shape(b))), where=where)


def normal(point, se2, **kwargs):
    h = Z95 * np.sqrt(se2)
    return dict(estimate=point, se2=se2, lower=point-h, upper=point+h, **kwargs)


def labeled(y):
    n = y.shape[1]
    k = y.sum(1)
    p = k/n
    lo = np.zeros_like(p)
    hi = np.ones_like(p)
    good = k > 0
    lo[good] = betaincinv(k[good], n-k[good]+1, ALPHA/2)
    good = k < n
    hi[good] = betaincinv(k[good]+1, n-k[good], 1-ALPHA/2)
    z2 = Z95**2
    center = (p + z2/(2*n))/(1+z2/n)
    half = Z95*np.sqrt(p*(1-p)/n+z2/(4*n**2))/(1+z2/n)
    return {
        'cp': dict(estimate=p, lower=lo, upper=hi),
        'wilson': dict(estimate=p, lower=np.maximum(0, center-half), upper=np.minimum(1, center+half)),
    }


def ppi(y, l, u):
    """Mean PPI and mean PPI++ of Example 6.1, with a shipped-package sensitivity."""
    n, N = l.shape[1], u.shape[1]
    support = np.concatenate((l,u), axis=1).var(1, ddof=1)
    cov = ((y-y.mean(1,keepdims=True))*(l-l.mean(1,keepdims=True))).mean(1)
    ok = support > 0
    lam = (N/(n+N))*divide(cov, support, ok)

    def run(lam, **kwargs):
        a, b = y-lam[:, None]*l, lam[:, None]*u
        return normal(a.mean(1)+b.mean(1), a.var(1)/n+b.var(1)/N, **kwargs)

    orig = run(np.ones(len(y)))
    # Known support: S∈[0,1], Y−S∈[−1,1]. Split alpha equally across two two-sided intervals.
    h = np.sqrt(np.log(4/ALPHA)/(2*N)) + 2*np.sqrt(np.log(4/ALPHA)/(2*n))
    p = orig['estimate']
    lc = np.clip(lam, 0, 1)
    return {'ppi': orig, 'ppi_plus': run(lam, power=lam, fallback=~ok),
            'ppi_plus_pkg': run(lc, power=lc, fallback=~ok),
            'ppi_hoeffding': dict(estimate=p, lower=p-h, upper=p+h)}


def raw_basis(s, knots):
    return np.concatenate((s[..., None], np.maximum(s[..., None]-knots[:, None, :],0)), axis=-1)


Basis = namedtuple('Basis', 'knots mean sd hin_mean proj whitening rank')


def fit_basis(l, u):
    p = np.concatenate((l,u), axis=1)
    knots = np.quantile(p, KNOTS, axis=1).T
    raw = raw_basis(p, knots)
    mu = raw.mean(1, keepdims=True)
    c = raw-mu
    a_var = np.mean(c[..., [0]]**2, 1, keepdims=True)
    a_sd = np.sqrt(np.where(a_var > AFFINE_MIN_VAR, a_var, 0))
    A = divide(c[..., [0]], a_sd)
    H = c[..., 1:]
    proj = (A*H).mean(1,keepdims=True)
    R = H - A*proj
    G = (R.transpose(0,2,1)@R) / p.shape[1]
    eig, V = np.linalg.eigh(G)
    take = eig > np.maximum(GRAM_MIN_EIG, GRAM_REL_EIG*eig[:,[-1]])
    inv = np.sqrt(divide(1., eig, take))
    return Basis(knots, mu[..., [0]], a_sd, mu[...,1:], proj, V*inv[:,None,:], take.sum(1))


def basis_features(bas, s):
    raw = raw_basis(s,bas.knots)
    A = divide(raw[..., [0]]-bas.mean, bas.sd)
    B = (raw[..., 1:]-bas.hin_mean-A*bas.proj) @ bas.whitening
    return np.concatenate((A,B),axis=-1)


def ssls(y,l,u,rho):
    """OLS with intercept on common raw hinge family, evaluated at pooled feature mean."""
    p = np.concatenate((l,u),axis=1)
    knots = np.quantile(p,KNOTS,axis=1).T
    x, p = raw_basis(l,knots), raw_basis(p,knots)
    xbar = x.mean(1)
    xc = x - xbar[:,None,:]
    ybar = y.mean(1)
    yc = y - ybar[:,None]
    U, d, vt = np.linalg.svd(xc, full_matrices=False)
    take = d > np.maximum(1e-10, OLS_REL_SINGULAR*d[:,[0]])
    rank = take.sum(1)
    z = (U.transpose(0,2,1)@yc[...,None])[...,0]
    beta = (vt.transpose(0,2,1)@divide(z,d,take)[...,None])[...,0]
    center = ybar + np.sum(beta*(p.mean(1)-xbar),axis=1)
    rss = ((yc-(xc@beta[...,None])[...,0])**2).sum(1)
    n = y.shape[1]
    s2 = (rho*rss/(n-rank-1)+(1-rho)*y.var(1,ddof=1))/n
    return normal(center, s2, rank=rank, fallback=(rank==0), rank_deficient=(rank<xc.shape[-1]))


def train_moments(phi,y):
    w = y-.5
    T = phi * w[...,None]
    return T, T.mean(1)


def risk_weight(phi, y, T, coef, rho):
    A, B = phi[..., :1], phi[..., 1:]
    size = phi.shape[1]
    w = (y-.5)[...,None]
    B2 = (B**2).sum(-1)
    b2 = (coef[:,1:]**2).sum(1)
    trace_T = np.maximum(0, ((T[...,1:]**2).sum((1,2))-size*b2)/(size-1))
    eb = np.maximum(0, b2-trace_T/size)

    def energy(X, row_norm2):
        m2 = (X*X).sum((1,2))
        noise = np.maximum(0, (row_norm2.sum(1)-size*m2)/(size-1))
        return np.maximum(0, m2 - noise/size)

    J = energy((A*w).transpose(0,2,1)@B / size, .25*A[...,0]**2*B2)
    K = energy((B*w).transpose(0,2,1)@B / size, .25*B2**2)
    return np.clip(divide(size*eb-rho*J, size*eb+trace_T+rho*K),0,1)


def components(phi, beta):
    return phi[...,0]*beta[:,[0]], (phi[...,1:]@beta[:,1:,None])[...,0]


def folds_gate(n,N):
    if n % F or N % F or n//F<2 or N//F<2:
        raise FitError('Balanced nontrivial folds required in the locked design')


def views(x):
    return np.split(x,F,axis=1)


def join(parts, exclude):
    return np.concatenate([p for i,p in enumerate(parts) if i not in exclude],axis=1)


def cv_weights(y,l,u):
    """One t per outer fold; duplicate inner fits shared by two outer folds."""
    scores = np.zeros((F,len(y[0]),len(T_GRID)))
    for k,j in combinations(range(F),2):
        yt,lt,ut = [join(p,(k,j)) for p in (y,l,u)]
        bas = fit_basis(lt,ut)
        phit = basis_features(bas,lt)
        _, beta = train_moments(phit,yt)
        a0,b0 = components(phit,beta)
        h0 = yt.mean(1,keepdims=True)-a0.mean(1,keepdims=True)
        b0 = b0.mean(1,keepdims=True)
        for outer, val in ((k,j),(j,k)):
            a,b = components(basis_features(bas,l[val]),beta)
            e = y[val] - h0 - a
            b = b-b0
            # SSE for all t (constant term does not affect minimization).
            scores[outer] += (-2*(e*b).sum(1)[:,None]*T_GRID
                              +(b*b).sum(1)[:,None]*T_GRID**2)
    return T_GRID[np.argmin(scores,axis=-1)]


def post_strata(y, l, u, sl, su):
    """Train quartile strata, local OLS, sparse-cell global affine fallback."""
    p = np.concatenate((l,u),axis=1)
    cuts = np.quantile(p,STRATA,axis=1).T
    # Repeated cutpoints generate unused bins; ties assigned consistently to lower bin.
    bl, bp, bsl, bsu = [(s[...,None] > cuts[:,None,:]).sum(-1) for s in (l,p,sl,su)]
    sbar,ybar = l.mean(1,keepdims=True), y.mean(1,keepdims=True)
    sy = ((l-sbar)*(y-ybar)).mean(1,keepdims=True)
    v = l.var(1,keepdims=True)
    slope = divide(sy,v,v>AFFINE_MIN_VAR)
    hl, hu = [ybar+slope*(s-sbar) for s in (sl,su)]
    sparse = np.zeros(len(y),dtype=bool)
    intercept_only = np.zeros(len(y),dtype=bool)
    for j in range(len(STRATA)+1):
        mask = bl == j
        ctr = mask.sum(1,keepdims=True)
        ml = divide((l*mask).sum(1,keepdims=True),ctr)
        my = divide((y*mask).sum(1,keepdims=True),ctr)
        var = divide((((l-ml)**2)*mask).sum(1,keepdims=True),ctr)
        cov = divide(((l-ml)*(y-my)*mask).sum(1,keepdims=True),ctr)
        dense = ctr >= STRATA_MIN_LABELS
        p_mask = bp == j
        p_ctr = p_mask.sum(1,keepdims=True)
        p_mu = divide((p*p_mask).sum(1,keepdims=True),p_ctr)
        p_var = divide(((p-p_mu)**2*p_mask).sum(1,keepdims=True),p_ctr)
        use_slope = (var>AFFINE_MIN_VAR) & (var >= STRATA_MIN_REL_SD**2*p_var)
        b = divide(cov,var,use_slope)
        hl = np.where(dense & (bsl==j),my+b*(sl-ml),hl)
        hu = np.where(dense & (bsu==j),my+b*(su-ml),hu)
        seen = ((bsl==j).any(1) | (bsu==j).any(1))
        sparse |= ~dense[:,0] & seen
        intercept_only |= dense[:,0] & ~use_slope[:,0] & seen
    return hl,hu,sparse,intercept_only


def fold_est(y, gl, gu):
    r = y-gl
    return r.mean(1)+gu.mean(1), r.var(1,ddof=1)/r.shape[1]+gu.var(1,ddof=1)/gu.shape[1]


def crossfit(y,l,u,rho):
    y,l,u = views(y),views(l),views(u)
    cv = cv_weights(y,l,u)
    names = ('risk_rule','cf_affine','cf_full','cf_cv','post_strata')
    totals = {name: np.zeros((2,len(y[0]))) for name in names}
    ts, ranks, blanks, sparse, intercept = [], [], [], [], []
    for k in range(F):
        yt, lt, ut = [join(p,(k,)) for p in (y,l,u)]
        base = fit_basis(lt,ut)
        ltphi = basis_features(base,lt)
        T, beta = train_moments(ltphi,yt)
        tr = risk_weight(ltphi,yt,T,beta,rho)
        la,lb = components(basis_features(base,l[k]),beta)
        ua,ub = components(basis_features(base,u[k]),beta)
        for name,t in zip(names[:4], (tr, np.zeros_like(tr), np.ones_like(tr), cv[k])):
            totals[name] += fold_est(y[k],rho*(la+t[:,None]*lb),rho*(ua+t[:,None]*ub))
        hL, hU, sp, ip = post_strata(yt,lt,ut,l[k],u[k])
        totals['post_strata'] += fold_est(y[k],rho*hL,rho*hU)
        ts.append(tr)
        ranks.append(base.rank)
        blanks.append((base.sd[:,0,0] == 0))
        sparse.append(sp)
        intercept.append(ip)
    rank = np.asarray(ranks)
    valid = rank > 0
    results = {}
    for name in names:
        point, var = totals[name]
        if name == 'post_strata':
            count = np.sum(sparse,axis=0)
            extra = dict(fallback=count>0, fallback_folds=count, intercept_folds=np.sum(intercept,axis=0))
        else:
            t = dict(risk_rule=np.asarray(ts), cf_cv=cv, cf_affine=np.zeros_like(cv), cf_full=np.ones_like(cv))[name]
            t = np.where(valid,t,0.)
            count = np.sum(np.asarray(blanks) if name=='cf_affine' else ~valid,axis=0)
            extra = dict(rank=rank.mean(0),rank_deficient=(rank<len(KNOTS)).any(0),
                         fallback=count>0, fallback_folds=count, t_mean=t.mean(0),active_t_folds=(t>0).sum(0))
        results[name] = normal(point/F,var/F**2,**extra)
    return results


def practical(y,l,u):
    n,N = l.shape[1],u.shape[1]
    folds_gate(n,N)
    rho = N/(n+N)
    return {**labeled(y), **ppi(y,l,u),'ssls':ssls(y,l,u,rho),**crossfit(y,l,u,rho)}
