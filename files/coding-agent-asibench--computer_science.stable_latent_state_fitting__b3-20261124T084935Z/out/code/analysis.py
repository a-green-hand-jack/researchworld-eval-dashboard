"""Discrete-emission HMM analysis (own NumPy implementation: scaled forward-backward + Baum-Welch EM).

Rows = hidden regimes. matrix_a = row-to-row transition matrix, matrix_b = per-row symbol distribution,
vector_a = stationary distribution of matrix_a (initial-state vector is fitted too, but 6 streams
determine it poorly). Objective everywhere = negative log-likelihood per observation (lower is better).
"""
import os
os.environ.setdefault('OMP_NUM_THREADS', '1')
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import json
import numpy as np
import pandas as pd
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'data')
OUT = os.path.join(HERE, 'results')
os.makedirs(OUT, exist_ok=True)

K_GRID = list(range(1, 11))
N_RESTARTS = 6          # full-data restarts per candidate
CV_FOLDS = 3            # folds over streams (stream i in fold i % 3)
CV_RESTARTS = 3
FINAL_RESTARTS = 8      # restarts reported in fit_trace for chosen K
MAX_ITERS = 400
TOL = 1e-7
SEED = 20240611
# selection thresholds
GAIN_TOL = 0.01         # nats/obs: marginal full-data gain of adding a row
CV_TOL = 0.002          # nats/obs: marginal held-out gain of adding a row
MIN_USAGE = 0.02        # every row must hold >= 2% of expected positions
MIN_JS = 0.05           # every pair of rows must differ in emissions (JS, nats)


# ---------------------------------------------------------------- data
def load():
    meta = json.load(open(os.path.join(DATA, 'metadata.json')))
    d = pd.read_csv(os.path.join(DATA, 'sequences.csv')).sort_values('global_index').reset_index(drop=True)
    M = len(meta['alphabet'])
    labels = {a['symbol']: a['label'] for a in meta['alphabet']}
    ids = list(dict.fromkeys(d.sequence_id))
    seqs = [d.loc[d.sequence_id == s].sort_values('position').symbol.values.astype(int) for s in ids]
    return d, ids, seqs, M, labels


def pack(seqs):
    S = len(seqs); T = max(len(s) for s in seqs)
    X = np.zeros((S, T), int); mask = np.zeros((S, T), bool)
    for i, s in enumerate(seqs):
        X[i, :len(s)] = s; mask[i, :len(s)] = True
    return X, mask


# ---------------------------------------------------------------- HMM
def estep(pi, A, B, X, mask):
    S, T = X.shape; K = len(pi)
    E = np.where(mask[:, :, None], B.T[X], 1.0)
    al = np.zeros((S, T, K)); c = np.ones((S, T))
    a = pi[None] * E[:, 0]; c[:, 0] = a.sum(1); al[:, 0] = a / c[:, 0, None]
    for t in range(1, T):
        a = (al[:, t - 1] @ A) * E[:, t]
        m = mask[:, t]
        ct = np.where(m, a.sum(1), 1.0)
        al[:, t] = np.where(m[:, None], a / ct[:, None], al[:, t - 1]); c[:, t] = ct
    be = np.ones((S, T, K))
    for t in range(T - 2, -1, -1):
        b = ((E[:, t + 1] * be[:, t + 1]) @ A.T) / c[:, t + 1, None]
        be[:, t] = np.where(mask[:, t + 1, None], b, 1.0)
    g = al * be
    g /= g.sum(2, keepdims=True)
    xi = np.zeros((K, K))
    for t in range(1, T):
        m = mask[:, t]
        if m.any():
            xi += al[m, t - 1].T @ (E[m, t] * be[m, t] / c[m, t, None])
    xi *= A
    logc = np.where(mask, np.log(c), 0.0)
    return g, xi, logc


