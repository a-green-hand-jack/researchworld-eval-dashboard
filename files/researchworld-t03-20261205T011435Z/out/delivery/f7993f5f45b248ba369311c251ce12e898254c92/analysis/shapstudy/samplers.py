"""Fixed booked coalition-cap estimators and selectors; all use the same finite game."""
from dataclasses import dataclass
from functools import lru_cache
from math import comb
import warnings

import numpy as np
from scipy.optimize import brentq
from scipy.special import log_ndtr
import shap

from .game import popcount

PAIRS = (2, 8, 24)
METHODS = ('antithetic', 'kernel_default', 'kernel_wls', 'leverage', 'rank_independent')
K = 3
ALPHA = .1
KERNEL_L1 = 'num_features(10)'


@dataclass
class Attempt:
    phi: np.ndarray
    requested_masks: int
    unique_masks: int
    predictor_rows: int
    reused_masks: int = 0
    skipped_masks: int = 0
    active_fields: int | None = None
    design_rank: int | None = None
    warnings: str = ''
    scores: dict | None = None
    directions: np.ndarray | None = None


def booked(d, pairs):
    return 2+2*(d-1)*pairs


def quantum(scale):
    # Score-unit floating tolerance for ties, zeros, and empirical SE floor.
    return 1e-9*max(1.0,scale)


def quantize(phi, q):
    return np.rint(np.asarray(phi)/q).astype(np.int64)


def ranks(phi, q):
    return np.argsort(-np.abs(quantize(phi,q)),kind='stable')


def displays(phi, q):
    signed = quantize(phi,q)
    top = np.sort(np.argsort(-np.abs(signed),kind='stable')[:K])
    return tuple((int(i),int(np.sign(signed[i]))) for i in top)


def display_codes(phi,q):
    # Base 4 codes: absent=0, negative=1, zero=2, positive=3. Coordinates are original field indices.
    ans = u = 0
    for i,s in displays(phi,q):
        ans |= (s+2)<<(2*i)
        u |= 1<<i
    return ans,u


def verification(phi, se, q):
    """Goldwasser–Hooker fixed-sample membership comparisons on magnitudes.

    Same comparisons as test_top_k_set/test_for_max with alpha=.1. Evaluate the
    Gaussian tail ratio in log space; zero SEs get the prespecified numerical floor.
    """
    ix = ranks(phi,q); top, bot = ix[:K], ix[K:]
    m = np.abs(phi)
    # If exact arithmetic differs infinitesimally from the deterministic quantized order,
    # a tied/reversed comparison is not evidence to accept.
    a = np.maximum(np.asarray(se),q)**2
    ai, aj = a[top,None], a[None,bot]
    xi, xj = m[top,None], m[None,bot]
    t_num = (xi-xj)/np.sqrt(ai+aj)
    mu = (xi*aj+xj*ai)/(ai+aj)
    denom_cut = np.broadcast_to(m[bot[0]], mu.shape)
    z = np.maximum(0,(denom_cut-mu)*np.sqrt(ai+aj)/ai)
    z[:,0] = 0.0
    lp = log_ndtr(-t_num) - log_ndtr(-z)
    p = min(1.,float(np.exp(min(0,np.max(lp)))))
    min_direction = float(np.min(m[top]/np.sqrt(a[top])))
    return p, bool(p<ALPHA), bool(p<ALPHA and min_direction>1.), min_direction


def _pair_scores(pair_phi, phi, q):
    p,d = pair_phi.shape
    top_order = ranks(phi,q)
    top,bot = top_order[:K],top_order[K:]
    # Raw, not quantized magnitudes determine numerical margins; guard order inversions at ties.
    a = np.abs(phi)
    raw = max(0.,min((np.min(a[top])-np.max(a[bot]))/2,np.min(a[top])))
    se = np.std(pair_phi,axis=0,ddof=1)/np.sqrt(p)
    pooled = display_codes(phi,q)[0]
    halves = [display_codes(h.mean(axis=0),q)[0] for h in np.split(pair_phi,2)]
    # A zero candidate retains a distinct zero symbol but provides no strict directional margin.
    sign = np.sign(quantize(phi,q)[top])
    direct = pair_phi[:,top]*sign[None,:]
    offs = pair_phi[:,None,bot]
    varsets = [direct, (direct[:,:,None]-offs).reshape(p,-1), (direct[:,:,None]+offs).reshape(p,-1)]
    con = np.concatenate(varsets,axis=1)
    z = con.mean(axis=0)/np.maximum(con.std(axis=0,ddof=1)/np.sqrt(p),q)
    pv,g,g_signed,direction = verification(phi,se,q)
    return dict(split_half=pooled==halves[0]==halves[1], half1=halves[0], half2=halves[1],
                raw_margin=float(raw), max_se_margin=float(raw/max(q,np.max(se))),
                min_contrast=float(np.min(z)), rank_p=pv, rank_verified=g, rank_signed=g_signed,
                rank_direction=direction)


