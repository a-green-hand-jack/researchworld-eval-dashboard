#!/usr/bin/env python
"""Order-dependent structure of categorical streams: hidden-Markov analysis (own NumPy implementation).

Model: K latent rows ("regimes"), initial vector pi (vector_a), transition matrix A (matrix_a),
emission matrix B (matrix_b).  Fit by Baum-Welch (EM) with scaled forward-backward, run over all
streams jointly.  Candidates K=1..KMAX are compared by train log-lik, BIC, leave-one-stream-out
held-out log-lik, row occupancy, row distinctness, merge loss and assignment uncertainty.

Conventions: objective = mean log-likelihood per observation (nats, higher is better);
criterion = BIC (lower is better) of the best fit of each candidate.
"""
import os, sys, json, pickle, time
os.environ.setdefault('OMP_NUM_THREADS', '1'); os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import numpy as np, pandas as pd
from multiprocessing import Pool
from scipy.optimize import linear_sum_assignment

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'data'); OUT = os.path.join(HERE, 'results')
KMAX = 14
N_RANDOM = 12      # random restarts per candidate
N_SWEEPS = 2
N_FINAL = 24       # extra restarts for the chosen candidate
N_SPLIT = 4        # split-seeded restarts (from best K-1 solution) per candidate
CV_INITS = 3       # restarts per held-out fold fit
TOL = 1e-8
MAXIT = 600
ALPHA = 1e-3       # tiny Dirichlet pseudo-count in M-step to keep rows strictly positive
MASTER_SEED = 20240611
CACHE = os.environ.get('ANALYSIS_CACHE')   # development only

# ----------------------------------------------------------------------------- data
def load():
    d = pd.read_csv(os.path.join(DATA, 'sequences.csv')).sort_values('global_index').reset_index(drop=True)
    meta = json.load(open(os.path.join(DATA, 'metadata.json')))
    labels = {a['symbol']: a['label'] for a in meta['alphabet']}
    V = len(meta['alphabet'])
    ids = list(dict.fromkeys(d.sequence_id))
    seqs = [d.loc[d.sequence_id == s].sort_values('position').symbol.values.astype(int) for s in ids]
    return d, ids, seqs, labels, V

def pack(seqs):
    L = max(len(s) for s in seqs); S = len(seqs)
    X = np.zeros((S, L), int); M = np.zeros((S, L), bool)
    for i, s in enumerate(seqs):
        X[i, :len(s)] = s; M[i, :len(s)] = True
    return X, M

# ----------------------------------------------------------------------------- HMM core
def fb(pi, A, B, X, M):
    """Scaled forward-backward on padded streams. Returns alpha, beta, scales, emissions, gamma, loglik/stream."""
    S, L = X.shape; K = len(pi)
    E = np.where(M[:, :, None], B.T[X], 1.0)
    al = np.zeros((S, L, K)); c = np.ones((S, L))
    a = pi[None] * E[:, 0]; c[:, 0] = a.sum(1); al[:, 0] = a / c[:, 0, None]
    for t in range(1, L):
        a = (al[:, t - 1] @ A) * E[:, t]; m = M[:, t]
        ct = np.where(m, a.sum(1), 1.0); c[:, t] = ct
        al[:, t] = np.where(m[:, None], a / ct[:, None], al[:, t - 1])
    be = np.ones((S, L, K))
    for t in range(L - 2, -1, -1):
        m = M[:, t + 1]
        b = ((E[:, t + 1] * be[:, t + 1]) @ A.T) / c[:, t + 1, None]
        be[:, t] = np.where(m[:, None], b, 1.0)
    gam = al * be * M[:, :, None]
    return al, be, c, E, gam, np.log(c).sum(1)

def norm_rows(P, alpha=0.0):
    P = P + alpha
    return P / P.sum(-1, keepdims=True)

