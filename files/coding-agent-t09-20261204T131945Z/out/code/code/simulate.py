#!/usr/bin/env python3
"""Fixed-graph assignment experiments. Run from any directory; one BLAS thread."""
import os
for var in ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS'):
    os.environ[var] = '1'

import argparse
import io
import json
import platform
import resource
from time import perf_counter

import networkx as nx
import numpy as np
from scipy import sparse
from scipy.special import logsumexp
from scipy.stats import t, binom

from fetch import DEST, ROOT, verify

MASTER = 20261204
R = 600
N = 2400
NAMES = ['DM', 'L', 'C', 'T', 'H', 'HT']
DGPS = ['linear', 'cubic', 'threshold', 'two-hop']
METRICS = ['bias', 'noisevar', 'estimate_error', 'covered', 'se', 'fallback', 'proj_rms']
DIAGS = ['edge_mass_inside', 'near_end', 'high', 'full_plus', 'full_minus', 'delta_x', 'sd_x', 'sd_res_x', 'no_arm']
DESIGNS = ['iid', 'shuffle', 'graph']
TAU = np.array([1.4, 2.0, 1.4, 1.4])


def rng(*parts):
    return np.random.default_rng(np.random.SeedSequence([MASTER, *parts]))


def make_graph(kind, seed):
    if kind in ('SBM-low', 'SBM-high'):
        # Nested low/high draws: same uniform for every unordered candidate edge.
        row, col = np.triu_indices(N, k=1)
        p = np.where(row // 100 == col // 100, .12 if kind == 'SBM-low' else .48, 4/(N-100))
        use = rng(1, seed).random(len(row)) < p
        G = nx.Graph()
        G.add_nodes_from(range(N))
        G.add_edges_from(zip(row[use].tolist(), col[use].tolist()))
    elif kind == 'BA':
        G = nx.barabasi_albert_graph(N, 8, seed=seed)
    elif kind == 'SNAP':
        blob = DEST.read_bytes()
        verify(blob)
        import gzip
        edges = np.loadtxt(io.BytesIO(gzip.decompress(blob)), dtype=int)
        G = nx.Graph()
        G.add_nodes_from(sorted(set(edges.ravel())))
        G.add_edges_from(edges.tolist())
        assert G.number_of_nodes() == 4039 and G.number_of_edges() == 88234
    elif kind.startswith('reg'):
        G = nx.random_regular_graph(int(kind[3:]), N, seed=seed)
    else:
        raise ValueError(kind)
    assert list(G.nodes) == list(range(len(G))) or set(G.nodes) == set(range(len(G)))
    assert not nx.number_of_selfloops(G) and min(dict(G.degree()).values()) > 0
    return G


def labels(G, seed):
    groups = nx.community.louvain_communities(G, resolution=2.0, seed=seed)
    ans = np.empty(len(G), dtype=int)
    for k, group in enumerate(sorted(groups, key=min)):
        ans[list(group)] = k
    return ans


def ols(X, ell):
    """Return target weights and orthonormal basis of col(X), or None if not estimable."""
    U, s, vt = np.linalg.svd(X, full_matrices=False)
    keep = s > s[0] * 1e-10
    V = vt[keep]
    p = V @ ell
    if np.linalg.norm(V.T @ p - ell) > 1e-8 * np.linalg.norm(ell):
        return None
    U = U[:, keep]
    return U @ (p / s[keep]), U


def matrices(z, x, h, q):
    v = x - .5
    L = np.column_stack([np.ones(len(z)), z, v])
    return [
        (L[:, :2], np.array([0., 1.])),
        (L, np.array([0., 1., 1.])),
        (np.column_stack([L, v**2, v**3]), np.array([0., 1., 1., 0., .25])),
        (np.column_stack([L[:, :2], h]), np.array([0., 1., 1.])),
        (np.column_stack([L, q - .5]), np.array([0., 1., 1., 1.])),
    ]


def mean_functions(z, x, h, q):
    return .4*z[:, None] + np.column_stack([x, .6*x + 4*(x-.5)**3, h, .35*x + .65*q])


def closed_memberships(A, group):
    n = len(group)
    closed = A + sparse.eye(n, format='csr', dtype=np.int32)
    membership = sparse.csr_matrix((np.ones(n, dtype=np.int32), (np.arange(n), group)))
    loc = (closed @ membership).tocsr().astype(np.int32)
    loc.data[:] = 1
    return loc


def ht_info(A, d, group):
    n = len(d)
    k = np.diff(closed_memberships(A, group).indptr)
    log_expected_per_arm = logsumexp(-k*np.log(2)) / np.log(10)
    log_noise_sd = .5*(np.log(2) - 2*np.log(n) + logsumexp(k*np.log(2))) / np.log(10)
    row, col = A.nonzero()
    within = np.mean(group[row] == group[col])
    sizes = np.bincount(group)
    return k, {'log10_full_per_arm': log_expected_per_arm, 'log10_ht_noise_sd': log_noise_sd,
               'groups': len(sizes), 'eff_groups': n*n / (sizes @ sizes), 'within': within}


def exact_ht_log_rmse(A, group, log10_noise_sd):
    """Exact integrated one-hop HT risk: count ordered pairs by group overlap."""
    n = len(group)
    cl = closed_memberships(A, group)
    hist = np.zeros(np.diff(cl.indptr).max()+1, dtype=np.int64)
    for lo in range(0,n,128):
        value = (cl[lo:lo+128] @ cl.T).data
        hist += np.bincount(value, minlength=len(hist))
    positive = np.flatnonzero(hist > 0)
    many = positive[positive >= 2]
    log_two = np.log(2.)
    log_pair = np.log(hist[positive].sum())
    log_pair_large = logsumexp(np.log(hist[many]) + many*log_two + np.log1p(-np.exp2(1.-many)))
    end = np.array([0.,1.]); minus, plus = mean_functions(end,end,end,end)
    result = {}
    for j,f in enumerate(DGPS[:3]):
        log_signal = np.logaddexp(2*np.log(abs(plus[j]+minus[j]))+log_pair,
                                  np.log(plus[j]**2+minus[j]**2)+log_pair_large) - 2*np.log(n)
        result[f'log10_ht_rmse_{f}'] = .5*np.logaddexp(log_signal,2*log10_noise_sd*np.log(10))/np.log(10)
    return result


def evaluate(A, assignment, shock_group, results, diagnostics, random, correlated, ht_exact=False):
    n = A.shape[0]
    d = np.asarray(A.sum(axis=1)).ravel().astype(int)
    k, meta = ht_info(A, d, assignment)
    if ht_exact:
        meta.update(exact_ht_log_rmse(A, assignment, meta['log10_ht_noise_sd']))
    crit = [np.nan] + [np.nan if n-i <= 0 else t.ppf(.975, n-i) for i in range(1, 6)]
    group_count = int(assignment.max()) + 1
    shock_count = int(shock_group.max()) + 1 if correlated else 0
    for i in range(results.shape[0]):
        z = random.integers(0, 2, group_count)[assignment].astype(float)
        treated = A @ z
        x = treated/d
        q = (A @ x)/d
        h = (5*treated >= 4*d)
        signal = mean_functions(z, x, h, q)
        ep = random.standard_normal(n)
        if correlated:
            ep = (ep + random.standard_normal(shock_count)[shock_group])/np.sqrt(2.)
        obs = signal + ep[:, None]
        fits = [ols(X, ell) for X, ell in matrices(z, x, h, q)]
        ok = 0 < z.sum() < n
        if ok:
            delta = x[z == 1].mean() - x[z == 0].mean()
            res = x - (x[z == 0].mean() + z*delta)
            res_sd = np.sqrt(np.mean(res**2))
        else:
            delta, res_sd = np.nan, np.nan
        plus, minus = (treated == d) & (z == 1), (treated == 0) & (z == 0)
        diagnostics[i] = (meta['within'], np.mean(h | (5*treated <= d)), h.mean(), plus.sum(), minus.sum(),
                          delta, x.std(), res_sd, float(not ok))
        for j, fit in enumerate(fits + [None]):
            missing = fit is None
            if j == len(NAMES)-1:
                # Exact endpoint HT; probabilities are computed in log space for diagnostics only.
                w = np.zeros(n)
                w[plus] = np.exp2(k[plus])/n
                w[minus] = -np.exp2(k[minus])/n
                U = None
                missing = False
            else:
                use = fit if fit is not None else (fits[1] if fits[1] is not None else fits[0])
                w, U = use if use is not None else (np.zeros(n), None)
            v = w @ w
            if correlated:
                wg = np.bincount(shock_group, weights=w, minlength=shock_count)
                v = .5*v + .5*(wg @ wg)
            b = w @ signal - TAU
            err = w @ obs - TAU
            s, success, projection = np.full(4, np.nan), np.full(4, np.nan), np.full(4, np.nan)
            if U is not None:
                resids = obs - U @ (U.T @ obs)
                s = np.sqrt(np.sum(resids**2, axis=0)/(n-U.shape[1])*(w@w))  # naive iid SE
                success = abs(err) <= crit[U.shape[1]]*s
                rs = signal - U @ (U.T @ signal)
                projection = np.sqrt(np.mean(rs**2, axis=0))
            results[i, :, j] = np.column_stack([b, np.repeat(v, 4), err, success, s,
                                                np.repeat(missing, 4), projection])
    return meta


def run(out, reps):
    start = perf_counter()
    cases = [(g, 91, DESIGNS, False, 'main') for g in ['SBM-low', 'SBM-high', 'BA', 'SNAP']]
    cases += [(f'reg{d}', 91, ['iid'], False, 'sweep') for d in [4, 12, 32, 64, 128]]
    cases += [(g, 91, ['iid', 'graph'], True, 'shock') for g in ['SBM-high', 'SNAP']]
    cases += [(g, seed, ['iid', 'graph'], False, 'repeat')
              for seed in [92, 93, 94] for g in ['SBM-low','SBM-high']]
    # Same graph and design = same assignment sequence in all mechanisms; shock sensitivity
    # uses an independent sequence. Different designs are not paired.
    meta, arrays = [], {}
    for g, seed, designs, corr, block in cases:
        build = perf_counter()
        G = make_graph(g, seed)
        n = len(G)
        A = nx.to_scipy_sparse_array(G, nodelist=range(n), format='csr', dtype=float)
        d = np.asarray(A.sum(axis=1)).ravel()
        grouping = labels(G, seed + 1000) if block != 'sweep' else np.arange(n)
        base = dict(graph=g, seed=seed, block=block, correlated=corr, n=n, edges=G.number_of_edges(),
                    mean_d=d.mean(), max_d=d.max(), min_d=d.min(),
                    log10_threshold_union=min(0., logsumexp(binom.logsf((4*d.astype(int)+4)//5-1,d,.5))/np.log(10)),
                    graph_seconds=perf_counter()-build)
        gi = ['SBM-low','SBM-high','BA','SNAP','reg4','reg12','reg32','reg64','reg128'].index(g)
        for name in designs:
            then = perf_counter()
            j = DESIGNS.index(name)
            assign = [np.arange(n), rng(2, gi, seed).permutation(grouping), grouping][j]
            a = np.empty((reps, len(DGPS), len(NAMES), len(METRICS)))
            x = np.empty((reps, len(DIAGS)))
            desc = evaluate(A, assign, grouping, a, x, rng(3, gi, seed, j, int(corr)), corr,
                            ht_exact=(block == 'main'))
            key = f'{block}_{g}_{seed}_{name}'
            arrays[key], arrays[key+'_diag'] = a, x
            meta.append(dict(base, key=key, design=name, seconds=perf_counter()-then, **desc))
            print(f'{key}: {meta[-1]["seconds"]:.2f}s', flush=True)
    out.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out / 'runs.npz', **arrays)
    overall = dict(master=MASTER, reps=reps, methods=NAMES, dgps=DGPS, metrics=METRICS, diag=DIAGS,
                   tau=TAU.tolist(), cases=meta, python=platform.python_version(),
                   wall_seconds=perf_counter()-start, rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    (out / 'runs.json').write_text(json.dumps(overall, indent=2) + '\n')
    print(f'{overall["wall_seconds"]:.2f}s overall; peak RSS {overall["rss_kib"]} KiB')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', type=lambda s: ROOT / s, default=ROOT / 'outputs')
    ap.add_argument('--reps', type=int, default=R)
    a = ap.parse_args()
    run(a.out, a.reps)
