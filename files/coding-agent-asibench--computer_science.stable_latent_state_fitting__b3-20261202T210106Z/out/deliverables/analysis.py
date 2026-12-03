"""Order-dependent latent-regime analysis of categorical streams.

A discrete hidden Markov model (initial vector, row-to-row transition matrix,
row-to-symbol emission matrix) is fitted with a hand-written, batched
scaled forward-backward EM (NumPy only).  Several row counts are compared on
likelihood, BIC/AIC, cross-validated (leave-streams-out) likelihood, marginal
gains, row usage, assignment uncertainty and row distinctness; the final
granularity is selected from that whole table (see `select_candidate`).
"""
import os
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
import json
import pickle
import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "results")
CACHE = os.path.join(OUT, "_cache.pkl")
os.makedirs(OUT, exist_ok=True)

KS = list(range(1, 11))
N_RESTARTS = 24        # restarts per candidate (batched)
CV_RESTARTS = 3        # random restarts per CV fold (+1 warm start)
MAX_ITER = 1500
TOL = 1e-8             # relative objective change for convergence
EPS = 1e-6             # smoothing floor in the M-step
MIN_USAGE = 0.03       # a row is "nontrivial" if it carries >=3% of the mass
MIN_JS = 0.02          # rows must differ by at least this JS (nats) in symbol usage
                       # or in next-symbol ordering behaviour
T_MIN = 3.0            # paired t over held-out streams required for a granularity step
SEED = 20240611


# ----------------------------------------------------------------------------
# data
# ----------------------------------------------------------------------------
def load():
    meta = json.load(open(os.path.join(DATA, "metadata.json")))
    d = pd.read_csv(os.path.join(DATA, "sequences.csv")).sort_values("global_index")
    d = d.reset_index(drop=True)
    assert (d.global_index.values == np.arange(len(d))).all()
    ids, seqs, gidx = [], [], []
    for sid, g in d.groupby("sequence_id", sort=True):
        g = g.sort_values("position")
        ids.append(sid)
        seqs.append(g.symbol.values.astype(int))
        gidx.append(g.global_index.values)
    # valid-position order of the padded array must equal global_index order
    assert (np.concatenate(gidx) == np.arange(len(d))).all()
    labels = {a["symbol"]: a["label"] for a in meta["alphabet"]}
    V = len(meta["alphabet"])
    S, T = len(seqs), max(len(s) for s in seqs)
    X = np.zeros((S, T), int)
    M = np.zeros((S, T), bool)
    for i, s in enumerate(seqs):
        X[i, :len(s)] = s
        M[i, :len(s)] = True
    return d, ids, seqs, X, M, V, labels


# ----------------------------------------------------------------------------
# batched HMM EM.  Batch axis r = independent runs (restarts / CV folds).
# arrays: A (R,K,K), B (R,K,V), pi (R,K); sequence weights W (R,S)
# ----------------------------------------------------------------------------
def estep(X, M, A, B, pi, W):
    R, K, _ = A.shape
    S, T = X.shape
    E = np.ones((T, R, S, K))
    Eg = B[:, :, X]                                  # R,K,S,T
    E[:] = np.where(M.T[:, None, :, None], Eg.transpose(3, 0, 2, 1), 1.0)
    al = np.empty((T, R, S, K))
    c = np.ones((T, R, S))
    a = pi[:, None, :] * E[0]
    c[0] = a.sum(-1)
    al[0] = a / c[0][..., None]
    for t in range(1, T):
        a = np.matmul(al[t - 1], A) * E[t]
        ct = a.sum(-1)
        m = M[:, t][None, :]
        ct = np.where(m, ct, 1.0)
        c[t] = ct
        al[t] = np.where(m[..., None], a / ct[..., None], al[t - 1])
    be = np.ones((T, R, S, K))
    At = A.transpose(0, 2, 1)
    for t in range(T - 2, -1, -1):
        v = np.matmul(E[t + 1] * be[t + 1], At) / c[t + 1][..., None]
        be[t] = np.where(M[:, t + 1][None, :, None], v, 1.0)
    gam = (al * be) * M.T[:, None, :, None]          # T,R,S,K
    ll_seq = np.log(c).sum(0)                         # R,S
    # expected transition counts
    w = (E[1:] * be[1:] / c[1:][..., None]) * M.T[1:, None, :, None]
    Tm = T - 1
    a1 = al[:-1].transpose(1, 0, 2, 3).reshape(R, Tm * S, K)
    w1 = w.transpose(1, 0, 2, 3).reshape(R, Tm * S, K)
    Wr = np.repeat(W[:, None, :], Tm, axis=1).reshape(R, Tm * S, 1)
    xi = A * np.matmul(a1.transpose(0, 2, 1), w1 * Wr)
    gam = gam.transpose(1, 2, 0, 3)                   # R,S,T,K
    return ll_seq, gam, xi, c


