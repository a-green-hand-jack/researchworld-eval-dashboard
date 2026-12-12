"""One-shot estimation: these fitting APIs receive no policy outcomes or truth."""
from __future__ import annotations

from dataclasses import dataclass, field
import numpy as np
from scipy.interpolate import BSpline

H = np.array([0., .1, .2, .3, .4, .5, .65, .8, 1.])
RATIOS = {'': 2.4, '0': 0., '8': 8.}
RANK_RTOL = 1.e-12  # reject if centered sum of squares/count <= this, except exact endpoints
TIE_ATOL, TIE_RTOL = 1.e-13, 1.e-10
NF = 5


@dataclass
class Fit:
    estimate: np.ndarray
    status: np.ndarray
    factual: np.ndarray | None = None  # predictions at the observed assignment, computed without generator data
    cv_mse: np.ndarray | None = None
    settings: dict = field(default_factory=dict)


def make_fit(estimate, status='ok', factual=None, cv_mse=None, **settings) -> Fit:
    estimate = np.atleast_1d(np.asarray(estimate, dtype=float))
    status = np.broadcast_to(status, estimate.shape).copy().astype(object)
    nonfinite = (status == 'ok') & ~np.isfinite(estimate)
    status[nonfinite] = 'nonfinite'
    return Fit(estimate, status, factual, cv_mse, settings)


def fail(ny: int, reason: str, **settings) -> Fit:
    return make_fit(np.full(ny, np.nan), reason, **settings)


def affine_stats(n, su, su2, su3, positive):
    """Closed centered moment computations, vectorized over arbitrary groups."""
    safe_n = np.maximum(1, n)
    m2 = su2 - su**2/safe_n
    slope = (n > 0) & (m2 > RANK_RTOL*safe_n) & (positive > 0)
    endpoint = (n > 0) & (positive == 0)
    ok = slope | endpoint
    # w_i = A + B*u_i; fitted slope = B*sum(y) + C*sum(u*y)
    c = np.divide(1., m2, out=np.zeros_like(m2), where=slope)
    b = -su/safe_n*c
    a = np.where(ok, 1./safe_n - b*su/safe_n, np.nan)
    # B_arm/L = -0.5 sum w_i*u_i^2; products formula checked independently.
    bias_half = np.where(ok, np.maximum(0., -.5*(a*su2+b*su3)), np.nan)
    status = np.select([slope, endpoint, n == 0], [0, 1, 2], default=3)
    return a, b, c, bias_half, status


def collect(z: np.ndarray, u: np.ndarray, folds: np.ndarray, y: np.ndarray):
    """Return cumulative window stats, all data and each fold held out."""
    bins = np.searchsorted(H, u, side='left')
    code = (5*z.astype(np.int32) + folds) * len(H) + bins
    weights = [None, u, u*u, u*u*u, (bins > 0).astype(float)]
    weights.extend(y.T)
    weights.extend((u[:, None]*y).T)
    weights.extend((y*y).T)
    m = np.stack([np.bincount(code, weights=w, minlength=10*len(H)) for w in weights], axis=-1)
    held = m.reshape(2, NF, len(H), -1).cumsum(axis=2)
    tot = held.sum(axis=1)
    return bins, tot, tot[:, None, :, :] - held, held[:, :, -1, :]


def _safe_argmin_large(scores):
    """Near ties take largest index. Inf-only input has sentinel -1."""
    best = np.min(scores)
    if not np.isfinite(best):
        return -1
    return int(np.flatnonzero(scores <= best + TIE_ATOL + TIE_RTOL*abs(best))[-1])