def mstep(g, xi, X, mask, M, eps=1e-6):
    K = g.shape[2]
    pi = g[:, 0].sum(0) + eps; pi /= pi.sum()
    A = xi + eps; A /= A.sum(1, keepdims=True)
    B = np.zeros((K, M))
    for m in range(M):
        B[:, m] = (g * ((X == m) & mask)[:, :, None]).sum((0, 1))
    B += eps; B /= B.sum(1, keepdims=True)
    return pi, A, B


def fit(X, mask, K, M, seed):
    rng = np.random.default_rng(seed)
    n = mask.sum()
    pi = rng.dirichlet(np.ones(K))
    A = 0.6 * np.eye(K) + 0.4 * rng.dirichlet(np.ones(K), size=K)
    A /= A.sum(1, keepdims=True)
    B = rng.dirichlet(np.ones(M) * 1.5, size=K)
    trace = []
    for it in range(MAX_ITERS):
        g, xi, logc = estep(pi, A, B, X, mask)
        obj = -logc.sum() / n
        trace.append(obj)
        if it > 0 and abs(trace[-2] - obj) / abs(trace[-2]) < TOL:
            break
        pi, A, B = mstep(g, xi, X, mask, M)
    return dict(pi=pi, A=A, B=B, trace=np.array(trace), nll=trace[-1])


def n_free(K, M):
    return (K - 1) + K * (K - 1) + K * (M - 1)


def js(p, q):
    m = (p + q) / 2
    return 0.5 * (p * np.log(p / m)).sum() + 0.5 * (q * np.log(q / m)).sum()


def stationary(A):
    w, v = np.linalg.eig(A.T)
    s = np.real(v[:, np.argmax(np.real(w))]); s = np.abs(s)
    return s / s.sum()


# ---------------------------------------------------------------- jobs
_G = {}
def _init(seqs, M):
    _G['seqs'] = seqs; _G['M'] = M

def job(args):
    K, fold, r = args
    seqs, M = _G['seqs'], _G['M']
    seed = SEED + 10007 * K + 101 * (fold + 1) + r
    if fold < 0:
        X, m = pack(seqs)
        return args, fit(X, m, K, M, seed)
    tr = [i for i in range(len(seqs)) if i % CV_FOLDS != fold]
    te = [i for i in range(len(seqs)) if i % CV_FOLDS == fold]
    X, m = pack([seqs[i] for i in tr])
    f = fit(X, m, K, M, seed)
    Xt, mt = pack([seqs[i] for i in te])
    _, _, logc = estep(f['pi'], f['A'], f['B'], Xt, mt)
    f['test'] = -logc.sum() / mt.sum()
    return args, f


def run_grid(seqs, M, ks, n_restarts, cv_restarts, procs):
    jobs = [(K, -1, r) for K in ks for r in range(n_restarts)]
    jobs += [(K, fo, r) for K in ks for fo in range(CV_FOLDS) for r in range(cv_restarts)]
    jobs.sort(key=lambda j: -j[0])
    with Pool(procs, initializer=_init, initargs=(seqs, M)) as p:
        res = p.map(job, jobs, chunksize=1)
    return res


def evaluate_candidates(res, seqs, M, ks):
    X, mask = pack(seqs); n = mask.sum()
    rows = []; best = {}
    for K in ks:
        full = [f for (a, f) in res if a[0] == K and a[1] < 0]
        b = min(full, key=lambda f: f['nll']); best[K] = b
        nl = sorted(f['nll'] for f in full)
        cv = np.mean([min(f['test'] for (a, f) in res if a[0] == K and a[1] == fo) for fo in range(CV_FOLDS)])
        g, _, _ = estep(b['pi'], b['A'], b['B'], X, mask)
        use = g[mask].mean(0)
        ent = -(g * np.log(g + 1e-300)).sum(2)[mask].mean()
        Bm = b['B']; Am = b['A']
        pj = [js(Bm[i], Bm[j]) for i in range(K) for j in range(i)]
        pa = [js(Am[i], Am[j]) for i in range(K) for j in range(i)]
        k = n_free(K, M)
        rows.append(dict(K=K, nll=nl[0], k=k, bic=2 * nl[0] * n + k * np.log(n), cv=cv,
                         restart_agree=int(sum(abs(x - nl[0]) < 2e-4 for x in nl)), n_restarts=len(nl),
                         min_usage=use.min(), mean_entropy=ent, mean_maxw=g.max(2)[mask].mean(),
                         min_js_b=min(pj) if pj else np.nan, min_js_a=min(pa) if pa else np.nan))
    return pd.DataFrame(rows), best