def mstep(X, M, gam, xi, W, V):
    R, S, T, K = gam.shape
    seq_of_pos = np.repeat(np.arange(S), M.sum(1))
    g = gam[:, M, :] * W[:, seq_of_pos][:, :, None]    # R,N,K
    onehot = np.zeros((M.sum(), V))
    onehot[np.arange(M.sum()), X[M]] = 1.0
    Bn = np.matmul(g.transpose(0, 2, 1), onehot)       # R,K,V
    pn = (gam[:, :, 0, :] * W[:, :, None]).sum(1)      # R,K
    pi = pn + EPS
    pi /= pi.sum(-1, keepdims=True)
    A = xi + EPS
    A /= A.sum(-1, keepdims=True)
    B = Bn + EPS
    B /= B.sum(-1, keepdims=True)
    return A, B, pi


def random_init(R, K, V, rng, X, M):
    mar = np.bincount(X[M], minlength=V) + 1.0
    mar /= mar.sum()
    A = np.empty((R, K, K))
    for r in range(R):
        stick = rng.uniform(0, 0.8) if r % 2 else 0.0
        A[r] = (1 - stick) * rng.dirichlet(np.ones(K), size=K) + stick * np.eye(K)
    B = np.stack([rng.dirichlet(mar * V + 0.2, size=K) for _ in range(R)])
    pi = rng.dirichlet(np.ones(K), size=R)
    return A, B, pi


def run_em(X, M, W, init, V, max_iter=MAX_ITER, tol=TOL):
    """Batched EM.  Returns params, per-run objective traces (mean -loglik per
    training observation) and per-run number of iterations until convergence."""
    A, B, pi = init
    R = A.shape[0]
    Ntr = (W * M.sum(1)[None, :]).sum(1)
    traces = []
    done = np.zeros(R, bool)
    n_iter = np.full(R, max_iter)
    frozen = [None] * R
    for it in range(max_iter):
        ll_seq, gam, xi, _ = estep(X, M, A, B, pi, W)
        obj = -(ll_seq * W).sum(1) / Ntr
        traces.append(obj)
        An, Bn, pin = mstep(X, M, gam, xi, W, B.shape[2])
        # freeze converged runs (keep their parameters at the converged value)
        if it > 0:
            rel = np.abs(traces[-2] - obj) / np.abs(traces[-2])
            newly = (rel < tol) & ~done
            n_iter[newly] = it + 1
            done |= newly
        upd = ~done
        A[upd], B[upd], pi[upd] = An[upd], Bn[upd], pin[upd]
        if done.all():
            break
    return (A, B, pi), np.array(traces), n_iter


# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------
def n_free(K, V):
    return (K - 1) + K * (K - 1) + K * (V - 1)


def js(p, q):
    m = 0.5 * (p + q)
    f = lambda a, b: np.sum(np.where(a > 0, a * np.log(a / b), 0.0))
    return 0.5 * f(p, m) + 0.5 * f(q, m)


def min_pair_js(P):
    K = len(P)
    if K < 2:
        return np.nan
    return min(js(P[i], P[j]) for i in range(K) for j in range(i + 1, K))


def canonical_order(A, B, pi, gam_mean):
    order = np.argsort(-gam_mean)
    return A[np.ix_(order, order)], B[order], pi[order], order