def em(X, M, params, iters=MAXIT, tol=TOL, trace=False):
    pi, A, B = params
    N = M.sum(); V = B.shape[1]; K = len(pi); tr = []; prev = None
    for it in range(iters):
        al, be, c, E, gam, ll = fb(pi, A, B, X, M)
        obj = ll.sum() / N
        if trace: tr.append(obj)
        if prev is not None and abs(obj - prev) < tol * abs(prev): break
        prev = obj
        w = (E[:, 1:] * be[:, 1:] / c[:, 1:, None]) * M[:, 1:, None]
        xi = A * np.einsum('sti,stj->ij', al[:, :-1], w)
        xm = X[M]; gm = gam[M]
        Bc = np.stack([np.bincount(xm, weights=gm[:, k], minlength=V) for k in range(K)])
        pi = norm_rows(gam[:, 0].sum(0), ALPHA); A = norm_rows(xi, ALPHA); B = norm_rows(Bc, ALPHA)
    ll = fb(pi, A, B, X, M)[5]
    return dict(pi=pi, A=A, B=B, obj=ll.sum() / N, ll=ll, trace=np.array(tr), iters=it + 1)

def init_random(K, V, rng):
    A = norm_rows(rng.random((K, K)) + rng.random() * np.eye(K))
    B = norm_rows(rng.random((K, V)) ** 2 + 0.05)
    return norm_rows(rng.random(K) + 0.5), A, B

def init_split(p, rng, which=None):
    """Seed a (K+1)-row model from a K-row solution by splitting one row into two perturbed copies."""
    pi, A, B = p['pi'], p['A'], p['B']; K = len(pi)
    j = int(rng.integers(K)) if which is None else which
    pi2 = np.append(pi, pi[j] / 2); pi2[j] /= 2
    A2 = np.zeros((K + 1, K + 1)); A2[:K, :K] = A; A2[:K, K] = A[:, j] / 2; A2[:K, j] = A[:, j] / 2
    A2[K, :K] = A[j]; A2[K, j] = A[j, j] / 2; A2[K, K] = A[j, j] / 2
    A2 = norm_rows(A2 * np.exp(0.3 * rng.standard_normal(A2.shape)))
    B2 = np.vstack([B, B[j]]) * np.exp(0.5 * rng.standard_normal((K + 1, B.shape[1])))
    return pi2, A2, norm_rows(B2)

def init_merge(p, i, j):
    """Seed a (K-1)-row model by merging rows i<j (occupancy-weighted)."""
    pi, A, B, occ = p['pi'], p['A'], p['B'], p['occ']
    K = len(pi); keep = [k for k in range(K) if k != j]
    wi, wj = occ[i], occ[j]; f = wi / (wi + wj)
    Bm = B.copy(); Bm[i] = f * B[i] + (1 - f) * B[j]
    Am = A.copy(); Am[i] = f * A[i] + (1 - f) * A[j]
    Am[:, i] = Am[:, i] + Am[:, j]
    pim = pi.copy(); pim[i] += pim[j]
    return norm_rows(pim[keep]), norm_rows(Am[np.ix_(keep, keep)]), Bm[keep]

def occupancy(p, X, M):
    return fb(p['pi'], p['A'], p['B'], X, M)[4][M].mean(0)

def close_pairs(p, n):
    """n closest row pairs by max(TV of emission rows, TV of transition rows)."""
    K = len(p['pi'])
    c = np.maximum(0.5 * np.abs(p['B'][:, None] - p['B'][None]).sum(-1), 0.5 * np.abs(p['A'][:, None] - p['A'][None]).sum(-1))
    pr = sorted(((c[i, j], i, j) for i in range(K) for j in range(i + 1, K)))
    return [(i, j) for _, i, j in pr[:n]]

def nfree(K, V): return (K - 1) + K * (K - 1) + K * (V - 1)

# ----------------------------------------------------------------------------- jobs (module level for Pool)
_G = {}
def _fit_job(job):
    kind, K, seed, init, fold = job
    X, M = _G['X'], _G['M']
    if fold is not None:
        keep = [s for s in range(X.shape[0]) if s != fold]; Xt, Mt = X[keep], M[keep]
    else:
        Xt, Mt = X, M
    rng = np.random.default_rng(seed)
    if init is None: init = init_random(K, _G['V'], rng)
    r = em(Xt, Mt, init, trace=(fold is None))
    out = dict(kind=kind, K=K, seed=seed, fold=fold, obj=r['obj'], pi=r['pi'], A=r['A'], B=r['B'],
               trace=r['trace'], iters=r['iters'])
    if fold is not None:
        ll = fb(r['pi'], r['A'], r['B'], X[[fold]], M[[fold]])[5]
        out['heldout_ll'] = float(ll[0]); out['heldout_n'] = int(M[fold].sum())
    return out