def select_k(df):
    """Smallest K whose next row no longer buys a material gain (full-data and held-out), with all rows
    nontrivially used and mutually distinct; K-1 -> K gain must itself have been material."""
    ks = list(df.K)
    for i, K in enumerate(ks[:-1]):
        r = df.iloc[i]; nx = df.iloc[i + 1]
        if r.min_usage < MIN_USAGE: continue
        if K > 1 and r.min_js_b < MIN_JS: continue
        if (r.nll - nx.nll) < GAIN_TOL and (r.cv - nx.cv) < CV_TOL:
            return K
    return ks[-1]


# ---------------------------------------------------------------- main
def main():
    d, ids, seqs, M, labels = load()
    X, mask = pack(seqs); n = mask.sum()
    procs = min(16, os.cpu_count() or 1)
    res = run_grid(seqs, M, K_GRID, N_RESTARTS, CV_RESTARTS, procs)
    df, best = evaluate_candidates(res, seqs, M, K_GRID)
    Kc = select_k(df)
    df['gain_nll'] = -df.nll.diff(); df['gain_cv'] = -df.cv.diff()
    print(df.round(4).to_string())
    print('chosen K =', Kc)
    df.assign(chosen=(df.K == Kc).astype(int)).to_csv(os.path.join(OUT, 'candidate_detail.csv'), index=False)
    pd.DataFrame(dict(candidate=df.K, n_free_values=df.k, objective=df.nll, criterion=df.bic,
                      chosen=(df.K == Kc).astype(int))).to_csv(os.path.join(OUT, 'candidate_summary.csv'), index=False)

    # ---- final model: independent restarts, best kept (restarts re-seeded and run longer-tol identical)
    with Pool(procs, initializer=_init, initargs=(seqs, M)) as p:
        finals = [f for (_, f) in p.map(job, [(Kc, -1, 500 + r) for r in range(FINAL_RESTARTS)], chunksize=1)]
    # include candidate-stage fits too for the choice of best optimum
    fin = min(finals + [best[Kc]], key=lambda f: f['nll'])
    pi, A, B = fin['pi'], fin['A'], fin['B']
    g, xi, logc = estep(pi, A, B, X, mask)
    # canonical labelling: rows sorted by expected usage, descending
    order = np.argsort(-g[mask].mean(0))
    pi, A, B = pi[order], A[np.ix_(order, order)], B[order]
    g, xi, logc = estep(pi, A, B, X, mask)
    K = Kc

    # restart reproducibility: compare each restart's solution with the best one (after row matching by B)
    from scipy.optimize import linear_sum_assignment
    def match_dist(f):
        C = np.array([[np.abs(B[i] - f['B'][j]).sum() / 2 for j in range(K)] for i in range(K)])
        r, c = linear_sum_assignment(C)
        return C[r, c].mean()
    repro = [dict(run=i, nll=f['nll'], delta_nll=f['nll'] - fin['nll'], mean_tv_B_vs_final=match_dist(f)) for i, f in enumerate(finals)]

    # ---- fit_trace
    tr = []
    for i, f in enumerate(finals):
        t = f['trace']
        for s, o in enumerate(t):
            tr.append((i, s, o, 0.0 if s == 0 else (t[s - 1] - o) / abs(t[s - 1])))
    pd.DataFrame(tr, columns=['run', 'step', 'objective', 'relative_change']).to_csv(os.path.join(OUT, 'fit_trace.csv'), index=False)

    # ---- matrices
    pd.DataFrame([(i, j, A[i, j]) for i in range(K) for j in range(K)], columns=['row', 'column', 'value']).to_csv(
        os.path.join(OUT, 'matrix_a.csv'), index=False)
    pd.DataFrame([(i, m, labels[m], B[i, m]) for i in range(K) for m in range(M)],
                 columns=['row', 'symbol', 'symbol_label', 'value']).to_csv(os.path.join(OUT, 'matrix_b.csv'), index=False)
    st = stationary(A)
    pd.DataFrame(dict(row=range(K), value=st)).to_csv(os.path.join(OUT, 'vector_a.csv'), index=False)

    # ---- per-position outputs in global_index order
    W = np.zeros((len(d), K)); lab = np.zeros(len(d), int); pos_obj = np.zeros(len(d))
    sdiag = []
    for si, sid in enumerate(ids):
        L = len(seqs[si])
        gi = d.loc[d.sequence_id == sid].sort_values('position').global_index.values
        w = g[si, :L]; W[gi] = w; lab[gi] = w.argmax(1); pos_obj[gi] = -logc[si, :L]
        ent = -(w * np.log(w + 1e-300)).sum(1)
        sdiag.append(dict(sequence_id=sid, n_positions=L, mean_objective=-logc[si, :L].mean(),
                          weight_entropy_mean=ent.mean(),
                          dominant_label_fraction=np.bincount(w.argmax(1), minlength=K).max() / L))
    np.save(os.path.join(OUT, 'local_weights.npy'), W)
    pd.DataFrame(dict(sequence_id=d.sequence_id, position=d.position, global_index=d.global_index, label=lab)).to_csv(
        os.path.join(OUT, 'local_assignments.csv'), index=False)
    pd.DataFrame(sdiag).to_csv(os.path.join(OUT, 'stream_diagnostics.csv'), index=False)

    # ---- neighbor summary (posterior expected transition statistics)
    tot = xi.sum(); rowtot = xi.sum(1)
    pd.DataFrame([(i, j, rowtot[i] / tot, xi[i, j] / tot, xi[i, j] / rowtot[i]) for i in range(K) for j in range(K)],
                 columns=['row', 'column', 'weight', 'joint_fraction', 'conditional_value']).to_csv(
        os.path.join(OUT, 'neighbor_summary.csv'), index=False)

    # ---- numerical diagnostics
    hard = np.bincount(lab, minlength=K) / len(lab)
    diag = dict(
        chosen_K=int(Kc), n_obs=int(n), objective_nll_per_obs=float(fin['nll']),
        max_row_sum_err_A=float(np.abs(A.sum(1) - 1).max()), max_row_sum_err_B=float(np.abs(B.sum(1) - 1).max()),
        pi_sum_err=float(abs(st.sum() - 1)), stationarity_err=float(np.abs(st @ A - st).max()),
        max_weight_sum_err=float(np.abs(W.sum(1) - 1).max()), min_weight=float(W.min()),
        neighbor_conditional_vs_A_maxabs=float(np.abs(xi / rowtot[:, None] - A).max()),
        weighted_usage=(W.mean(0)).round(4).tolist(), hard_label_usage=hard.round(4).tolist(),
        usage_vs_stationary_maxabs=float(np.abs(W.mean(0) - st).max()),
        restart_delta_nll=[float(r['delta_nll']) for r in repro],
        restart_tv_B=[float(r['mean_tv_B_vs_final']) for r in repro],
        mean_posterior_max=float(W.max(1).mean()), frac_positions_maxw_below_0_6=float((W.max(1) < 0.6).mean()),
        mean_objective_check=float(pos_obj.mean()),
        selection=dict(rule=f'smallest K with min_usage>={MIN_USAGE}, min JS_B>={MIN_JS}, next-row gain_nll<{GAIN_TOL} and gain_cv<{CV_TOL}'),
    )
    json.dump(diag, open(os.path.join(OUT, 'diagnostics.json'), 'w'), indent=1)
    print(json.dumps(diag, indent=1))
    make_figure(df, Kc, A, B, fin, finals, W, lab, tr, labels)
    return df, Kc


