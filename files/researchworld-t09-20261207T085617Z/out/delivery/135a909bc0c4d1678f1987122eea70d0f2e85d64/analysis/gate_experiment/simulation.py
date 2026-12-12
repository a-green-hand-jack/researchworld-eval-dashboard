"""One-wave simulated experiments; oracle information enters only the scorer."""
import hashlib
import numpy as np
from .design import tail_draw, realized_support, ramp
from .estimators import FIXED, CANDIDATES, PredictionCV, build_features, fixed_fits, unit_calibration
from .graphs import rng

CURVATURE = (0.,.0875,.175,.35)
NOISE = (.25,.5,1.,2.)
RHO = .5


def dgps(spec, design_name):
    scenarios = ['affine_truth', 'cubic_truth', 'no_spill', 'tail_pooled']
    if spec.get('stress'):
        scenarios += ['even_curvature', 'two_step', 'cubic_correlated']
    if spec.get('degree_slopes') and design_name == 'node':
        scenarios += ['slope_plus', 'slope_minus']
    return scenarios


def pairs(spec, design_name):
    scenarios = ['pooled', 'gated']
    if spec['family'] == 'public' and design_name == 'node':
        scenarios += ['high', 'uniform']
    return scenarios


def scenarios(graph, z, k, s, t, names):
    direct = .3*(z-.5)
    affine = direct+.35*s
    cubic = direct+.35*s**3
    options = {
        'affine_truth': affine,
        'cubic_truth': cubic,
        'no_spill': direct,
        'tail_pooled': affine+.7*ramp(k,graph.d),
        'even_curvature': cubic+.2*(s*s-1),
        'two_step': direct+.35*t,
        'cubic_correlated': cubic,
        'slope_plus': direct+.5*(.7+.5*graph.q)*s,
        'slope_minus': direct+.5*(.7-.5*graph.q)*s,
    }
    return np.column_stack([options[n] for n in names])


def truths(graph, names):
    zero = np.zeros(graph.n, dtype=int)
    one = np.ones(graph.n, dtype=int)
    a = scenarios(graph, zero, zero, -one, -one, names)
    b = scenarios(graph, one, graph.d, one, one, names)
    return np.mean(b-a,axis=0)


def _wave_signature(z, y, folds):
    h = hashlib.sha256()
    for v, dtype in ((z, 'u1'), (y, '<f8'), (folds, 'u1')):
        h.update(np.asarray(v,dtype=dtype).tobytes())
    return h.hexdigest()


def score_fixed(w, zmu, true, sigma2, estimates):
    b = w @ zmu - true[None,:]
    err = estimates-true[None,:]
    return b, sigma2, b**2+sigma2,err