def _set(X, M, V):
    _G.update(X=X, M=M, V=V)

# ----------------------------------------------------------------------------- selection stage
def row_stats(p, X, M):
    """Occupancy, uncertainty and distinctness diagnostics for a fitted model."""
    K = len(p['pi']); V = p['B'].shape[1]
    al, be, c, E, gam, ll = fb(p['pi'], p['A'], p['B'], X, M)
    g = gam[M]; occ = g.mean(0)
    ent = -(g * np.log(np.clip(g, 1e-300, None))).sum(1)
    st = dict(min_occ=occ.min(), eff_rows=float(np.exp(-(occ * np.log(occ)).sum())),
              mean_ent_norm=float(ent.mean() / np.log(K)) if K > 1 else 0.0,
              mean_maxpost=float(g.max(1).mean()), frac_uncertain=float((g.max(1) < 0.6).mean()),
              occ=occ)
    if K > 1:
        tvB = 0.5 * np.abs(p['B'][:, None] - p['B'][None]).sum(-1)
        # compare ordering behaviour after discounting the two rows themselves
        tvA = 0.5 * np.abs(p['A'][:, None] - p['A'][None]).sum(-1)
        np.fill_diagonal(tvB, np.inf); np.fill_diagonal(tvA, np.inf)
        comb = np.maximum(tvB, tvA)
        i, j = np.unravel_index(np.argmin(comb), comb.shape)
        st.update(min_tvB=float(tvB.min()), min_tvA=float(tvA.min()), nearest=(min(i, j), max(i, j)),
                  nearest_tvB=float(tvB[i, j]), nearest_tvA=float(tvA[i, j]))
    return st

def run_selection(X, M, V, ids, pool):
    N = int(M.sum()); S = X.shape[0]; rng = np.random.default_rng(MASTER_SEED)
    best = {}; allfits = {}
    for K in range(1, KMAX + 1):
        jobs = [('random', K, int(rng.integers(2**31)), None, None) for _ in range(N_RANDOM if K > 1 else 1)]
        if K > 1 and best.get(K - 1) is not None:
            for _ in range(N_SPLIT):
                s = int(rng.integers(2**31)); r2 = np.random.default_rng(s)
                jobs.append(('split', K, s, init_split(best[K - 1], r2), None))
        fits = pool.map(_fit_job, jobs, chunksize=1)
        fits.sort(key=lambda f: -f['obj']); allfits[K] = fits; best[K] = fits[0]
        print(f"K={K:2d} best={fits[0]['obj']:.5f} ({fits[0]['kind']}) median={np.median([f['obj'] for f in fits]):.5f} "
              f"n_within_1e-4={sum(f['obj'] > fits[0]['obj'] - 1e-4 for f in fits)}/{len(fits)}", flush=True)
    # refinement sweeps: seed K rows by splitting every row of best K-1 and by merging the closest pairs of best K+1
    for sweep in range(N_SWEEPS):
        for K in range(2, KMAX + 1):
            jobs = []
            for j in range(K - 1):
                s = int(rng.integers(2**31)); jobs.append(('split', K, s, init_split(best[K - 1], np.random.default_rng(s), which=j), None))
            if K < KMAX:
                bk = dict(best[K + 1]); bk['occ'] = occupancy(bk, X, M)
                for (i, j) in close_pairs(bk, 4):
                    jobs.append(('merge', K, 0, init_merge(bk, i, j), None))
            fits = pool.map(_fit_job, jobs, chunksize=1)
            allfits[K] = sorted(allfits[K] + fits, key=lambda f: -f['obj'])
            old = best[K]['obj']; best[K] = allfits[K][0]
            print(f"sweep {sweep} K={K:2d} {old:.5f} -> {best[K]['obj']:.5f}", flush=True)
    # stats of best fits
    for K in best:
        best[K]['stats'] = row_stats(best[K], X, M); best[K]['occ'] = best[K]['stats']['occ']
    # held-out leave-one-stream-out
    jobs = []
    for K in range(1, KMAX + 1):
        for f in range(S):
            jobs.append(('cvwarm', K, int(rng.integers(2**31)), (best[K]['pi'], best[K]['A'], best[K]['B']), f))
            for _ in range(CV_INITS - 1):
                jobs.append(('cvrand', K, int(rng.integers(2**31)), None, f))
    cv = pool.map(_fit_job, jobs, chunksize=1)
    held = {}
    for K in range(1, KMAX + 1):
        h = np.zeros(S); n = np.zeros(S)
        for f in range(S):
            cand = [r for r in cv if r['K'] == K and r['fold'] == f]
            b = max(cand, key=lambda r: r['obj'])      # choose by TRAINING objective only
            h[f] = b['heldout_ll']; n[f] = b['heldout_n']
        held[K] = (h, n)
    # merge loss: best K model vs best (K-1)-row model seeded by merging its nearest pair
    jobs = []
    for K in range(2, KMAX + 1):
        i, j = best[K]['stats']['nearest']
        jobs.append(('merge', K - 1, 0, init_merge(best[K], i, j), None))
    mg = pool.map(_fit_job, jobs, chunksize=1)
    merge = {K: mg[K - 2] for K in range(2, KMAX + 1)}
    return best, allfits, held, merge