def make_figure(df, Kc, A, B, fin, finals, W, lab, tr, labels):
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    K = Kc
    ink, mute, hue, hue2 = '#222222', '#777777', '#2a6fb0', '#c4622d'
    plt.rcParams.update({'font.size': 9, 'axes.spines.top': False, 'axes.spines.right': False, 'text.color': ink,
                         'axes.edgecolor': mute, 'axes.labelcolor': ink, 'xtick.color': mute, 'ytick.color': mute})
    fig, ax = plt.subplots(2, 3, figsize=(16, 9))
    a = ax[0, 0]
    a.plot(df.K, df.bic / df.bic.min(), '-o', color=hue, ms=4, label='BIC / min BIC')
    a.set_xlabel('rows K'); a.set_ylabel('BIC / min BIC', color=hue)
    a.set_title('Model-size comparison'); a.axvline(Kc, color=mute, ls=':')
    a2 = a.twiny() if False else None
    b = ax[0, 1]
    b.plot(df.K, df.cv, '-s', color=hue2, ms=4, label='held-out nll (3-fold by stream)')
    b.plot(df.K, df.nll, '-o', color=hue, ms=4, label='train nll')
    b.set_xlabel('rows K'); b.set_ylabel('nll per symbol (nats)'); b.axvline(Kc, color=mute, ls=':'); b.legend(frameon=False)
    b.set_title('Fit and held-out fit')
    c = ax[0, 2]
    c.bar(df.K[1:] - 0.2, df.gain_nll[1:], width=0.4, color=hue, label='train gain K-1 to K')
    c.bar(df.K[1:] + 0.2, df.gain_cv[1:], width=0.4, color=hue2, label='held-out gain')
    c.axhline(GAIN_TOL, color=mute, ls='--', lw=1); c.axvline(Kc + 0.5, color=mute, ls=':')
    c.set_xlabel('rows K'); c.set_ylabel('marginal gain (nats/symbol)'); c.legend(frameon=False)
    c.set_title(f'Marginal gains (dashed = {GAIN_TOL}); chosen K={Kc}')
    d_ = ax[1, 0]
    im = d_.imshow(A, cmap='Blues', vmin=0, vmax=max(0.5, A.max()))
    d_.set_title('matrix_a: row-to-row transitions'); d_.set_xlabel('next row'); d_.set_ylabel('row')
    d_.set_xticks(range(K)); d_.set_yticks(range(K)); plt.colorbar(im, ax=d_, shrink=0.8)
    e = ax[1, 1]
    im = e.imshow(B, aspect='auto', cmap='Blues'); e.set_title('matrix_b: symbol usage per row')
    e.set_xlabel('symbol'); e.set_ylabel('row'); e.set_yticks(range(K)); plt.colorbar(im, ax=e, shrink=0.8)
    f = ax[1, 2]
    t = pd.DataFrame(tr, columns=['run', 'step', 'objective', 'relative_change'])
    for r, g_ in t.groupby('run'):
        f.plot(g_.step + 1, g_.objective, color=hue, alpha=0.6, lw=1)
    f.set_xscale('log'); f.set_xlabel('EM step'); f.set_ylabel('nll per symbol')
    f.set_title(f'Fit traces, {len(finals)} restarts at K={K}')
    f.text(0.97, 0.9, f"max weight mean {W.max(1).mean():.2f}\nusage min {W.mean(0).min():.3f}", transform=f.transAxes, ha='right', va='top', color=mute)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, 'diagnostics.png'), dpi=130)


if __name__ == '__main__':
    main()