def antithetic(game,pairs,seed,q):
    rng = np.random.default_rng(seed)
    d = game.d
    orders = np.stack([rng.permutation(d) for _ in range(pairs)])
    orders = np.stack((orders,orders[:,::-1]),axis=1)
    path = np.concatenate((np.zeros((pairs,2,1),dtype=np.int32),np.cumsum(1<<orders,axis=-1)),axis=-1)
    g = game.values(path.ravel()).reshape(pairs,2,d+1)
    m = np.diff(g,axis=-1)
    p_phi = np.take_along_axis(m,np.argsort(orders,axis=-1),axis=-1).mean(axis=1)
    phi = p_phi.mean(axis=0)
    cap = booked(d,pairs)
    return Attempt(phi,cap,game.masks_seen,game.rows,cap-game.masks_seen,
                   active_fields=d,scores=_pair_scores(p_phi,phi,q),directions=p_phi)


class _OfflineKernel(shap.KernelExplainer):
    """Only replace model evaluation by exact *same-game* offline coalition lookup.

    Original SHAP code selects active fields, masks, weights, and solves both variants.
    The uncached timing path calls unmodified `shap.KernelExplainer`.
    """
    def __init__(self, game):
        self.values = game.cache
        def endpoints(mat):
            if len(mat)==len(game.b): return np.full(len(mat), self.values[0])
            if len(mat)==1: return np.array([self.values[game.full]])
            raise RuntimeError('unexpected KernelSHAP endpoint input')
        super().__init__(endpoints,game.b,link='identity')

    def run(self):
        ids = self.maskMatrix[:self.nsamplesAdded].astype(np.int32) @ (1<<self.varyingInds)
        self.ey[:self.nsamplesAdded,0] = self.values[ids]
        self.nsamplesRun = self.nsamplesAdded


def kernel(game,pairs,seed,q, default):
    cap = booked(game.d,pairs)
    rows = [0]
    def charged(mat):
        rows[0] += len(mat)
        return np.concatenate([game.score(mat[i:i+4096]) for i in range(0,len(mat),4096)])
    np.random.seed(seed % 2**32)  # pinned SHAP internally uses NumPy's legacy global RNG
    try:
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter('always')
            if game.cache is None: explainer = shap.KernelExplainer(charged,game.b,link='identity')
            else: explainer = _OfflineKernel(game)
            phi = explainer.shap_values(game.x[None,:],nsamples=cap-2,
                                        l1_reg=KERNEL_L1 if default else 0,silent=True)[0]
    except Exception as e:
        # Preserve code errors separately at orchestration; attach work already charged.
        e.predictor_rows = rows[0]
        raise
    ns = getattr(explainer,'nsamplesAdded',0)
    active = explainer.M
    n = ns+2
    pay = 1+(ns+1)*len(game.b)
    if game.cache is None and pay!=rows[0]:
        raise RuntimeError(f'KernelSHAP predictor row accounting mismatch: {pay} != {rows[0]}')
    return Attempt(phi,cap,n,pay,skipped_masks=cap-n,active_fields=active,
                   warnings=' | '.join(sorted(set(str(w.message) for w in captured))))


