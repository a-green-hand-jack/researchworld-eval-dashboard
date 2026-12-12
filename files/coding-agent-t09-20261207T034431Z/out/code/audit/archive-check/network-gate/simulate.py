#!/usr/bin/env python3
"""Fixed graph study; one self-contained CSV row per experiment/DGP/arm."""
import argparse
import csv
from functools import lru_cache
import hashlib
import io
import json
from pathlib import Path
import resource
import time
from urllib.request import urlretrieve
from zipfile import ZipFile

import networkx as nx
import numpy as np
from scipy import sparse
from scipy.io import mmread
from scipy.special import bdtrc

ROOT = Path(__file__).resolve().parent
P = json.loads((ROOT / 'plan.json').read_text())
GRAPH_URL = 'https://nrvis.com/download/data/socfb/socfb-Stanford3.zip'
ARCH = ROOT / 'data/socfb-Stanford3.zip'


def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def archive(download=False):
    if not ARCH.exists() and download:
        ARCH.parent.mkdir(exist_ok=True)
        tmp = ARCH.with_suffix('.part')
        urlretrieve(GRAPH_URL, tmp)
        if digest(tmp) != P['public_graph_sha256']:
            raise ValueError('Unexpected graph archive checksum')
        tmp.replace(ARCH)
    if not ARCH.exists() or digest(ARCH) != P['public_graph_sha256']:
        raise ValueError('Run simulate.py --fetch to obtain the pinned graph archive')
    return ARCH


