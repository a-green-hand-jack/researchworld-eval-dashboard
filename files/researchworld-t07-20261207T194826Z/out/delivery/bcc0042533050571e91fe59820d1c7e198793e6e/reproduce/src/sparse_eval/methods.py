"""Scores take source-only state and the ordered k acquired target bits."""
from dataclasses import dataclass

import numpy as np
from scipy.linalg import solve
from sklearn.utils.extmath import randomized_svd

from .data import rng

ALPHAS = (0.01, 0.1, 1.)
LAMBDAS = (0., 0.5, 1.)


@dataclass(frozen=True)
class Draw:
    ids: np.ndarray
    strata: tuple[np.ndarray, ...]
    sizes: tuple[int, ...]
    @property
    def offsets(self):
        return np.cumsum((0, *self.sizes))

    def parts(self, n=2):
        return tuple(np.sort(np.concatenate([
            np.array_split(np.arange(a,b), n)[j] for a,b in zip(self.offsets[:-1],self.offsets[1:])
        ])) for j in range(n))


@dataclass
class Features:
    x: np.ndarray
    mu: np.ndarray
    strata: tuple[np.ndarray, ...]


def features(source, random_state):
    mu = source.mean(axis=0)
    strata = tuple(np.array_split(np.argsort(mu, kind='stable'), 4))
    z = source.astype(np.float64)-mu
    z -= z.mean(axis=1, keepdims=True)
    _, s, v = randomized_svd(z, n_components=min(8, min(z.shape)), random_state=random_state,
                             n_iter=7, flip_sign=True)
    x = np.column_stack((mu, v[s>1e-10].T))
    sd = x.std(axis=0)
    x = (x[:,sd>1e-12]-x[:,sd>1e-12].mean(axis=0))/sd[sd>1e-12]
    return Features(x, mu, strata)