def _round_pairs(expect, max_count, target):
    # Symmetric largest-remainder per-size allocation. Middle size counts PAIRS, not masks.
    n = len(expect)+1
    k = np.arange(1,n//2+1)
    vv = np.asarray(expect[:len(k)],dtype=float).copy()
    cc = np.asarray(max_count[:len(k)],dtype=int).copy()
    if n%2==0: vv[-1] /= 2; cc[-1] //= 2
    rounded = np.floor(vv+1e-10).astype(int)
    left = target-int(rounded.sum())
    for j in sorted(range(len(k)),key=lambda j:(-(vv[j]-rounded[j]),j)):
        if left<=0: break
        if rounded[j]<cc[j]: rounded[j]+=1; left-=1
    if left!=0: raise RuntimeError('allocation does not fill fixed budget')
    return rounded


@lru_cache(maxsize=32)
def leverage_allocation(d, cap):
    k = np.arange(1,d)
    counts = np.array([comb(d,int(s)) for s in k],dtype=int)
    target = min(cap,1<<d)-2
    if target==counts.sum(): exp = counts
    else:
        c = brentq(lambda c:np.minimum(counts,c).sum()-target,0,float(counts.max()))
        exp = np.minimum(counts,c)
    return _round_pairs(exp,counts,target//2),counts


@lru_cache(maxsize=16)
def _mask_catalogue(d):
    """Non-exponential in d in a general implementation; d is at most 20 in this audit.

    For d<=12, up-front size-indexed lists amortize tiny enumerable spaces. For higher d
    `leverage` uses direct random subsets and duplicate rejection, never a 2**d universe.
    """
    full = (1<<d)-1
    m = np.arange(1,full,dtype=np.int32)
    sz = popcount(m)
    return {s:m[(sz==s)&((m&(1<<(d-1))!=0) if 2*s==d else True)] for s in range(1,d//2+1)}


def _draw_subset_masks(d, k, count, rng):
    if d<=12:
        return rng.choice(_mask_catalogue(d)[k],size=count,replace=False)
    mid = 2*k==d
    # Small dense strata are generated exactly without rejection near saturation.
    n = d-int(mid); s = k-int(mid); loose = (1<<(d-1)) if mid else 0
    if count*2>=comb(n,s):
        from itertools import combinations
        universe = np.array([loose+sum(1<<i for i in c) for c in combinations(range(n),s)],dtype=np.int32)
        return rng.choice(universe,size=count,replace=False)
    seen = {}
    while len(seen)<count:
        draw = rng.random((2*(count-len(seen)),n)).argpartition(s-1,axis=1)[:,:s]
        masks = loose+np.sum(1<<draw,axis=1)
        for mask in masks:
            seen[int(mask)] = None
            if len(seen)==count: break
    return np.array(list(seen),dtype=np.int32)


def leverage_design(d,cap,seed):
    rng = np.random.default_rng(seed)
    allocation,counts = leverage_allocation(d,cap)
    full = (1<<d)-1
    m = []; w = []
    for k,n in enumerate(allocation,1):
        if n==0: continue
        masks = _draw_subset_masks(d,k,int(n),rng)
        m.extend(masks); m.extend(masks^full)
        prob = n*(2 if 2*k==d else 1)/counts[k-1]
        w.extend([1/(prob*counts[k-1]*k*(d-k))]*(2*n))
    return np.asarray(m,dtype=np.int32),np.asarray(w,dtype=np.float64)


def leverage(game,pairs,seed,q):
    d = game.d
    cap = booked(d,pairs)
    masks,weights = leverage_design(d,cap,seed)
    v = game.values(np.r_[0,masks,game.full])
    X = (masks[:,None]&(1<<np.arange(d))!=0).astype(np.float64)
    size = X.sum(axis=1)
    full_slope = (v[-1]-v[0])/d
    sw = np.sqrt(weights)
    a = sw[:,None]*(X-size[:,None]/d)
    b = sw*(v[1:-1]-v[0]-size*full_slope)
    phi,_,rank,_ = np.linalg.lstsq(a,b,rcond=None)
    return Attempt(phi+full_slope,cap,game.masks_seen,game.rows,skipped_masks=cap-game.masks_seen,
                   active_fields=d,design_rank=int(rank))


def rank_independent(game,pairs,seed,q):
    """Independent per-feature permutations; common fixed finite background for each marginal.

    A fixed-cap version of the Goldwasser–Hooker set-verification test (not their
    adaptive resampling). Under the smallest cap, m=1 is insufficient to fit variances;
    the candidate is still recorded but neither verifier can accept.
    """
    d = game.d; cap = booked(d,pairs)
    n = (cap-2)//(2*d)
    rng = np.random.default_rng(seed)
    ranks = rng.random((n,d,d))
    # Axis 1 is selected field, axis 2 is the independent order for that field.
    idx = np.arange(d)
    size = np.einsum('nki,i->nk',ranks < ranks[:,idx,idx,None],1<<idx,dtype=np.int64)
    masks = np.stack([size,size|(1<<idx)],axis=0)
    val = game.values(np.r_[0,masks.ravel(),game.full])[1:-1].reshape(2,n,d)
    diff = val[1]-val[0]
    phi = diff.mean(axis=0)
    if n>=2:
        pv,g,g_signed,z = verification(phi,diff.std(axis=0,ddof=1)/np.sqrt(n),q)
    else:
        pv,g,g_signed,z = np.nan,False,False,np.nan
    use = 2+2*n*d
    return Attempt(phi,cap,game.masks_seen,game.rows,reused_masks=use-game.masks_seen,skipped_masks=cap-use,
                   active_fields=d,scores=dict(rank_p=pv,rank_verified=g,rank_signed=g_signed,rank_direction=z,independent_draws_per_field=n),directions=diff)


def explain(method,game,pairs,seed,q):
    if method=='antithetic': return antithetic(game,pairs,seed,q)
    if method=='kernel_default': return kernel(game,pairs,seed,q,True)
    if method=='kernel_wls': return kernel(game,pairs,seed,q,False)
    if method=='leverage': return leverage(game,pairs,seed,q)
    if method=='rank_independent': return rank_independent(game,pairs,seed,q)
    raise ValueError(method)