def fit_candidate(args):
    """Main fit + CV for one row count K."""
    K, X, M, V = args
    S = X.shape[0]
    rng = np.random.default_rng(SEED + 1000 * K)
    W = np.ones((N_RESTARTS, S))
    init = random_init(N_RESTARTS, K, V, rng, X, M)
    (A, B, pi), tr, nit = run_em(X, M, W, init, V)
    ll_seq, _, _, _ = estep(X, M, A, B, pi, W)
    obj = -ll_seq.sum(1) / M.sum()
    best = int(np.argmin(obj))
    main = dict(K=K, A=A, B=B, pi=pi, traces=tr, n_iter=nit, obj=obj, best=best)
    # leave-one-stream-out CV (R = S folds x (CV_RESTARTS random + 1 warm start))
    nrun = S * (CV_RESTARTS + 1)
    fold = np.repeat(np.arange(S), CV_RESTARTS + 1)
    Wc = np.ones((nrun, S))
    Wc[np.arange(nrun), fold] = 0.0
    A0, B0, p0 = random_init(nrun, K, V, rng, X, M)
    warm = np.arange(nrun) % (CV_RESTARTS + 1) == CV_RESTARTS
    A0[warm], B0[warm], p0[warm] = A[best], B[best], pi[best]
    (Ac, Bc, pc), trc, _ = run_em(X, M, Wc, (A0, B0, p0), V, max_iter=600, tol=1e-7)
    llc, _, _, _ = estep(X, M, Ac, Bc, pc, Wc)
    trainobj = -(llc * Wc).sum(1) / (Wc * M.sum(1)[None]).sum(1)
    held = np.zeros(S)
    for s in range(S):
        idx = np.where(fold == s)[0]
        b = idx[np.argmin(trainobj[idx])]
        held[s] = llc[b, s]
    main["cv_ll"] = held
    main["cv_nll_per_obs"] = -held.sum() / M.sum()
    return main


def posterior(X, M, A, B, pi):
    ll_seq, gam, xi, c = estep(X, M, A[None], B[None], pi[None], np.ones((1, X.shape[0])))
    return ll_seq[0], gam[0], xi[0], c[:, 0, :]


def candidate_metrics(X, M, V, res):
    """Per-candidate diagnostics of the best restart."""
    K, b = res["K"], res["best"]
    A, B, pi = res["A"][b], res["B"][b], res["pi"][b]
    ll_seq, gam, xi, c = posterior(X, M, A, B, pi)
    g = gam[M]                                        # N,K
    N = M.sum()
    usage = g.mean(0)
    ent = -(g * np.log(np.clip(g, 1e-300, None))).sum(1)
    nxt = A @ B                                       # next-symbol law per row
    # local ordering behaviour: joint (previous row -> next symbol) distance
    obj = res["obj"]
    near = np.sum(obj <= obj[b] + 1e-4)
    nobj = -ll_seq.sum() / N
    return dict(
        K=K, n_free=n_free(K, V), nll=nobj, bic=2 * N * nobj + n_free(K, V) * np.log(N),
        aic=2 * N * nobj + 2 * n_free(K, V), cv_nll=res["cv_nll_per_obs"],
        min_usage=usage.min(), n_nontrivial=int((usage >= MIN_USAGE).sum()),
        mean_entropy=ent.mean(), mean_entropy_norm=ent.mean() / np.log(K) if K > 1 else 0.0,
        mean_max_weight=g.max(1).mean(),
        min_js_symbols=min_pair_js(B), min_js_next=min_pair_js(nxt),
        restarts_near_best=int(near), best_obj_gap=float(np.sort(obj)[1] - np.sort(obj)[0]) if len(obj) > 1 else 0.0,
    )


def select_candidate(tab):
    """Choose the row count from the whole comparison table.

    Every candidate is compared on: training NLL, BIC (and its per-parameter
    cost expressed as a required NLL gain), leave-one-stream-out held-out NLL
    (per-stream paired gains), row usage, assignment certainty and row
    distinctness (symbol usage and next-symbol ordering behaviour).

    Granularity K is accepted over K-1 only if the step is supported by
      (a) a positive training gain,
      (b) a held-out gain that is positive on *every* held-out stream and
          whose paired t statistic across streams exceeds T_MIN (so it is a
          reproducible out-of-sample gain, not one-step noise on one stream),
      (c) K being admissible: every row nontrivially used (>= MIN_USAGE of
          the mass) and every pair of rows distinct (JS >= MIN_JS) in symbol
          usage or in next-symbol (local ordering) behaviour.
    The first unsupported step ends the search.  BIC is reported but is not
    the sole arbiter: with ~12k observations over a 32-symbol alphabet it is
    very conservative, and here it stops at a granularity where held-out
    likelihood still improves consistently on every stream.
    """
    tab = tab.copy().reset_index(drop=True)
    N = tab.attrs["N"]
    cv = tab.attrs["cv"]
    thr = np.log(N) / N / 2.0                          # BIC cost of 1 param, per-obs NLL units
    tab["admissible"] = [bool((r.min_usage >= MIN_USAGE) and
                              (r.K == 1 or max(r.min_js_symbols, r.min_js_next) >= MIN_JS))
                         for _, r in tab.iterrows()]
    gain = -tab.nll.diff().fillna(0).values            # nll_{K-1} - nll_K
    cvgain = -tab.cv_nll.diff().fillna(0).values
    dparam = tab.n_free.diff().fillna(0).values
    tstat, pos = np.zeros(len(tab)), np.zeros(len(tab))
    for i in range(1, len(tab)):
        dd = cv[tab.K[i]] - cv[tab.K[i - 1]]
        sd = dd.std(ddof=1)
        tstat[i] = dd.mean() / (sd / np.sqrt(len(dd))) if sd > 0 else np.inf
        pos[i] = (dd > 0).mean()
    tab["gain"], tab["cv_gain"] = gain, cvgain
    tab["bic_threshold_gain"] = dparam * thr
    tab["cv_gain_t"], tab["cv_gain_frac_streams_positive"] = tstat, pos
    chosen = int(tab.K.iloc[0])
    for i in range(1, len(tab)):
        if gain[i] > 0 and pos[i] == 1.0 and tstat[i] >= T_MIN and tab.admissible[i]:
            chosen = int(tab.K.iloc[i])
        else:
            break
    return chosen, tab