def replay(design, phase, spec, rid):
    """Return one case and its loss, support, fit, CV, and tail rows."""
    graph = design.graph
    key = dict(graph=graph.name, design=design.name, replay=rid)
    z,k = design.draw(phase,rid)
    s = 2*k/graph.d-1
    t = (graph.a @ s)/graph.d
    eps = rng(phase,graph.key,rid,'xi').standard_normal(graph.n)
    folds = rng(phase,graph.key,rid,'folds').permutation(graph.n)%5
    features = build_features(z,s,t,graph.q)
    fits, ipw_events = fixed_fits(design,z,k,features)
    cv = PredictionCV(z,s,t,graph.q,features,folds)
    names = dgps(spec,design.name)
    mu = scenarios(graph,z,k,s,t,names)
    y = mu+eps[:,None]
    true = truths(graph,names)
    W = np.stack([fits[a].w for a in FIXED])
    variance = np.repeat(np.einsum('ij,ij->i',W,W)[:,None], len(names), axis=1)
    if 'cubic_correlated' in names:
        u = names.index('cubic_correlated')
        # B = D^{-1/2} A. Independent row-normal marginal residual variance 1.
        eta = rng(phase,graph.key,rid,'eta').standard_normal(graph.n)
        y[:,u] = mu[:,u]+np.sqrt(1-RHO)*eps+np.sqrt(RHO)*(graph.a@eta)/np.sqrt(graph.d)
        bt = (graph.a @ (W/np.sqrt(graph.d)).T).T
        variance[:,u] = (1-RHO)*variance[:,u]+RHO*np.einsum('ij,ij->i',bt,bt)
    estimates = W @ y
    fits_cv = cv.fit_many(y)
    bias, var, integrated, err = score_fixed(W,mu,true,variance,estimates)
    loss, detail, tails, curves = [], [], [], []
    for j,name in enumerate(names):
        cv_est, cv_choice, cv_mse, scores = fits_cv[j]
        wave_digest = _wave_signature(z,y[:,j],folds)
        for i,a in enumerate(FIXED):
            f = fits[a]
            loss.append(dict(**key,dgp=name,method=a,wave_sha256=wave_digest,truth=float(true[j]),
                             estimate=float(estimates[i,j]), error=float(err[i,j]), rank=f.rank,
                             columns=f.columns, contrast_residual=f.residual, condition=f.condition,
                             fallback=f.fallback, native=f.fallback=='native', conditional_bias=float(bias[i,j]),
                             noise_var=float(var[i,j]), conditional_mse=float(integrated[i,j]),
                             cv_choice=None, cv_mse=None))
        loss.append(dict(**key,dgp=name,method='cv_plugin',wave_sha256=wave_digest,truth=float(true[j]),estimate=cv_est,
                         error=float(cv_est-true[j]), rank=None, columns=None, contrast_residual=None, condition=None,
                         fallback='native', native=True, conditional_bias=None, noise_var=None, conditional_mse=None,
                         cv_choice=cv_choice,cv_mse=cv_mse))
        detail.append(dict(**key,dgp=name, choice=cv_choice,mse=scores.tolist()))
    for name in pairs(spec,design.name):
        shift, row = tail_draw(design,z,k,name)
        gap = design.exact_overlap_floor(name)['gap']
        if name == 'pooled':
            pair_est, pair_i, pair_mse, pair_scores = fits_cv[names.index('tail_pooled')]
        elif row['no_activation']:
            # Same observable data and fold IDs: a deterministic fit can be
            # reused after an exact input-equality check (as in fit_many).
            assert np.array_equal(y[:,0]+shift,y[:,0])
            pair_est, pair_i, pair_mse, pair_scores = fits_cv[0]
        else:
            pair_est = pair_i = pair_mse = pair_scores = None
        base_est, base_i, base_mse, base_scores = fits_cv[0]
        if row['no_activation']:
            assert np.array_equal(y[:,0]+shift,y[:,0]) and pair_i == base_i
            assert np.isclose(pair_est,base_est,atol=1e-10,rtol=1e-12)
            assert np.allclose(pair_scores,base_scores,atol=1e-12,rtol=1e-12)
        tails.append(dict(**key,pair=name,gap=gap,**row,floor_draw=gap**2*row['overlap']/4,
                          blind_cv_estimate_diff=(float(pair_est-base_est) if row['no_activation'] else None),
                          blind_cv_mse_diff=(float(pair_mse-base_mse) if row['no_activation'] else None),
                          blind_cv_choice_equal=(pair_i==base_i if row['no_activation'] else None)))
    fa,fc = [fits[a] for a in ('affine','cubic')]
    threshold_native = fa.fallback==fc.fallback=='native' and fa.rank==3 and fc.rank==5
    native_a = native_b = orthog = resid_s2_sd = resid_s3_sd = formula_error = None
    if threshold_native:
        x1 = features['affine'][0]
        x3,c3 = features['cubic']
        native_a,native_b,orthog,u,r = unit_calibration(x1,x3,c3,fa.w,fc.w)
        resid_s2_sd,resid_s3_sd = np.sqrt(np.mean(u**2,axis=0))
        qr,re = np.linalg.qr(u,mode='reduced')
        vq = np.linalg.solve(re.T,r)
        formula_error = float(max(abs(native_b - vq@vq)/(1+native_b), abs(orthog)/(1+native_b),
                                  abs(float(bias[FIXED.index('affine'),names.index('cubic_truth')])**2
                                      - .35**2*native_a)/(1+.35**2*native_a)))
        if formula_error > 1e-8:
            raise ArithmeticError(f'Residualized nested formula {formula_error}: {key}')
    w = fa.w
    bias_contrib_plus = bias_contrib_minus = None
    if fa.fallback == 'native':
        signed = np.bincount(graph.degree_bin,weights=w*s/2,minlength=4).tolist()
        sq = np.bincount(graph.degree_bin,weights=w*w,minlength=4)/ (w @ w)
        gram_share = np.bincount(graph.degree_bin,weights=1/graph.d,minlength=4)/(1/graph.d).sum()
        if abs(sum(signed)-1) > 1e-8:
            raise ArithmeticError('Native degree shares do not sum to 1')
        if 'slope_plus' in names:
            b_exact = .5*((w*s/2) @ graph.q-graph.q.mean())
            assert abs(bias[FIXED.index('affine'),names.index('slope_plus')]-b_exact) < 1e-8
            assert abs(bias[FIXED.index('affine'),names.index('slope_minus')]+b_exact) < 1e-8
            delta_a = w*s/2-1/graph.n
            bias_contrib_plus = np.bincount(graph.degree_bin,weights=delta_a*(.7+.5*graph.q),minlength=4).tolist()
            bias_contrib_minus = np.bincount(graph.degree_bin,weights=delta_a*(.7-.5*graph.q),minlength=4).tolist()
            assert abs(sum(bias_contrib_plus)-b_exact) < 1e-8 and abs(sum(bias_contrib_minus)+b_exact) < 1e-8
        squared, gram_share = sq.tolist(), gram_share.tolist()
    else:
        signed = squared = gram_share = None
    if spec.get('curvature'):
        # Export the sufficient weight ledger and each grid endpoint; multiple
        # g,sigma evaluations reuse the same assignment and standardized noise.
        w2 = np.stack((fa.w,fc.w))
        b0 = w2 @ (.3*(z-.5)+.35*s)-1
        slope = w2 @ (s**3-s)
        iw = np.einsum('ij,ij->i',w2,w2)
        ew = w2 @ eps
        for g in CURVATURE:
            b = b0+g*slope
            for sig in NOISE:
                er = b+sig*ew
                vv = sig**2*iw
                risk = b**2+vv
                curves.append(dict(**key,g=g,sigma=sig,affine_bias=float(b[0]),cubic_bias=float(b[1]),
                                   affine_var=float(vv[0]),cubic_var=float(vv[1]),affine_risk=float(risk[0]),
                                   cubic_risk=float(risk[1]),affine_error=float(er[0]),cubic_error=float(er[1])))
    support = dict(**key,**realized_support(design,z,k,s),**ipw_events,threshold_native=threshold_native,
                   native_A=native_a,native_B=native_b,orthogonality=orthog,nested_relative_error=formula_error,
                   resid_s2_sd=resid_s2_sd,resid_s3_sd=resid_s3_sd,
                   affine_noise_sd=float(np.linalg.norm(fa.w)),cubic_noise_sd=float(np.linalg.norm(fc.w)),
                   degree_signed_share=signed,degree_squared_share=squared,degree_gram_share=gram_share,
                   degree_bias_plus=bias_contrib_plus,degree_bias_minus=bias_contrib_minus)
    return dict(loss=loss,cv=detail,tail=tails,support=[support],curve=curves)