def summarize(best, held, merge, N, V):
    rows = []
    for K in sorted(best):
        h, n = held[K]; st = best[K]['stats']
        rows.append(dict(candidate=K, n_free_values=nfree(K, V), objective=best[K]['obj'],
                         bic=-2 * best[K]['obj'] * N + nfree(K, V) * np.log(N),
                         heldout_per_obs=h.sum() / n.sum(),
                         min_occ=st['min_occ'], eff_rows=st['eff_rows'], mean_ent_norm=st['mean_ent_norm'],
                         mean_maxpost=st['mean_maxpost'], frac_uncertain=st['frac_uncertain'],
                         min_tvB=st.get('min_tvB', np.nan), min_tvA=st.get('min_tvA', np.nan),
                         nearest_tvB=st.get('nearest_tvB', np.nan), nearest_tvA=st.get('nearest_tvA', np.nan)))
    D = pd.DataFrame(rows).set_index('candidate')
    # paired fold-wise held-out gain over K-1 and merge loss
    gains, ses, mloss, mloss_pen = {}, {}, {}, {}
    for K in sorted(best):
        if K == 1: gains[K] = np.nan; ses[K] = np.nan; mloss[K] = np.nan; mloss_pen[K] = np.nan; continue
        d = (held[K][0] - held[K - 1][0]) / held[K][1]
        # weight by stream length: per-obs difference of pooled sums
        dtot = (held[K][0] - held[K - 1][0]).sum() / held[K][1].sum()
        gains[K] = dtot
        ses[K] = d.std(ddof=1) / np.sqrt(len(d))      # across held-out streams
        mloss[K] = (best[K]['obj'] - merge[K]['obj']) * N         # total nats lost by merging nearest pair
        mloss_pen[K] = 0.5 * (nfree(K, V) - nfree(K - 1, V)) * np.log(N)
    D['heldout_gain'] = pd.Series(gains); D['heldout_gain_se'] = pd.Series(ses)
    D['train_gain_per_obs'] = D.objective.diff()
    D['merge_loss_nats'] = pd.Series(mloss); D['bic_penalty_per_row_nats'] = pd.Series(mloss_pen)
    return D

def choose(D):
    """Largest K whose added row passes ALL of: held-out gain > 2 SE, occupancy >= 3 %, nearest-pair distinctness
    (max of emission/transition TV >= 0.25) and merge loss above an AIC-type cost of its parameters.
    The BIC-type penalty is reported but not used (it is the single-compactness-score trap).  The first failing
    K ends the climb, and a whole-curve check is stored: no larger K may beat the chosen K on held-out fit."""
    ok = {}; D['aic_penalty_per_row_nats'] = D.n_free_values.diff()
    D['nearest_pair_tv'] = np.maximum(D.nearest_tvB, D.nearest_tvA)
    for K in D.index:
        if K == 1: ok[K] = True; continue
        r = D.loc[K]
        ok[K] = bool(r.heldout_gain > 2 * r.heldout_gain_se and r.min_occ >= 0.03 and r.nearest_pair_tv >= 0.25
                     and r.merge_loss_nats > r.aic_penalty_per_row_nats)
    D['row_passes'] = pd.Series(ok)
    K = 1
    for k in D.index:
        if ok[k]: K = k
        else: break
    D['heldout_minus_chosen'] = D.heldout_per_obs - D.heldout_per_obs[K]
    return K