def allocate(strata, k):
    sizes = np.array([len(s) for s in strata])
    if k % 2 or sizes.sum() < k or np.any(sizes < 2):
        raise ValueError('positive even audit budget/support required')
    n = np.full(len(strata), 4 if k >= 4*len(strata) and np.all(sizes>=4) else 2)
    if n.sum() > k or sum(sizes//2)*2 < k:
        raise ValueError('no balanced two-way allocation')
    quota = k*sizes/sizes.sum()
    while n.sum() < k:
        j = np.argmax(np.where(n+2<=sizes, quota-n, -np.inf))
        n[j] += 2
    return tuple(map(int,n))


def draw(strata, k, gen):
    sizes = allocate(strata,k)
    ids = np.concatenate([gen.permutation(s)[:n] for s,n in zip(strata,sizes)])
    return Draw(ids, strata, sizes)


def sample_pair(f, k, *key):
    # Reuse lawful prefixes across k and between SRS and uniform cross-fit.
    d = draw(f.strata,k,rng(*key,'stratified'))
    u = draw((np.arange(f.mu.size),),k,rng(*key,'uniform'))
    return d,u


def strat_mean(y, d):
    return sum(len(h)*y[:,a:b].mean(axis=1) for h,a,b in zip(d.strata,d.offsets[:-1],d.offsets[1:])) / sum(map(len,d.strata))


def difference(g, y, d):
    sampled_g = g[..., d.ids]
    return g.mean(axis=-1)+strat_mean(y-sampled_g,d)


def target_predictor(f, d, y, part, alpha):
    """Batch ridge with intercept, normalized squared-loss penalty, proxy clipping."""
    x = f.x[d.ids[part]]
    center = x.mean(axis=0)
    xc = x-center
    yp = y[:,part]
    yc = yp.mean(axis=1,keepdims=True)
    if x.shape[1] == 0:
        return np.broadcast_to(yc, (len(y),len(f.mu)))
    gram = xc.T@xc
    gram.flat[::len(gram)+1] += len(part)*alpha
    b = solve(gram, xc.T@(yp-yc).T, assume_a='pos')
    return np.clip(b.T@(f.x-center).T+yc, 0., 1.)


def audit_parts(g, y, d, train, audit):
    """Directional contributions per stratum, normalized by total item count later."""
    g = np.broadcast_to(g, (len(y),sum(map(len,d.strata))))
    terms = []
    for h,a,b in zip(d.strata,d.offsets[:-1],d.offsets[1:]):
        t = train[(train>=a)&(train<b)]
        q = audit[(audit>=a)&(audit<b)]
        # Exactly include all observed responses. When h is censused, do not extrapolate.
        sampled = y[:,a:b].sum(axis=1)
        if len(h)==b-a:
            terms.append(sampled)
            continue
        pred_missing = g[:,h].sum(axis=1)-g[:,d.ids[a:b]].sum(axis=1)
        terms.append(sampled+pred_missing+(len(h)-(b-a))*(y[:,q]-g[:,d.ids[q]]).mean(axis=1))
        assert len(t)+len(q)==b-a
    return np.stack(terms,axis=0)


def audit(g, y, d, train, test):
    return audit_parts(g,y,d,train,test).sum(axis=0)/sum(map(len,d.strata))


def focal(f, d, y, alpha, lam, adaptive_alpha=None, *, matched=False, four=False):
    a,b = d.parts()
    all_parts = np.arange(len(d.ids))
    fixed = difference(f.mu,y,d)
    preds = {}
    fits = {}

    def even(ind, penalty):
        key = (tuple(ind),penalty)
        if key not in fits:
            fits[key] = target_predictor(f,d,y,ind,penalty)
        return fits[key]

    def mix(ind, penalty, wt):
        if wt == 0:
            return f.mu
        if wt == 1:
            return even(ind,penalty)
        return wt*even(ind,penalty)+(1-wt)*f.mu

    def matched_family(penalty, wt, suffix):
        ga,gb = mix(a,penalty,wt),mix(b,penalty,wt)
        p,q = audit(ga,y,d,a,b),audit(gb,y,d,b,a)
        preds['strat_crossfit'+suffix] = fixed if wt==0 else (p+q)/2
        if matched:
            preds['same_panel_reuse_half'+suffix] = fixed if wt==0 else (difference(ga,y,d)+difference(gb,y,d))/2
            preds['same_panel_reuse_all'+suffix] = fixed if wt==0 else difference(mix(all_parts,penalty,wt),y,d)
            preds['one_way_audit'+suffix] = p
            preds['reverse_audit'+suffix] = q

    matched_family(alpha,lam,'')
    if matched:
        matched_family(adaptive_alpha,1.,'_adaptive')
    if four:
        total = 0.
        for q in d.parts(4):
            t = np.setdiff1d(all_parts,q,assume_unique=True)
            weights = np.asarray([((a<=q)&(q<b)).sum()/(b-a) for a,b in zip(d.offsets[:-1],d.offsets[1:])])
            total += weights@audit_parts(mix(t,alpha,lam),y,d,t,q)
        preds['strat_crossfit_four'] = total/len(f.mu)
    preds.update(strat_mean=strat_mean(y,d), fixed_mean_diff=fixed)
    return preds


def tune(source, inner, budgets, key, n_draws=8):
    # Tiebreaks: prefer fixed, then smaller adaptive weight, then strongest penalty.
    candidates = [(a,l) for l in LAMBDAS for a in (tuple(reversed(ALPHAS)) if l else (1.,))]
    all_candidates = np.array(candidates)
    losses = {k: np.zeros((2,len(candidates))) for k in budgets}
    n = 0
    for j,(t,v) in enumerate(inner):
        f = features(source[t], rng(*key,'focal-inner-features',j).integers(2**32).item())
        labels = source[v]
        truth = labels.mean(axis=1)
        n += len(v)*n_draws
        for k in budgets:
            for r in range(n_draws):
                for design,d in enumerate(sample_pair(f,k,*key,'inner-panel',j,r)):
                    y = labels[:,d.ids]
                    a,b = d.parts()
                    fits = {}
                    for ci,(alpha,lam) in enumerate(candidates):
                        if lam == 0:
                            p = difference(f.mu,y,d)
                        else:
                            if alpha not in fits:
                                fits[alpha] = (target_predictor(f,d,y,a,alpha),target_predictor(f,d,y,b,alpha))
                            ga,gb = fits[alpha]
                            p = (audit(lam*ga+(1-lam)*f.mu,y,d,a,b)+audit(lam*gb+(1-lam)*f.mu,y,d,b,a))/2
                        losses[k][design,ci] += np.abs(p-truth).sum()
    result = {}
    for k in budgets:
        result[k] = []
        for ls in losses[k]/n:
            best = np.flatnonzero(ls<=ls.min()+1e-14)[0]
            j = np.flatnonzero(all_candidates[:,1]==1.)
            adaptive = j[np.flatnonzero(ls[j]<=ls[j].min()+1e-14)[0]]
            result[k].append(dict(alpha=candidates[best][0], lam=candidates[best][1], adaptive_alpha=candidates[adaptive][0],
                                  candidates=candidates, inner_mae=ls.tolist(), source_validation_predictions=n))
    return result


def source_gram(source):
    x = source.astype(np.float64)
    return x.T@x if source.shape[1]<=2048 else None


def aipw(source, gram, ids, y, *, source_mean=None):
    """Exactly Ridge(alpha=10, intercept) using the dual k×k system."""
    x = source[:,ids].T.astype(np.float64)
    full_mean = source.mean(axis=1) if source_mean is None else source_mean
    raw_gram = gram[np.ix_(ids,ids)] if gram is not None else x@x.T
    rm = raw_gram.mean(axis=0)
    centered = raw_gram - rm[:,None] - rm[None,:] + rm.mean()
    centered.flat[::len(ids)+1] += 10.
    ybar = y.mean(axis=1)
    coef = solve(centered, (y-ybar[:,None]).T, assume_a='pos')
    adj = (x-x.mean(axis=0))@(full_mean-x.mean(axis=0))
    delta = adj@coef
    return ybar+delta, ybar+delta/(1-len(ids)/source.shape[1])


def anchor_dist(source):
    centered = source.astype(np.float32)-source.mean(axis=0, dtype=np.float32)
    length = np.linalg.norm(centered,axis=0)
    np.divide(centered,length,out=centered,where=length>0)
    d = centered.T@centered
    np.clip(d, -1,1,out=d)
    np.subtract(1,d,out=d)
    # Exact Pearson self-distance (undefined correlations for constants stay at 1).
    d.flat[::len(d)+1] = length==0
    return d


def anchor_fit(dist, k, random_state):
    from kmedoids import fasterpam
    result = fasterpam(dist,k,init='random',random_state=random_state,n_cpu=1,max_iter=100)
    ids = np.sort(result.medoids)
    if len(np.unique(ids)) != k:
        raise ValueError('FasterPAM failed exact unique medoid budget')
    lab = np.argmin(dist[ids,:],axis=0)
    w = np.bincount(lab,minlength=k)/len(lab)
    n_iter, n_swap = int(result.n_iter),int(result.n_swap)
    return ids,w,dict(n_iter=n_iter,n_swap=n_swap,loss=float(result.loss),n_zero_weight=int((w==0).sum()))