# ----------------------------------------------------------------------------
def main():
    d, ids, seqs, X, M, V, labels = load()
    N = int(M.sum())
    if os.path.exists(CACHE):
        results = pickle.load(open(CACHE, "rb"))
    else:
        with Pool(4) as p:
            results = p.map(fit_candidate, [(K, X, M, V) for K in sorted(KS, reverse=True)], chunksize=1)
        results = sorted(results, key=lambda r: r["K"])
        pickle.dump(results, open(CACHE, "wb"))
    tab = pd.DataFrame([candidate_metrics(X, M, V, r) for r in results])
    tab.attrs["N"] = N
    tab.attrs["cv"] = {r["K"]: r["cv_ll"] for r in results}
    chosen, tab = select_candidate(tab)
    print(tab.round(4).to_string())
    print("chosen K =", chosen)

    # ---------------- final model --------------------------------------
    res = next(r for r in results if r["K"] == chosen)
    b = res["best"]
    A, B, pi = res["A"][b].copy(), res["B"][b].copy(), res["pi"][b].copy()
    ll_seq, gam, xi, c = posterior(X, M, A, B, pi)
    g_all = gam[M]
    order = np.argsort(-g_all.mean(0))                 # canonical order: usage descending
    A, B, pi = A[np.ix_(order, order)], B[order], pi[order]
    ll_seq, gam, xi, c = posterior(X, M, A, B, pi)
    K = chosen
    g = gam[M]
    lab = g.argmax(1)

    # candidate_summary
    pd.DataFrame(dict(candidate=tab.K, n_free_values=tab.n_free, objective=tab.nll,
                      criterion=tab.bic, chosen=(tab.K == chosen).astype(int))
                 ).to_csv(os.path.join(OUT, "candidate_summary.csv"), index=False)
    tab.to_csv(os.path.join(OUT, "candidate_details.csv"), index=False)

    rows = np.repeat(np.arange(K), K)
    pd.DataFrame(dict(row=rows, column=np.tile(np.arange(K), K), value=A.ravel())
                 ).to_csv(os.path.join(OUT, "matrix_a.csv"), index=False)
    pd.DataFrame(dict(row=np.repeat(np.arange(K), V), symbol=np.tile(np.arange(V), K),
                      symbol_label=[labels[s] for s in np.tile(np.arange(V), K)],
                      value=B.ravel())).to_csv(os.path.join(OUT, "matrix_b.csv"), index=False)
    pd.DataFrame(dict(row=np.arange(K), value=pi)).to_csv(os.path.join(OUT, "vector_a.csv"), index=False)

    # fit trace: every restart of the chosen K, until its own convergence
    tr = []
    for r in range(res["traces"].shape[1]):
        o = res["traces"][:n_it(res, r), r]
        rel = np.r_[np.nan, np.abs(np.diff(o)) / np.abs(o[:-1])]
        tr.append(pd.DataFrame(dict(run=r, step=np.arange(len(o)), objective=o, relative_change=rel)))
    pd.concat(tr).to_csv(os.path.join(OUT, "fit_trace.csv"), index=False)

    np.save(os.path.join(OUT, "local_weights.npy"), g)

    # neighbour summary (expected transition counts at the final parameters)
    tot = xi.sum()
    cond = xi / xi.sum(1, keepdims=True)
    pd.DataFrame(dict(row=rows, column=np.tile(np.arange(K), K), weight=xi.ravel(),
                      joint_fraction=(xi / tot).ravel(), conditional_value=cond.ravel())
                 ).to_csv(os.path.join(OUT, "neighbor_summary.csv"), index=False)

    pd.DataFrame(dict(sequence_id=d.sequence_id.values, position=d.position.values,
                      global_index=d.global_index.values, label=lab)
                 ).to_csv(os.path.join(OUT, "local_assignments.csv"), index=False)

    sd = []
    off = 0
    for i, sid in enumerate(ids):
        n = int(M[i].sum())
        gi = g[off:off + n]
        e = -(gi * np.log(np.clip(gi, 1e-300, None))).sum(1)
        l = lab[off:off + n]
        sd.append(dict(sequence_id=sid, n_positions=n, mean_objective=-np.log(c[:n, i]).mean(),
                       weight_entropy_mean=e.mean(),
                       dominant_label_fraction=np.bincount(l, minlength=K).max() / n))
        off += n
    sd = pd.DataFrame(sd)
    sd.to_csv(os.path.join(OUT, "stream_diagnostics.csv"), index=False)

    # ---------------- numerical diagnostics ------------------------------
    diag = {}
    diag["chosen_K"] = K
    diag["A_row_sum_maxdev"] = float(np.abs(A.sum(1) - 1).max())
    diag["B_row_sum_maxdev"] = float(np.abs(B.sum(1) - 1).max())
    diag["pi_sum_dev"] = float(abs(pi.sum() - 1))
    diag["weights_row_sum_maxdev"] = float(np.abs(g.sum(1) - 1).max())
    diag["all_finite"] = bool(np.isfinite(A).all() and np.isfinite(B).all() and np.isfinite(g).all())
    diag["neighbor_cond_vs_A_maxabs"] = float(np.abs(cond - A).max())
    # M-step fixed point: re-estimate B from the weights
    onehot = np.zeros((N, V)); onehot[np.arange(N), X[M]] = 1
    Bre = g.T @ onehot; Bre /= Bre.sum(1, keepdims=True)
    diag["B_vs_weights_reestimate_maxabs"] = float(np.abs(Bre - B).max())
    diag["stationary_vs_usage_maxabs"] = float(np.abs(stationary(A) - g.mean(0)).max())
    # reproducibility across restarts: objective spread and matched-parameter distance
    obj = res["obj"]
    diag["restart_best_obj"] = float(obj.min())
    diag["restart_n_within_1e-4_of_best"] = int((obj <= obj.min() + 1e-4).sum())
    diag["restart_obj_spread_top_group"] = float(np.ptp(obj[obj <= obj.min() + 1e-4]))
    near = np.where(obj <= obj.min() + 1e-3)[0]
    dists = []
    for r in near:
        if r == b:
            continue
        dists.append(matched_dist(A, B, res["A"][r], res["B"][r]))
    diag["restart_matched_B_maxabs_vs_best"] = [float(x[0]) for x in dists]
    diag["restart_matched_A_maxabs_vs_best"] = [float(x[1]) for x in dists]
    # independent refit with different seed
    rng = np.random.default_rng(SEED + 777)
    W = np.ones((12, X.shape[0]))
    (A2, B2, p2), tr2, _ = run_em(X, M, W, random_init(12, K, V, rng, X, M), V)
    ll2, _, _, _ = estep(X, M, A2, B2, p2, W)
    o2 = -ll2.sum(1) / N
    j = int(np.argmin(o2))
    d2 = matched_dist(A, B, A2[j], B2[j])
    diag["independent_refit_obj"] = float(o2[j])
    diag["independent_refit_obj_diff"] = float(o2[j] - obj.min())
    diag["independent_refit_matched_B_maxabs"] = float(d2[0])
    diag["independent_refit_matched_A_maxabs"] = float(d2[1])
    diag["independent_refit_label_agreement"] = float(label_agreement(X, M, A, B, pi, A2[j], B2[j], p2[j]))
    # determinism check: re-run best restart start and compare objective
    diag["final_nll_per_obs"] = float(-ll_seq.sum() / N)
    diag["usage"] = [float(x) for x in g.mean(0)]
    diag["mean_posterior_entropy_nats"] = float(sd.weight_entropy_mean.mul(sd.n_positions).sum() / N)
    diag["mean_max_weight"] = float(g.max(1).mean())
    diag["label_fraction"] = [float(x) for x in np.bincount(lab, minlength=K) / N]
    diag["min_js_symbols"] = float(min_pair_js(B))
    diag["min_js_next_symbol"] = float(min_pair_js(A @ B))
    diag["selection_table"] = tab.round(6).to_dict(orient="records")
    json.dump(diag, open(os.path.join(OUT, "diagnostics.json"), "w"), indent=1, default=float)
    print(json.dumps({k: v for k, v in diag.items() if k != "selection_table"}, indent=1))

    make_figure(tab, chosen, A, B, pi, g, res, sd)