# ----------------------------------------------------------------------------- final outputs
def canonical_order(p, X, M):
    occ = fb(p['pi'], p['A'], p['B'], X, M)[4][M].mean(0)
    o = np.argsort(-occ)
    return dict(pi=p['pi'][o], A=p['A'][np.ix_(o, o)], B=p['B'][o])

def main():
    t0 = time.time()
    d, ids, seqs, labels, V = load()
    X, M = pack(seqs); N = int(M.sum()); S = len(seqs)
    os.makedirs(OUT, exist_ok=True)
    pool = Pool(min(32, os.cpu_count() or 1), initializer=_set, initargs=(X, M, V))
    if CACHE and os.path.exists(CACHE):
        best, allfits, held, merge = pickle.load(open(CACHE, 'rb'))
    else:
        best, allfits, held, merge = run_selection(X, M, V, ids, pool)
        if CACHE: pickle.dump((best, allfits, held, merge), open(CACHE, 'wb'))
    print('selection stage done', time.time() - t0, flush=True)
    D = summarize(best, held, merge, N, V)
    Kc = choose(D)
    # extra independent restarts of the chosen candidate (reproducibility); they join its fit trace table
    rng = np.random.default_rng(MASTER_SEED + 1)
    jobs = [('random', Kc, int(rng.integers(2**31)), None, None) for _ in range(N_FINAL)]
    extra = pool.map(_fit_job, jobs, chunksize=1)
    pool.close()
    allfits[Kc] = sorted(allfits[Kc] + extra, key=lambda f: -f['obj'])
    if allfits[Kc][0]['obj'] > best[Kc]['obj'] + 1e-9:
        print('extra restarts improved chosen model: %.6f -> %.6f' % (best[Kc]['obj'], allfits[Kc][0]['obj']))
        stats = best[Kc]['stats']; best[Kc] = allfits[Kc][0]; best[Kc]['stats'] = row_stats(best[Kc], X, M)
        D.loc[Kc, 'objective'] = best[Kc]['obj']
        D.loc[Kc, 'bic'] = -2 * best[Kc]['obj'] * N + nfree(Kc, V) * np.log(N)
    D['chosen'] = (D.index == Kc).astype(int)
    pd.set_option('display.width', 250); pd.set_option('display.max_columns', 40)
    print(D.round(5).T); print('chosen K =', Kc)
    D.reset_index()[['candidate', 'n_free_values', 'objective', 'bic', 'chosen']].rename(columns={'bic': 'criterion'}) \
        .to_csv(os.path.join(OUT, 'candidate_summary.csv'), index=False)
    D.reset_index().to_csv(os.path.join(OUT, 'candidate_details.csv'), index=False)
    write_final(best, allfits, D, Kc, X, M, ids, seqs, labels, V, d)
    print('total time', time.time() - t0)

