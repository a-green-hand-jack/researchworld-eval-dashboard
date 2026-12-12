#!/usr/bin/env python3
"""One-snapshot network experiments, with exact conditional-noise scoring."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import time
import zipfile
import platform

import numpy as np
import scipy
from scipy import sparse, stats, special
from scipy.io import mmread
import networkx as nx

GRAPHS = ('aligned', 'rewired', 'stanford')
DESIGNS = ('iid', 'mixed', 'pure')
DGPS = ('affine', 'cubic', 'tail', 'diffusion')
METHODS = ('diff', 'own', 'lin', 'cub', 'walk', 'ramp', 'ht', 'hajek')
METRICS = ('conditional_error', 'noise_var', 'loo_mse', 'estimate', 'observed_error')
PROBES = ('cubic', 'tail', 'walk')
FWL = ('R', 'D', 'aug_identifiable', 'extra_var', 'nu')
SUPPORT = ('tail_fraction', 'upper_fraction', 'lower_fraction', 'exposed_1', 'exposed_0',
           'none_tail', 'none_high_tail', 'exposure_sd', 'treated_fraction')
SHA = 'b1221e414dbaf3278468f60881bac932e935b8813020157bc6fb3823f5e8720d'
SEED = 807704
GAMMA = .6
SIGMA = 1.


def graph_inputs(path):
    block = np.repeat(np.arange(32), 96)
    rng = np.random.default_rng(SEED)
    a = nx.Graph()
    a.add_nodes_from(range(block.size))
    for j in range(32):
        g = nx.random_regular_graph(46, 96, seed=int(rng.integers(2**31)))
        a.add_edges_from((u+96*j, v+96*j) for u, v in g.edges)
        a.add_edges_from((i+96*j, int(k)+96*((j+1)%32)) for i, k in enumerate(rng.permutation(96)))
    b = a.copy()
    swaps = 8*b.number_of_edges()
    nx.double_edge_swap(b, nswap=swaps, max_tries=20*swaps, seed=SEED+1)
    assert set(dict(a.degree()).values()) == set(dict(b.degree()).values()) == {48}
    with zipfile.ZipFile(path) as f:
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == SHA
        with f.open('socfb-Stanford3.mtx') as inp:
            A = mmread(inp).tocsr()
    # The Matrix Market source is checked after symmetrization/deduplication.
    A = A.maximum(A.T).astype(float)
    A.setdiag(0)
    A.eliminate_zeros()
    A.data.fill(1)
    A.sort_indices()
    assert A.shape == (11586, 11586) and A.nnz == 2*568309
    g = nx.from_scipy_sparse_array(A)
    clusters = nx.community.louvain_communities(g, resolution=4, seed=SEED+2, weight=None)
    pub_block = np.empty(A.shape[0], dtype=int)
    for j, c in enumerate(sorted(clusters, key=min)):
        pub_block[list(c)] = j
    yield 'aligned', nx.to_scipy_sparse_array(a, dtype=float, format='csr'), block, 0
    yield 'rewired', nx.to_scipy_sparse_array(b, nodelist=range(block.size), dtype=float, format='csr'), block, 0
    yield 'stanford', A, pub_block, 1


def prep_graph(A, cluster, graph_seed):
    A.sort_indices()
    degree = np.diff(A.indptr)
    denom = np.maximum(1, degree)
    n = degree.size
    graph_rng = np.random.default_rng(np.random.SeedSequence([SEED, 1, graph_seed]))
    groups = cluster.max()+1
    x = graph_rng.standard_normal(groups)[cluster] + graph_rng.standard_normal(n)
    x = (x-x.mean())/x.std()
    # Full exposure includes own assignment and each distinct neighbor.
    # For mixed blocks, marginal probability factors across blocks, not nodes.
    logp = np.empty((3, n))
    logp[0] = -(degree+1)*np.log(2)
    for i in range(n):
        sets = np.r_[cluster[i], cluster[A.indices[A.indptr[i]:A.indptr[i+1]]]]
        _, counts = np.unique(sets, return_counts=True)
        logp[1, i] = np.sum(np.logaddexp(counts*np.log(.1), counts*np.log(.9))-np.log(2))
        logp[2, i] = -len(counts)*np.log(2)
    cross = cluster[A.indices] != np.repeat(cluster, degree)
    cut = np.count_nonzero(cross)/A.nnz
    high = degree >= 48
    unity = np.ones(n)
    p_tail = np.where(degree == 0, 1, 2*stats.binom.cdf((degree-1)//5, degree, .5))
    stats_by_design = {
        d: {'expected_full_each_arm': float(np.exp(special.logsumexp(logp[j]))),
            'log10_min_exposure_prob': float(logp[j].min()/np.log(10)),
            'log10_ht_noise_sd': float((np.log(2)+2*np.log(SIGMA)-2*np.log(n)+special.logsumexp(-logp[j]))/(2*np.log(10)))}
        for j,d in enumerate(DESIGNS)}
    meta = dict(n=n, edges=A.nnz//2, mean_degree=float(degree.mean()),
                max_degree=int(degree.max()), min_degree=int(degree.min()),
                cut=cut, isolates=int((degree==0).sum()), groups=int(groups),
                largest_group=int(np.bincount(cluster).max()), high_mass=float(high.mean()),
                union_tail=float(min(1,p_tail.sum())), union_high=float(min(1,p_tail[high].sum())),
                design=stats_by_design)
    return degree, denom, x, logp, high, unity, meta


def regress(columns, contrast):
    """Return weights, column-space orthobasis, and rank (numerical SVD)."""
    X = np.column_stack(columns)
    U, s, Vt = np.linalg.svd(X, full_matrices=False)
    keep = s > s[0]*1e-12
    U = U[:, keep]
    Vt = Vt[keep]
    c = np.array(contrast)
    if np.linalg.norm(c - Vt.T@(Vt@c)) > 1e-9*max(1, np.linalg.norm(c)):
        return None, U, keep.sum()
    return U@((Vt@c)/s[keep]), U, keep.sum()


def score(out, w, U, mu, y, target):
    ce = w@mu-target
    est = w@y
    out[:,0] = ce
    out[:,1] = SIGMA**2*(w@w)
    out[:,3] = est
    out[:,4] = est-target
    if U is not None:
        hdiag = np.einsum('ij,ij->i', U, U)
        # Leave-one-out model predictions are not reported for singleton-leverage fits.
        if np.min(1-hdiag) > 1e-10:
            residual = mu-U@(U.T@mu)
            out[:,2] = np.mean((residual/(1-hdiag[:,None]))**2+SIGMA**2/(1-hdiag[:,None]), axis=0)


def assignment(A, degree, denom, x, high, one, lp, z, eps, results, probes, support):
    counts = A@z
    iso = degree==0
    counts[iso] = z[iso]
    q = counts/denom
    q2 = (A@q)/denom
    q2[iso] = z[iso]
    cubic = (2*q-1)**3
    # Integer comparisons make equality at 0.2/0.8 exact.
    lower = 5*counts < denom
    upper = 5*counts > 4*denom
    active = lower | upper
    ramp = (np.maximum(5*counts-4*denom,0)-np.maximum(denom-5*counts,0))/denom
    np.testing.assert_array_equal(ramp != 0, active)
    e1 = (z == 1) & (counts == denom)
    e0 = (z == 0) & (counts == 0)
    support[:] = (active.mean(), upper.mean(), lower.mean(), e1.sum(), e0.sum(),
                  not active.any(), not active[high].any(), q.std(), z.mean())
    truth = np.array([1., 1.+2*GAMMA, 1.+2*GAMMA, 1.])
    direct = x+.4*z
    mu = direct[:,None] + .6*np.column_stack([q, q, q, (q+q2)/2])
    mu[:,1] += GAMMA*cubic
    mu[:,2] += GAMMA*ramp
    y = mu + eps[:,None]
    if np.min(z) != np.max(z):
        score(results[:,0], z/z.sum()-(1-z)/(1-z).sum(), None, mu, y, truth)
    w,U,_ = regress((one,x,z),(0,0,1))
    if w is not None:
        score(results[:,1], w, U, mu, y, truth)
    base = (one,x,z,q)
    w,U,_ = regress(base,(0,0,1,1))
    if w is not None:
        score(results[:,2], w, U, mu, y, truth)
    for ip,(im,v,dv) in enumerate(((3,cubic,2),(5,ramp,2),(4,q2,1))):
        w2,U2,_ = regress((*base,v),(0,0,1,1,dv))
        if w2 is not None:
            score(results[:,im], w2, U2, mu, y, truth)
        if w is not None:
            resid = v-U@(U.T@v)
            R = resid@resid
            D = dv-w@v
            extra = np.nan if w2 is None else w2@w2-w@w
            nu = np.nan if extra < -1e-10 or w2 is None else np.sqrt(max(0,extra))*SIGMA
            probes[ip] = (R,D,w2 is not None,extra,nu)
    # HT is defined even when an arm is empty. Compute inverse probabilities only for realized units.
    wht = np.zeros(len(z))
    wht[e1], wht[e0] = np.exp(-lp[e1])/len(z), -np.exp(-lp[e0])/len(z)
    assert np.isfinite(wht@wht), 'Realized weight exceeded numeric range; change accumulator and audit.'
    score(results[:,6], wht, None, mu, y, truth)
    if e1.any() and e0.any():
        wh = np.zeros(len(z))
        # Normalized via logsumexp to avoid overflow/underflow.
        wh[e1] = np.exp(-lp[e1]-special.logsumexp(-lp[e1]))
        wh[e0] = -np.exp(-lp[e0]-special.logsumexp(-lp[e0]))
        score(results[:,7], wh, None, mu, y, truth)


def run(reps, path, out, smoke=False):
    t = time.perf_counter()
    out.mkdir(parents=True, exist_ok=True)
    result = np.full((3,3,reps,4,8,5),np.nan)
    probes = np.full((3,3,reps,3,5),np.nan)
    sup = np.full((3,3,reps,9),np.nan)
    graphs = {}
    for gi,(name,A,b,graph_seed) in enumerate(graph_inputs(path)):
        tg = time.perf_counter()
        deg,denom,x,lp,high,one,meta = prep_graph(A,b,graph_seed)
        graphs[name] = meta
        for r in range(reps):
            rng = np.random.default_rng(np.random.SeedSequence([SEED, 2 if not smoke else 3, graph_seed, r]))
            ub = rng.random(meta['groups']) < .5
            u = rng.random(meta['n'])
            eps = rng.normal(scale=SIGMA,size=meta['n'])
            block_t = ub[b]
            for di,z in enumerate((u<.5,u<np.where(block_t,.9,.1),block_t)):
                assignment(A,deg,denom,x,high,one,lp[di],z.astype(float),eps,
                           result[gi,di,r],probes[gi,di,r],sup[gi,di,r])
        print(f'{name}: {reps} draws/design, {time.perf_counter()-tg:.3f}s after graph construction',flush=True)
    # Every primary fit must be defined for every snapshot; no hidden complete-case rows.
    assert np.isfinite(result[:,:,:,:,[0,1,2,3,4,6],:][:,:,:,:,:,[0,1,3,4]]).all()
    assert np.isfinite(probes).any() and np.isfinite(sup).all()
    assert np.max(np.abs(result[:,:,:,0,2,0])) < 1e-9
    assert np.max(np.abs(result[:,:,:,1,3,0])) < 1e-8
    assert np.max(np.abs(result[:,:,:,3,4,0])) < 1e-8
    valid = np.isfinite(result[:,:,:,2,5,0]); assert np.max(np.abs(result[:,:,:,2,5,0][valid]), initial=0) < 1e-8
    for pi, (dg, met, coeff) in enumerate(((1,3,.6),(2,5,.6),(3,4,.3))):
        R,D,aug,evar,_ = np.moveaxis(probes[:,:,:,pi], -1, 0)
        np.testing.assert_allclose(result[:,:,:,dg,2,0], -coeff*D, atol=1e-9, rtol=0)
        ok = (aug==1) & (R>1e-15)
        np.testing.assert_allclose(evar[ok], D[ok]**2/R[ok], rtol=1e-7, atol=1e-9)
        b = result[:,:,:,dg,2]
        a = result[:,:,:,dg,met]
        np.testing.assert_allclose((b[...,0]**2+b[...,1]-a[...,0]**2-a[...,1])[ok],
                                   (coeff**2*D[ok]**2-SIGMA**2*D[ok]**2/R[ok]), rtol=1e-6, atol=1e-8)
    np.savez_compressed(out/'draws.npz', scores=result, probes=probes, support=sup,
                        graphs=GRAPHS, designs=DESIGNS, dgps=DGPS, methods=METHODS, metrics=METRICS,
                        probe_names=PROBES, probe_fields=FWL, support_fields=SUPPORT, draw=np.arange(reps))
    (out/'graphs.json').write_text(json.dumps(graphs,indent=2)+'\n')
    record = dict(elapsed_seconds=time.perf_counter()-t, peak_rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
                  python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__, networkx=nx.__version__,
                  repetitions_per_graph_design=reps, smoke=smoke, seed=SEED, snapshots=9*reps,
                  sim_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (out/'run.json').write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps(record),flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,default=Path('data/socfb-Stanford3.zip'))
    p.add_argument('--out',type=Path,default=Path('results'))
    p.add_argument('--reps',type=int,default=1600)
    p.add_argument('--smoke',action='store_true',help='Use separate development RNG stream')
    args=p.parse_args()
    assert args.reps >= 2
    run(args.reps,args.data,args.out,args.smoke)