def window_fits(z, u, folds, y):
    """Fit full, risk selected, held-out factual CV, and restricted line-search mixtures."""
    ny = y.shape[1]
    bins, total, train, test = collect(z, u, folds, y)
    a, b, c, bh, flag = affine_stats(*np.moveaxis(total[..., :5], -1, 0))
    eligible = flag < 2
    ai = np.arange(2)
    sy, suy = total[..., 5:5+ny], total[..., 5+ny:5+2*ny]
    ints = a[..., None]*sy + b[..., None]*suy
    slps = b[..., None]*sy + c[..., None]*suy
    diag = {'win_status0': ''.join(str(j) for j in flag[0]), 'win_status1': ''.join(str(j) for j in flag[1])}

    def pair(ps, details=True):
        ps = np.broadcast_to(np.asarray(ps, dtype=int), (ny, 2))
        valid = (ps >= 0).all(1) & eligible[ai, ps].all(1)
        yi = np.arange(ny)[:, None]
        i, l = ints[ai, ps, yi], slps[ai, ps, yi]
        pred = i[:, z].T + l[:, z].T * u[:, None]
        h = np.where(valid[:, None], H[ps], np.nan)
        settings = dict(h0=h[:,0], h1=h[:,1]) if details else {}
        return make_fit(np.where(valid, i[:, 1]-i[:, 0], np.nan), np.where(valid, 'ok', 'arm_ineligible'), pred, **settings)

    full = pair([len(H)-1, len(H)-1])
    if not eligible[:, -1].all():
        full.status[:] = f'arm_status_{flag[0,-1]}{flag[1,-1]}'
    out = {'full': full}
    if eligible[:, -1].all():
        diag.update(full_variance_unit=float(a[:, -1].sum()), full_bias_unit=float(bh[:, -1].sum()),
                    full_bias_unit0=float(bh[0, -1]), full_bias_unit1=float(bh[1, -1]))
    else:
        diag.update(full_variance_unit=np.nan, full_bias_unit=np.nan, full_bias_unit0=np.nan, full_bias_unit1=np.nan)

    # Fixed working objective for each eligible ordered pair (h0,h1); indexing tie-breaks larger h0, then h1.
    var = a[0, :, None] + a[1, None, :]
    bias = bh[0, :, None] + bh[1, None, :]
    chosen = {}
    for suffix, ratio in RATIOS.items():
        scores = var + np.square(ratio*bias)
        best = _safe_argmin_large(np.where(np.isfinite(scores), scores, np.inf).ravel())
        p = np.array(divmod(best, len(H))) if best >= 0 else np.array([-1,-1])
        chosen[suffix] = p
        out['win'+suffix] = pair(p)
        out['win'+suffix].settings.update(work_objective=(scores[tuple(p)] if best >= 0 else np.nan))
        if best < 0 or not eligible[:, -1].all():
            out['mix'+suffix] = fail(ny, 'component_ineligible')
            continue
        # Shared node indexing makes the vector differences the actual signed contrast differences.
        ix = z
        g_full = (2*z.astype(float)-1) * (a[ix, -1] + b[ix, -1]*u)
        g_win = (2*z.astype(float)-1) * (a[ix,p[ix]] + b[ix,p[ix]]*u) * (bins <= p[ix])
        dg = g_win - g_full
        b0, db = float(ratio*bias[-1,-1]), float(ratio*(bias[tuple(p)]-bias[-1,-1]))
        curvature = np.dot(dg, dg) + db**2
        lam = float(np.clip(-(np.dot(g_full,dg) + b0*db)/curvature, 0, 1)) if curvature > 0 else 0.
        g_mix = g_full + lam*dg
        obj = float(np.dot(g_mix,g_mix) + (b0+lam*db)**2)
        assert obj <= min(scores[-1,-1], scores[tuple(p)]) + 1e-8
        est = full.estimate + lam*(out['win'+suffix].estimate-full.estimate)
        factual = full.factual + lam*(out['win'+suffix].factual-full.factual)
        out['mix'+suffix] = make_fit(est, factual=factual, h0=H[p[0]], h1=H[p[1]], lam=lam, work_objective=obj)

    ta, tb, tc, _, tf = affine_stats(*np.moveaxis(train[..., :5], -1, 0))
    tr_sy, tr_suy = train[..., 5:5+ny], train[..., 5+ny:5+2*ny]
    d0 = ta[...,None]*tr_sy + tb[...,None]*tr_suy
    d1 = tb[...,None]*tr_sy + tc[...,None]*tr_suy
    tn, ts, ts2 = (test[...,k,None,None] for k in (0, 1, 2))
    ty = test[..., None, 5:5+ny]
    tuy = test[..., None, 5+ny:5+2*ny]
    ty2 = test[..., None, 5+2*ny:5+3*ny]
    sse = ty2 - 2*(d0*ty + d1*tuy) + d0*d0*tn + 2*d0*d1*ts + d1*d1*ts2
    ok_cv = eligible & (tf < 2).all(axis=1)
    diag.update(cv_win_eligible0=int(ok_cv[0].sum()), cv_win_eligible1=int(ok_cv[1].sum()))
    cvs = np.where(ok_cv[...,None], np.maximum(0., sse.sum(axis=1)), np.inf)
    ps = np.array([[_safe_argmin_large(cvs[arm,:,j]) for arm in range(2)] for j in range(ny)])
    cv = pair(ps)
    invalid = (ps < 0).any(1)
    cv.status[invalid] = (f'no_cv_pair_{int(ok_cv[0].any())}{int(ok_cv[1].any())}')
    cv.cv_mse = np.where(invalid, np.nan, cvs[ai, ps, np.arange(ny)[:, None]].sum(axis=1)/len(z))
    out['cvwin'] = cv
    return out, diag