def write_final(best, allfits, D, K, X, M, ids, seqs, labels, V, d):
    N = int(M.sum()); S = len(ids)
    p = canonical_order(best[K], X, M)
    # polish to numerical convergence at the canonical labelling (already converged; guards ties)
    r = em(X, M, (p['pi'], p['A'], p['B']), tol=1e-12, iters=300)
    pi, A, B = r['pi'], r['A'], r['B']
    al, be, c, E, gam, ll = fb(pi, A, B, X, M)
    # weights in global_index order
    W = np.concatenate([gam[s, :len(seqs[s])] for s in range(S)])
    assert len(W) == len(d)
    np.save(os.path.join(OUT, 'local_weights.npy'), W)
    pd.DataFrame([(i, j, A[i, j]) for i in range(K) for j in range(K)], columns=['row', 'column', 'value']) \
        .to_csv(os.path.join(OUT, 'matrix_a.csv'), index=False)
    pd.DataFrame([(k, v, labels[v], B[k, v]) for k in range(K) for v in range(V)],
                 columns=['row', 'symbol', 'symbol_label', 'value']).to_csv(os.path.join(OUT, 'matrix_b.csv'), index=False)
    pd.DataFrame(dict(row=range(K), value=pi)).to_csv(os.path.join(OUT, 'vector_a.csv'), index=False)
    # expected transition counts
    w = (E[:, 1:] * be[:, 1:] / c[:, 1:, None]) * M[:, 1:, None]
    xi = A * np.einsum('sti,stj->ij', al[:, :-1], w)
    tot = xi.sum()
    rows = []
    for i in range(K):
        for j in range(K):
            rows.append((i, j, xi[i, j], xi[i, j] / tot, xi[i, j] / xi[i].sum()))
    pd.DataFrame(rows, columns=['row', 'column', 'weight', 'joint_fraction', 'conditional_value']) \
        .to_csv(os.path.join(OUT, 'neighbor_summary.csv'), index=False)
    lab = W.argmax(1)
    la = d[['sequence_id', 'position', 'global_index']].copy(); la['label'] = lab
    la.to_csv(os.path.join(OUT, 'local_assignments.csv'), index=False)
    # stream diagnostics
    sd = []
    for s, sid in enumerate(ids):
        g = gam[s, :len(seqs[s])]; l = g.argmax(1)
        ent = -(g * np.log(np.clip(g, 1e-300, None))).sum(1)
        sd.append((sid, len(seqs[s]), ll[s] / len(seqs[s]), ent.mean(), np.bincount(l, minlength=K).max() / len(l)))
    pd.DataFrame(sd, columns=['sequence_id', 'n_positions', 'mean_objective', 'weight_entropy_mean', 'dominant_label_fraction']) \
        .to_csv(os.path.join(OUT, 'stream_diagnostics.csv'), index=False)
    # fit trace: all restarts of the chosen model
    tr = []
    for run, f in enumerate(allfits[K]):
        t = f['trace']; rc = np.concatenate([[0.0], np.diff(t) / np.abs(t[:-1])])
        tr += [(run, s, t[s], rc[s]) for s in range(len(t))]
    pd.DataFrame(tr, columns=['run', 'step', 'objective', 'relative_change']).to_csv(os.path.join(OUT, 'fit_trace.csv'), index=False)
    make_figure(D, allfits, K, W, lab, pi, A, B, d, ids, seqs)
    reproducibility_report(allfits[K], (pi, A, B), K, X, M, r['obj'])

def make_figure(D, allfits, K, W, lab, pi, A, B, d, ids, seqs):
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(2, 3, figsize=(17, 9.5))
    Ks = D.index.values
    a = ax[0, 0]; a.plot(Ks, D.objective, 'o-', label='train'); a.plot(Ks, D.heldout_per_obs, 's-', label='held-out (LOSO)')
    a.axvline(K, color='k', ls=':'); a.set_xlabel('rows K'); a.set_ylabel('mean log-lik / obs'); a.legend(); a.set_title('fit vs. granularity')
    a = ax[0, 1]; a.plot(Ks, D.bic, 'o-', color='C2'); a.axvline(K, color='k', ls=':'); a.set_xlabel('rows K'); a.set_ylabel('BIC'); a.set_title('BIC')
    a = ax[0, 2]
    a.bar(Ks[1:], D.heldout_gain[1:] / D.heldout_gain_se[1:], 0.6, color='C0', label='held-out gain / SE')
    a.axhline(2, color='C0', ls='--', lw=.8); a.axhline(0, color='k', lw=.5)
    a.set_xlabel('rows K'); a.set_ylabel('held-out gain over K-1 (SE units)')
    a2 = a.twinx(); a2.plot(Ks[1:], D.merge_loss_nats[1:] / D.aic_penalty_per_row_nats[1:], 'o-', color='C1', label='merge loss / AIC cost')
    a2.set_yscale('log'); a2.axhline(1, color='C1', ls='--', lw=.8); a2.set_ylabel('merge loss / AIC cost (log)', color='C1')
    a.set_title('marginal value of the K-th row (dashed: thresholds)')
    a = ax[1, 0]; im = a.imshow(A, cmap='viridis'); a.set_title('matrix A (row→column)'); plt.colorbar(im, ax=a)
    a.set_xlabel('to row'); a.set_ylabel('from row')
    a = ax[1, 1]; im = a.imshow(B, aspect='auto', cmap='magma'); a.set_title('matrix B (row × symbol)'); plt.colorbar(im, ax=a)
    a.set_xlabel('symbol'); a.set_ylabel('row')
    a = ax[1, 2]; s0 = ids[0]; n0 = len(seqs[0]); sl = slice(0, min(300, n0))
    a.imshow(W[:n0][sl].T, aspect='auto', cmap='Greys', interpolation='nearest'); a.set_title(f'posterior weights, {s0}, first 300 positions')
    a.set_xlabel('position'); a.set_ylabel('row')
    fig.tight_layout(); fig.savefig(os.path.join(OUT, 'diagnostics.png'), dpi=110); plt.close(fig)