def n_it(res, r):
    return int(res["n_iter"][r])


def stationary(A):
    w, v = np.linalg.eig(A.T)
    s = np.real(v[:, np.argmax(np.real(w))])
    return s / s.sum()


def matched_dist(A, B, A2, B2):
    cost = ((B[:, None, :] - B2[None, :, :]) ** 2).sum(-1)
    r, c = linear_sum_assignment(cost)
    perm = c[np.argsort(r)]
    return np.abs(B - B2[perm]).max(), np.abs(A - A2[np.ix_(perm, perm)]).max()


def label_agreement(X, M, A, B, pi, A2, B2, p2):
    cost = ((B[:, None, :] - B2[None, :, :]) ** 2).sum(-1)
    r, c = linear_sum_assignment(cost)
    perm = c[np.argsort(r)]
    _, g1, _, _ = posterior(X, M, A, B, pi)
    _, g2, _, _ = posterior(X, M, A2, B2, p2)
    return (g1[M].argmax(1) == np.argsort(perm)[g2[M].argmax(1)]).mean()


def make_figure(tab, chosen, A, B, pi, g, res, sd):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    K = chosen
    fig, ax = plt.subplots(2, 3, figsize=(16, 9))
    a = ax[0, 0]
    a.plot(tab.K, tab.nll, "o-", label="train NLL/obs")
    a.plot(tab.K, tab.cv_nll, "s--", label="held-out NLL/obs")
    a.axvline(chosen, color="k", ls=":")
    a.set_xlabel("rows K"); a.set_ylabel("NLL per observation"); a.legend(); a.set_title("fit vs granularity")
    a = ax[0, 1]
    a.bar(tab.K - 0.2, tab.gain, 0.4, label="train gain")
    a.bar(tab.K + 0.2, tab.bic_threshold_gain, 0.4, label="BIC-implied threshold", alpha=0.6)
    a.plot(tab.K, tab.cv_gain, "k.-", label="held-out gain")
    a.axhline(0, color="gray", lw=0.5)
    a.axvline(chosen, color="k", ls=":")
    a.set_xlabel("rows K"); a.set_title("marginal gain K-1 -> K"); a.legend()
    a = ax[0, 2]
    a.plot(tab.K, tab.min_usage, "o-", label="min row usage")
    a.plot(tab.K, tab.mean_max_weight, "s-", label="mean max weight")
    a.plot(tab.K, tab.min_js_symbols, "^-", label="min JS symbols")
    a.plot(tab.K, tab.min_js_next, "v-", label="min JS next-symbol")
    a.axvline(chosen, color="k", ls=":"); a.set_xlabel("rows K"); a.legend(fontsize=8)
    a.set_title("usage / assignment certainty / distinctness")
    a = ax[1, 0]
    im = a.imshow(A, cmap="viridis"); a.set_title("matrix A (row -> column)")
    plt.colorbar(im, ax=a)
    a = ax[1, 1]
    im = a.imshow(B, aspect="auto", cmap="magma"); a.set_title("matrix B (row x symbol)")
    a.set_xlabel("symbol"); a.set_ylabel("row"); plt.colorbar(im, ax=a)
    a = ax[1, 2]
    for r in range(res["traces"].shape[1]):
        o = res["traces"][:n_it(res, r), r]
        a.plot(np.arange(len(o)), o, lw=0.8)
    a.set_ylim(res["obj"].min() - 0.01, res["obj"].min() + 0.15)
    a.set_xlabel("EM step"); a.set_ylabel("objective"); a.set_title(f"fit traces, K={K} restarts")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "diagnostics.png"), dpi=130)


if __name__ == "__main__":
    main()