def linear_basics(z, s, s2, y, is_omitted):
    i0, i1 = ~z, z
    ny = y.shape[1]
    methods = ['dim', 'additive']
    if min(i0.sum(), i1.sum()) == 0:
        out = {k:fail(ny, 'missing_arm') for k in methods}
        if is_omitted is not None:
            out['map2'] = fail(1, 'missing_arm')
        return out
    yc = np.stack([y[i0].mean(axis=0), y[i1].mean(axis=0)])
    diff = yc[1]-yc[0]
    out = {'dim': make_fit(diff, factual=yc[z.astype(int)])}
    sc = np.array([s[i0].mean(),s[i1].mean()])
    r = s-sc[z.astype(int)]
    ss = np.dot(r,r)
    c = 1.-sc[1]+sc[0]
    if ss <= len(z)*RANK_RTOL and abs(c) > 1e-12:
        out['additive'] = fail(ny, 'nonestimable_pooled_slope')
    else:
        slope = (r@y)/ss if ss > len(z)*RANK_RTOL else np.zeros(ny)
        out['additive'] = make_fit(diff + c*slope, factual=yc[z.astype(int)] + r[:, None]*slope)
    if is_omitted is not None:
        # Correct two-step distance, clipped at float-scale roundoff in [0,1].
        u = np.where(z, 1-s2, s2)
        u[np.abs(u) < 1e-14] = 0
        y_om = y[:,is_omitted]
        coef, pred = [], np.empty(len(z))
        for arm, j in enumerate((i0,i1)):
            dist = u[j]; m = dist.mean(); v = dist-m
            vv = np.dot(v,v); ym = y_om[j].mean()
            if vv <= len(v)*RANK_RTOL and m != 0:
                out['map2'] = fail(1, f'nonestimable_arm{arm}')
                break
            slope = np.dot(v,y_om[j])/vv if vv > len(v)*RANK_RTOL else 0.
            coef.append(ym - m*slope)
            pred[j] = ym + v*slope
        else:
            out['map2'] = make_fit([coef[1]-coef[0]], factual=pred[:,None])
    return out