def reproducibility_report(fits, final, K, X, M, obj):
    """Restart agreement after Hungarian matching of rows on B."""
    pi, A, B = final; res = []
    for f in fits[:8]:
        C = np.abs(B[:, None] - f['B'][None]).sum(-1) * 0.5
        ri, ci = linear_sum_assignment(C)
        res.append((f['obj'], C[ri, ci].max(), np.abs(A - f['A'][np.ix_(ci, ci)]).max()))
    print('restart agreement (obj, max row TV_B, max |dA|) top-8 restarts:')
    for x in res: print('  %.6f  %.4f  %.4f' % x)

def sample_hmm(pi, A, B, lengths, rng):
    seqs = []
    for n in lengths:
        z = int(rng.choice(len(pi), p=pi)); x = np.empty(n, int)
        for t in range(n):
            x[t] = rng.choice(B.shape[1], p=B[z])
            z = int(rng.choice(len(pi), p=A[z]))
        seqs.append(x)
    return seqs

def sim_check():
    """Known-truth check: simulate from fitted models of known size, run the same selection pipeline
    (reduced restarts / grid 1..11) and report the K it recovers."""
    global KMAX, N_RANDOM, N_SPLIT, N_SWEEPS, CV_INITS
    KMAX, N_RANDOM, N_SPLIT, N_SWEEPS, CV_INITS = 11, 6, 2, 1, 2
    d, ids, seqs, labels, V = load()
    cs = pd.read_csv(os.path.join(OUT, 'candidate_summary.csv')); Kc = int(cs.candidate[cs.chosen == 1].iloc[0])
    A = pd.read_csv(os.path.join(OUT, 'matrix_a.csv')); B = pd.read_csv(os.path.join(OUT, 'matrix_b.csv')); P = pd.read_csv(os.path.join(OUT, 'vector_a.csv'))
    pi = P.value.values; A = A.pivot(index='row', columns='column', values='value').values
    B = B.pivot(index='row', columns='symbol', values='value').values
    lengths = [len(x) for x in seqs]; rows = []
    for truth_K, keep in [(Kc, list(range(Kc))), (5, None)]:
        if keep is None:    # a smaller truth: the 5 most-used rows, renormalised
            keep = list(range(5))
        p0 = norm_rows(pi[keep]); A0 = norm_rows(A[np.ix_(keep, keep)]); B0 = B[keep]
        sim = sample_hmm(p0, A0, B0, lengths, np.random.default_rng(100 + truth_K))
        X, M = pack(sim); N = int(M.sum())
        with Pool(min(32, os.cpu_count() or 1), initializer=_set, initargs=(X, M, V)) as pool:
            best, allfits, held, merge = run_selection(X, M, V, ids, pool)
        D = summarize(best, held, merge, N, V); Kh = choose(D)
        bicK = int(D.bic.idxmin()); heldK = int(D.heldout_per_obs.idxmax())
        print(f'SIM truth K={truth_K}: rule chooses {Kh}, BIC chooses {bicK}, held-out argmax {heldK}', flush=True)
        rows.append(dict(true_K=truth_K, chosen_K=Kh, bic_K=bicK, heldout_argmax_K=heldK))
        D.reset_index().to_csv(os.path.join(OUT, f'sim_candidates_trueK{truth_K}.csv'), index=False)
    pd.DataFrame(rows).to_csv(os.path.join(OUT, 'sim_check.csv'), index=False)

if __name__ == '__main__':
    if '--sim' in sys.argv: sim_check()
    else: main()