def graph(idx):
    label, typ, n, d, frac = P['graphs'][idx]
    seed = P['streams']['graph_root'] + idx
    if typ == 'sbm':
        m = P['block_size']; k = n//m
        g = nx.stochastic_block_model([m]*k, [[d*frac/(m-1) if i == j else d*(1-frac)/(n-m)
                                                for j in range(k)] for i in range(k)], seed=seed)
        a = nx.to_scipy_sparse_array(g, nodelist=range(n), dtype=np.float64).tocsr()
        groups = np.repeat(np.arange(k), m)
    elif typ == 'ba':
        g = nx.barabasi_albert_graph(n, d//2, seed=seed)
    else:
        with ZipFile(archive()) as z:
            a = sparse.csr_array(mmread(io.BytesIO(z.read('socfb-Stanford3.mtx'))), dtype=np.float64)
        a = (a + a.T).tocsr()
        a.setdiag(0); a.eliminate_zeros(); a.data[:] = 1
        g = nx.from_scipy_sparse_array(a)
        n = a.shape[0]
    if typ != 'sbm':
        if typ == 'ba':
            a = nx.to_scipy_sparse_array(g, nodelist=range(n), dtype=np.float64).tocsr()
        communities = nx.community.louvain_communities(g, resolution=P['louvain_resolution'],
                                                         seed=P['streams']['partition'])
        groups = np.empty(n, dtype=int)
        for j, block in enumerate(sorted(communities, key=min)):
            groups[list(block)] = j
    a.sort_indices()
    deg = np.diff(a.indptr)
    k = groups.max()+1
    counts = (a @ sparse.csr_array((np.ones(n), (np.arange(n), groups)), shape=(n,k))).tocsr()
    own = np.asarray(counts[np.arange(n), groups]).ravel().astype(int)
    meta = dict(graph=label, nodes=int(n), edges=int(a.nnz//2), degree=float(deg.mean()),
                degree_med=float(np.median(deg)), degree_p95=float(np.quantile(deg,.95)),
                max_degree=int(deg.max()), isolates=int((deg==0).sum()), clusters=int(k),
                max_cluster=int(np.bincount(groups).max()), within=float(own.sum()/a.nnz),
                effective_clusters=float(n**2/np.sum(np.bincount(groups)**2)),
                union_lower_individual=float(max(0,1 - np.where(deg>0,bdtrc((4*deg+4)//5-1, np.maximum(deg,1),.5),.5).sum())))
    return a, groups, deg, counts, own, meta


@lru_cache(maxsize=65536)
def tail_probability(outside, need):
    if need <= 0:
        return 1.
    if need > sum(outside):
        return 0.
    p = np.zeros(sum(outside)+1); p[0] = 1.
    reached = 0
    for c in outside:
        p[c:c+reached+1] += p[:reached+1].copy()
        reached += c
    return float(p[need:].sum() * 2.**(-len(outside)))


def propensities(deg, counts, groups, own, cluster):
    """Inverse probabilities for same-arm fraction >=4/5 and =1 (both arms)."""
    need = (4*deg+4)//5
    if not cluster:
        p80 = .5*np.where(deg > 0, bdtrc(need-1, np.maximum(deg,1), .5), 1.)
        exponent = 1+deg
    else:
        p80 = np.empty(len(deg))
        for i in range(len(deg)):
            lo,hi = counts.indptr[i:i+2]
            out = counts.data[lo:hi][counts.indices[lo:hi] != groups[i]]
            p80[i] = .5*tail_probability(tuple(sorted(map(int,out))), int(need[i]-own[i]))
        exponent = 1+np.diff(counts.indptr)-(own>0)
    return 1/p80, exponent


def basis(s, q, z, t):
    x = 2*s-1
    b = np.column_stack([np.ones(len(s)), z, q, x])
    d = [0, 1, 0, 2]
    knots = np.unique(np.percentile(s, [5,25,50,75,95]))
    if len(knots) >= 3:
        def term(x, k):
            return (np.maximum(x-k,0)**3 - np.maximum(x-knots[-1],0)**3)/(knots[-1]-k)
        def extra(x):
            return np.column_stack([term(x,k)-term(x,knots[-2]) for k in knots[:-2]])
        spline = np.column_stack([b,extra(s)])
        ds = d + list((extra(np.array([1.]))-extra(np.array([0.])))[0])
    else:
        spline, ds = b, d
    yield 'Linear', b, d
    yield 'Cubic', np.column_stack([b,x*x,x*x*x]), d+[0,2]
    yield 'Spline', spline, ds
    yield 'TwoHop', np.column_stack([b,2*t-1]), d+[2]


def ols(b, d):
    u, s, v = np.linalg.svd(b, full_matrices=False)
    keep = s > P['svd_rcond']*s[0]
    return u[:,keep] @ ((v[keep] @ d)/s[keep]), u[:,keep], int(keep.sum())


def exp_weights(z, hit, iv, ratio, dm, exponent=False):
    i = hit & (z==1); j = hit & (z==0)
    if ratio and (not i.any() or not j.any()):
        return dm, 'dm_fallback'
    w = np.zeros(len(z))
    for mask, sign in [(i,1),(j,-1)]:
        key = iv[mask]
        if exponent and ratio:
            scores = np.exp2((key-key.max()).astype(float))
        elif exponent:
            with np.errstate(over='raise'):
                scores = np.exp2(key.astype(float)-np.log2(len(z)))
        else:
            scores = key
        w[mask] = sign * (scores/scores.sum() if ratio else scores if exponent else scores/len(z))
    return w, 'ok'


def trials(idx, phase, inputs):
    a, groups, deg, counts, own, meta = inputs
    n, k = len(deg), groups.max()+1
    p80i, p100i = propensities(deg,counts,groups,own,False)
    p80c, p100c = propensities(deg,counts,groups,own,True)
    d_safe = np.maximum(deg,1)
    threshold = (4*deg+4)//5
    q = np.log1p(deg); q = (q-q.mean())/max(q.std(),1e-10)
    beta, alpha = P['spill'], P['direct']
    hi_amp = beta*(1 + .5*np.tanh(q))
    truth = np.array([alpha, alpha+beta, alpha+beta, alpha+beta, alpha+beta, alpha+hi_amp.mean()])
    for r in range(P['repeats'][phase]):
        rng = np.random.default_rng(np.random.SeedSequence([P['streams'][phase], idx, r]))
        e = P['sigma']*rng.standard_normal(n) + P['omega']*rng.standard_normal(k)[groups]
        coins = rng.integers(0,2,n)
        for design, z, iv80, iv100 in [('Individual',coins,p80i,p100i), ('Cluster',coins[:k][groups],p80c,p100c)]:
            x = a @ z
            s = np.where(deg!=0, x/d_safe, z)
            t = np.where(deg!=0, (a@s)/d_safe, z)
            upper = np.where(deg!=0, x>=threshold, z==1)
            lower = np.where(deg!=0, deg-x>=threshold, z==0)
            full = np.where(z==1,x==deg,x==0)
            hit80 = np.where(z==1, upper, lower)
            base = .5*q+alpha*z
            mu = base[:,None] + np.column_stack([np.zeros(n),beta*s,beta*(1+(2*s-1)**3)/2,
                                                   beta*upper,beta*t,hi_amp*s*s])
            y = mu + e[:,None]
            pt = int(z.sum())
            dm = z/pt - (1-z)/(n-pt) if 0 < pt < n else np.zeros(n)
            mdm = 'ok' if 0 < pt < n else 'empty_own'
            weights = {'DM': (dm, mdm), 'Hajek80': exp_weights(z,hit80,iv80,True,dm),
                       'Hajek100': exp_weights(z,full,iv100,True,dm,exponent=True),
                       'HT100': exp_weights(z,full,iv100,False,dm,exponent=True)}
            info=dict(graph=meta['graph'],design=design,rep=r,upper=int(upper.sum()),
                      low80=int((hit80 & (z==0)).sum()), high80=int((hit80 & (z==1)).sum()),
                      low100=int((full & (z==0)).sum()), high100=int((full & (z==1)).sum()),
                      treated=pt, exposure_sd=float(s.std()))
            out = {}
            for method,b,d in basis(s,q,z,t):
                w, u, rank = ols(b,np.array(d))
                resid = mu - u@(u.T@mu)
                out[method] = (w, 'rank_truncated' if rank < b.shape[1] else 'ok',
                               np.linalg.norm(resid,axis=0)/np.sqrt(n), rank)
            out.update({m:(w, st, np.repeat(np.nan,len(truth)),0) for m,(w,st) in weights.items()})
            for m in P['methods']:
                w, status, resid, rank = out[m]
                score = w@y
                noiseless = w@mu
                noise_i = P['sigma']**2 * (w@w)
                total_w = np.bincount(groups, weights=w, minlength=k)
                noise_c = P['omega']**2 * (total_w@total_w)
                for j,dgp in enumerate(P['dgps']):
                    yield dict(**info,dgp=dgp,method=m,estimate=score[j],truth=truth[j],
                               noiseless=noiseless[j],noise_i=noise_i,noise_c=noise_c,
                               residual='' if rank==0 else resid[j],rank=rank,status=status)


def run(phase, dst):
    dst.mkdir(parents=True,exist_ok=True)
    meta = []
    for idx,g in enumerate(P['graphs']):
        start = time.perf_counter()
        c0 = time.process_time()
        name = g[0]; dest = dst/f'{name}.csv'
        inputs = graph(idx)
        metadata = inputs[-1]
        with dest.with_suffix('.part').open('w', newline='') as f:
            w = None
            for row in trials(idx,phase,inputs):
                if w is None:
                    w = csv.DictWriter(f, fieldnames=list(row))
                    w.writeheader()
                w.writerow(row)
        dest.with_suffix('.part').replace(dest)
        metadata.update(seconds=time.perf_counter()-start, cpu_seconds=time.process_time()-c0,
                        peak_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
                        rows=2*P['repeats'][phase]*len(P['methods'])*len(P['dgps']),sha256=digest(dest))
        print(json.dumps(metadata),flush=True)
        meta.append(metadata)
    (dst/'receipt.json').write_text(json.dumps(dict(phase=phase,graphs=meta,plan=digest(ROOT/'plan.json'),
                                                   source=digest(Path(__file__))),indent=2)+'\n')


def main():
    args = argparse.ArgumentParser()
    args.add_argument('--fetch', action='store_true')
    args.add_argument('--phase', choices=['pilot','main'])
    args.add_argument('--out', type=Path)
    cfg = args.parse_args()
    if cfg.fetch:
        print(archive(download=True))
    if cfg.phase:
        if not cfg.out:
            args.error('--phase requires --out')
        run(cfg.phase,cfg.out)

if __name__ == '__main__':
    main()