def full_exposure(z, u, k, y):
    pos, neg = (u == 0) & z, (u == 0) & ~z
    ny = y.shape[1]
    n1, n0 = int(pos.sum()), int(neg.sum())
    diag = dict(exposed1=n1, exposed0=n0,
                log2_weight_max1=int(k[pos].max()) if n1 else None,
                log2_weight_max0=int(k[neg].max()) if n0 else None)
    mk = max(diag['log2_weight_max1'] or 0, diag['log2_weight_max0'] or 0)
    # Contrast first, then scale, preserving exact zeros and allowing subnormal tails where representable.
    avg = (np.exp2(k[pos]-float(mk))@y[pos] - np.exp2(k[neg]-float(mk))@y[neg]) / len(z)
    with np.errstate(over='ignore'):
        ht = np.ldexp(avg, mk)
    ht_fit = make_fit(ht, np.where(np.isfinite(ht), 'ok', 'ht_numeric_overflow'))
    if n1 and n0:
        wpos = np.exp2(k[pos] - float(diag['log2_weight_max1']))
        wneg = np.exp2(k[neg] - float(diag['log2_weight_max0']))
        hajek = make_fit(wpos@y[pos]/wpos.sum() - wneg@y[neg]/wneg.sum())
    else:
        hajek = fail(ny, f'no_exact_arm_{int(n0>0)}{int(n1>0)}')
    return {'ht': ht_fit, 'hajek': hajek}, diag


# Fixed outcome-CV regression menu (per-arm separate coefficients; joint pooled-CV choice).
# [0] unpenalized intercept. Polynomials in s; splines are cubic with equally spaced knots;
# ridge penalties apply to train-centered, unit-RMS columns; penalty is n_train * alpha.
ALPHAS = (1e-7, 1e-5, 1e-3, 1e-2, 1e-1, 1.)
SPLINES = (2, 5, 9)


def feature_menu(s, s2, d, z):
    """Feature matrices and all-0/all-1 recomputations; omit own arm because fitting is separate."""
    n = len(d)
    ds = np.broadcast_to(d[:,None], (n,3))
    s = np.column_stack((s, np.zeros(n), np.ones(n)))
    s2 = np.column_stack((s2, np.zeros(n), np.ones(n)))  # no isolates => P and P^2 preserve constants
    x = np.log1p(d)
    x = (x-x.mean())/x.std() if x.std() else np.zeros(n)
    xd = np.broadcast_to(x[:,None], s.shape)
    base = [np.ones_like(s), s, s**2, s**3, s**4, s**5]
    menu = [(f'poly{deg}', list(range(1,deg+1)), 'flex') for deg in (1,2,3,4,5)]
    for q in SPLINES:
        knots = np.r_[np.zeros(4), np.arange(1,q+1)/(q+1), np.ones(4)]
        values = BSpline.design_matrix(s[:,0], knots, 3).toarray()[:,1:]
        # First basis omitted, redundant with intercept; last basis is the right endpoint.
        mat = np.zeros((n,3,values.shape[1]))
        mat[:,0,:] = values
        mat[:,2,-1] = 1
        menu.append((f'spline{q}',list(range(len(base),len(base)+mat.shape[-1])),'flex'))
        base.extend(np.moveaxis(mat, -1, 0))
    shift = len(base)
    # Include graph feature menus with linear submodels and richer interactions/curvature.
    extra = [s2, xd, xd*s, xd*s2, np.log1p(ds*s), np.log1p(ds*(1-s)), s2**2, s*s2, xd**2, xd*s*s]
    base.extend(extra)
    for tag, inds in [('twohop',[1,shift]), ('degree',[1,shift+1,shift+2]),
                      ('hop_degree',[1,shift,shift+1,shift+2,shift+3]),
                      ('rich_linear',[1,*range(shift,shift+6)]), ('rich_curve',[1,2,3,*range(shift,shift+10)])]:
        menu.append((tag,inds,'rich'))
    mats = np.stack(base, axis=-1)
    return mats[:,0,:], mats[:,1,:].mean(axis=0), mats[:,2,:].mean(axis=0), menu


def grams(X, Y):
    xy = np.column_stack((X,Y))
    return xy.T @ xy


