#!/usr/bin/env python3
"""Pure response-only estimators. No unqueried target responses are arguments."""
import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.special import expit, logit
from sklearn.cluster import KMeans
from sklearn.utils.extmath import randomized_svd


def strata_of(x, h):
    return np.array_split(np.argsort(x.mean(axis=0), kind='stable'), h)


def quotas(sizes, b):
    ideal = b * sizes / sizes.sum()
    n = ideal.astype(int)
    n[np.argsort(-(ideal - n), kind='stable')[:b-n.sum()]] += 1
    assert (n > 0).all() and (n <= sizes).all()
    return n


def draw(groups, priority, b):
    n = quotas(np.array([len(g) for g in groups]), b)
    return tuple(g[np.argsort(priority[g])[:k]] for g, k in zip(groups, n))


def weights(x, groups, query, alpha):
    """Return linear weights and the deterministic offset for five scores.

    Output row order: mean, source-mean difference, same-sample AIPW,
    deleted-residual (JACK), random-panel supervised ridge.
    x has one row per source model; y will have one row per target model.
    """
    s = np.concatenate(query)
    b = len(s)
    t = x[:, s].T.copy()
    xc = t - t.mean(axis=0)
    K = xc @ xc.T
    K.flat[::b+1] += alpha
    ch = cho_factor(K)
    inv = cho_solve(ch, np.eye(b))
    E = alpha * inv - np.full((b,b), 1/b)  # I - H, intercept unpenalized
    d = E.diagonal()
    assert (d > 0).all()
    hdiag = 1-d
    N = x.shape[1]
    w = np.zeros((5,b))
    offset = np.zeros(5)
    j = 0
    for g, q in zip(groups, query):
        L, k = len(g), len(q)
        ix = np.arange(j, j+k)
        j += k
        # Add the observed-mean contribution without overwriting weights
        # induced on this stratum by corrections for preceding strata.
        w[:4, ix] += L/(N*k)
        if L == k:
            continue
        rem = L-k
        tot = x[:, g].sum(axis=1) if len(groups)>1 else x.sum(axis=1)
        ravg = (tot - t[ix].sum(axis=0))/rem
        h = 1/b + cho_solve(ch, xc @ (ravg - t.mean(axis=0)))
        # mean in-sample forecast for this stratum: mean rows of I-E
        gap = h + E[ix].mean(axis=0)
        gap[ix] -= 1/k
        w[2] += rem/N * gap
        w[3] += rem/N * (gap + ((hdiag[ix]-h[ix])/d[ix]) @ E[ix]/k)
        offset[1] += (tot.mean() - L*t[ix].mean())/N
    w[4], offset[4] = score_ridge(x,x.mean(axis=1),s,alpha)
    return w, offset


def score_ridge(x, truth, s, alpha):
    # Regress source unqueried scores on their selected responses; add exact observed part.
    n = len(s)
    N = x.shape[1]
    z = x[:,s]
    zm = z.mean(axis=0)
    Z = z-zm
    target = truth*N-z.sum(axis=1)  # unobserved correct count
    A = Z.T @ Z
    A.flat[::n+1] += alpha
    v = cho_solve(cho_factor(A), Z.T @ target)
    return (1+v)/N, (target.mean()-zm@v)/N


def anchors(features, b, seed):
    km = KMeans(n_clusters=b, n_init=2, max_iter=40, random_state=seed).fit(features)
    # Distinct real representatives, even if some centroids coincide.
    # Assignment weights are cluster frequencies of fitted k-means.
    dist = km.transform(features)
    s = []
    avail = np.ones(len(features), bool)
    for j in range(b):
        d = np.where(avail, dist[:,j], np.inf)
        i = int(np.argmin(d))
        s.append(i)
        avail[i]=False
    return np.array(s), np.bincount(km.labels_, minlength=b)/len(features)


def response_embedding(x, seed):
    t = x-x.mean(axis=0)
    t /= np.maximum(np.linalg.norm(t,axis=0), 1e-12)
    _, s, v = randomized_svd(t, n_components=min(16, x.shape[0]-1), n_iter=3,
                             random_state=seed)
    return np.ascontiguousarray(v.T*s)


def irt_fit(x, seed):
    """CPU MIRT adaptation: fix source abilities via SVD, ridge logistic item fits."""
    n, N = x.shape
    U, _, _ = randomized_svd(x-x.mean(axis=0), n_components=3, n_iter=4, random_state=seed)
    a = np.c_[np.ones(n), U*np.sqrt(n)]
    pairs = (a[:,:,None]*a[:,None,:]).reshape(n,16)
    lam = np.array([1.,5.,5.,5.])
    v = np.zeros((N,4))
    v[:,0] = logit((x.sum(axis=0)+.5)/(n+1.0))
    for _ in range(16):
        p = expit(a @ v.T)
        w = p*(1-p)
        G = (x-p).T @ a - v*lam
        H = (w.T @ pairs).reshape(N,4,4) + np.diag(lam)
        step = np.linalg.solve(H, G[:,:,None])[:,:,0]
        v += step/np.maximum(1, np.linalg.norm(step,axis=1,keepdims=True))
    return v


def irt_predict(v, s, y):
    coef = v[s,1:]
    b = len(s)
    theta = np.zeros((len(y),3))
    pairs=(coef[:,:,None]*coef[:,None,:]).reshape(b,9)
    for _ in range(18):
        p = expit(theta @ coef.T + v[s,0])
        H = ((p*(1-p))@pairs).reshape(len(y),3,3) + np.eye(3)
        G = (y-p)@coef-theta
        step = np.linalg.solve(H, G[:,:,None])[:,:,0]
        theta += step/np.maximum(1,np.linalg.norm(step,axis=1,keepdims=True))
    total = expit(theta @ v[:,1:].T + v[:,0]).sum(axis=1)
    seen = expit(theta @ coef.T + v[s,0]).sum(axis=1)
    return (total - seen + y.sum(axis=1))/len(v)


def fit_panels(x, budgets, seed):
    """Only source rows enter panel construction or the blend calibration."""
    r = np.random.default_rng(seed)
    seeds = r.integers(2**31,size=3+3*len(budgets))
    emb = response_embedding(x, int(seeds[0]))
    va = irt_fit(x, int(seeds[1]))
    order = r.permutation(len(x))
    cut = max(6, len(x)//5)
    val, build = x[order[:cut]],x[order[cut:]]
    vi = irt_fit(build, int(seeds[2]))
    panels = {}
    for j,b in enumerate(budgets):
        sa,wa = anchors(emb,b,int(seeds[3+3*j]))
        si,wi = anchors(va,b,int(seeds[4+3*j]))
        sc,wc = anchors(vi,b,int(seeds[5+3*j]))
        p = irt_predict(vi,sc,val[:,sc]); anchor = val[:,sc]@wc
        d = anchor-p
        # Exact least-squares blend over alpha in [0,1].
        blend = float(np.clip(np.dot(d,val.mean(axis=1)-p)/max(d@d,1e-16),0,1))
        rr, ro = score_ridge(x,x.mean(axis=1),sa,10.)
        panels[b]=(sa,wa,rr,ro,si,wi,blend)
    return va, panels