def ridge_path(g, p, alphas):
    """One small batched eigensolve for all arms/folds and ridge penalties."""
    n = g[...,0,0][...,None]
    summ = g[...,0,1:p]/n
    target = g[...,0,p:]/n
    cov = g[...,1:p,1:p]/n[...,None] - summ[..., :,None]*summ[...,None,:]
    cross = g[...,1:p,p:]/n[...,None] - summ[..., :,None]*target[...,None,:]
    var = np.diagonal(cov,axis1=-2,axis2=-1)
    scale = np.sqrt(np.maximum(var,RANK_RTOL))
    keep = var > RANK_RTOL
    fac = keep/scale
    gram = cov * fac[..., :,None] * fac[...,None,:]
    val, vec = np.linalg.eigh(gram)
    pc = vec.swapaxes(-1,-2) @ (cross*fac[...,None])
    for alpha in alphas:
        if alpha == 0 and (not keep.all() or np.min(val) <= RANK_RTOL):
            continue
        b = (vec @ (pc / (np.maximum(val,0.)[...,None]+alpha))) * fac[...,None]
        c = target - (summ[...,None,:] @ b)[...,0,:]
        yield alpha, np.concatenate((c[...,None,:],b),axis=-2)


def cv_features(z, s, s2, d, folds, y):
    z = np.asarray(z,dtype=bool)  # use true masks for fitted factual predictions
    ny = y.shape[1]
    n = len(z)
    if any(np.count_nonzero(z == arm) == np.count_nonzero((z == arm) & (folds == k))
           for arm in range(2) for k in range(NF)):
        return {k:fail(ny, 'missing_training_arm') for k in ('flex','rich')}
    X, x0, x1, menu = feature_menu(s, s2, d, z)
    p = X.shape[1]
    held = np.array([[grams(X[(z == a)&(folds == f)],y[(z == a)&(folds == f)]) for f in range(NF)] for a in range(2)])
    tot = held.sum(axis=1)
    train = tot[:,None,:,:] - held
    ss = np.diagonal(tot[:,p:,p:], axis1=1, axis2=2).sum(axis=0)
    best = {'flex':{}, 'rich':{}}
    y_ix = np.arange(p,p+ny)
    for fam, idx, role in menu:
        columns = [0,*idx]
        # The unregularized linear/low-order fits are important reference candidates.
        alphas = ((0.,) + ALPHAS) if fam in ('poly1','poly2','poly3','twohop','degree','hop_degree') else ALPHAS
        # Compute both arms; reject incomplete candidates. Select the same feature menu/penalty for both.
        g = np.concatenate((tot[:, None],train),axis=1)[:,:,columns,:][:,:,:,columns+y_ix.tolist()]
        covtest = held[:,:,columns,:][:,:,:,columns]
        crosstest = held[:,:,columns,p:]
        for alpha, allcoef in ridge_path(g,len(columns),alphas):
            coef, b = allcoef[:,0], allcoef[:,1:]
            score = np.maximum(ss + np.sum(b*(covtest@b-2*crosstest),axis=(0,1,2)),0.)/n
            for target in (('flex','rich') if role == 'flex' else ('rich',)):
                for j, c in enumerate(score):
                    prev = best[target].get(j)
                    if prev is None or c < prev[0] - TIE_ATOL - TIE_RTOL*abs(prev[0]):
                        best[target][j] = (c, fam, alpha, columns, coef[0][:,j], coef[1][:,j])
    out = {}
    for k, dic in best.items():
        est, score, pen = np.full(ny,np.nan), np.full(ny,np.nan), np.full(ny,np.nan)
        fams = np.full(ny,'',dtype=object)
        pred = np.full_like(y,np.nan)
        for j, (score[j], fams[j], pen[j], col, b0, b1) in dic.items():
            est[j] = x1[col]@b1 - x0[col]@b0
            pred[~z,j] = X[np.ix_(~z,col)]@b0
            pred[z,j] = X[np.ix_(z,col)]@b1
        out[k] = make_fit(est, np.where(fams != '', 'ok','no_cv_candidate'), factual=pred, cv_mse=score, family=fams, alpha=pen)
    return out
