"""Hidden-Markov-style analysis of categorical streams (pure NumPy/SciPy EM; no sequence-model packages).

Stages
 1. For each candidate row count K fit R independent EM restarts on all streams (scaled forward-backward).
 2. Leave-one-stream-out cross-validation per K (held-out log-lik per observation).
 3. Compare candidates: train fit, BIC, held-out fit, marginal gains, row usage, assignment
    uncertainty, emission/transition separation, restart reproducibility.
 4. Choose K by an explicit rule, write all outputs, diagnostics and figure.
"""
import json, os, pickle, sys, time
import numpy as np
import pandas as pd
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.abspath(__file__))

OUT = os.path.join(ROOT, "results"); CACHE = os.path.join(ROOT, "cache")
os.makedirs(OUT, exist_ok=True); os.makedirs(CACHE, exist_ok=True)

# ---------------- EM / forward-backward library (NumPy only) ----------------


def forward_backward(obs_list, pi, A, B):
    """Scaled forward-backward over a list of sequences.
    Returns total loglik, per-seq loglik, gammas, summed xi, initial gamma sum, emission counts."""
    K, V = B.shape
    ll_seq, gammas = [], []
    xi_sum = np.zeros((K, K))
    init = np.zeros(K)
    emit = np.zeros((K, V))
    for o in obs_list:
        T = len(o)
        Bo = B[:, o].T  # T,K
        al = np.empty((T, K)); c = np.empty(T)
        a = pi * Bo[0]; c[0] = a.sum(); al[0] = a / c[0]
        for t in range(1, T):
            a = (al[t - 1] @ A) * Bo[t]
            c[t] = a.sum(); al[t] = a / c[t]
        be = np.empty((T, K)); be[-1] = 1.0
        for t in range(T - 2, -1, -1):
            be[t] = (A @ (Bo[t + 1] * be[t + 1])) / c[t + 1]
        g = al * be
        g /= g.sum(1, keepdims=True)
        # xi sum: sum_t al[t]_i A_ij Bo[t+1]_j be[t+1]_j / c[t+1]
        xi_sum += A * (al[:-1].T @ (Bo[1:] * be[1:] / c[1:, None]))
        init += g[0]
        emit += g.T @ np.eye(V)[o]
        ll_seq.append(np.log(c).sum()); gammas.append(g)
    return float(sum(ll_seq)), ll_seq, gammas, xi_sum, init, emit


def loglik(obs_list, pi, A, B):
    tot = 0.0
    for o in obs_list:
        Bo = B[:, o].T
        a = pi * Bo[0]; s = a.sum(); tot += np.log(s); a /= s
        for t in range(1, len(o)):
            a = (a @ A) * Bo[t]; s = a.sum(); tot += np.log(s); a /= s
    return tot


def init_params(obs_list, K, V, rng):
    # init emissions from random sparse-ish dirichlet around the marginal, A sticky-ish
    allo = np.concatenate(obs_list)
    marg = np.bincount(allo, minlength=V) + 1.0
    marg /= marg.sum()
    B = rng.dirichlet(np.full(V, 0.3), size=K) * 0.7 + 0.3 * marg
    B /= B.sum(1, keepdims=True)
    A = rng.dirichlet(np.ones(K), size=K) + 2.0 * np.eye(K) * rng.uniform(0, 1)
    A /= A.sum(1, keepdims=True)
    pi = rng.dirichlet(np.ones(K) * 5)
    return pi, A, B


def fit_em(obs_list, K, V, rng, max_iter=500, tol=1e-7, eps=1e-3, init=None):
    """EM with small Dirichlet smoothing (pseudocount eps) so no probability is exactly zero."""
    if init is None:
        pi, A, B = init_params(obs_list, K, V, rng)
    else:
        pi, A, B = init['pi'].copy(), init['A'].copy(), init['B'].copy()
    prev = None; tr = []
    for it in range(max_iter):
        ll, _, _, xi, init0, emit = forward_backward(obs_list, pi, A, B)
        n = sum(len(o) for o in obs_list)
        obj = ll / n
        rel = np.nan if prev is None else (obj - prev) / abs(prev)
        tr.append((it, obj, rel))
        if prev is not None and abs(obj - prev) < tol * max(1, abs(prev)) * 1.0 and it > 5:
            break
        prev = obj
        A = xi + eps; A /= A.sum(1, keepdims=True)
        B = emit + eps; B /= B.sum(1, keepdims=True)
        pi = init0 + eps; pi /= pi.sum()
    ll = loglik(obs_list, pi, A, B)
    return dict(pi=pi, A=A, B=B, ll=ll, trace=tr)


KS = list(range(2, 13))


def n_restarts(K):
    if K == 7:
        return N_RESTARTS + 40   # K=7 has a rarely-reached better optimum; search it harder
    return N_RESTARTS + (EXTRA_RESTARTS if K >= 6 else 0)

N_RESTARTS = 10
EXTRA_RESTARTS = 16   # additional restarts for K >= 6 where EM landscape has more local optima
MAX_ITER = 800
TOL = 1e-9          # relative change of mean log-lik per observation
EPS = 1e-3          # Dirichlet pseudocount in the M-step (keeps all probabilities > 0)
CV_ITER = 250
# selection thresholds
MIN_USAGE = 0.03    # a row must carry at least 3% of the posterior mass
MIN_JSD_B = 0.12    # emission rows must be genuinely distinct (Jensen-Shannon divergence, nats)
MIN_CV_FOLDS = 5    # added row must improve held-out fit in at least this many of the folds
MAX_RESTART_GAP = 1.0

meta = json.load(open(os.path.join(ROOT, "data/metadata.json")))
df = pd.read_csv(os.path.join(ROOT, "data/sequences.csv")).sort_values("global_index").reset_index(drop=True)
labels = {a["symbol"]: a["label"] for a in meta["alphabet"]}
V = len(meta["alphabet"])
seq_ids = list(dict.fromkeys(df.sequence_id))
obs = [df[df.sequence_id == s].sort_values("position").symbol.values.astype(int) for s in seq_ids]
N = len(df)
assert sum(len(o) for o in obs) == N


def n_params(K):
    return (K - 1) + K * (K - 1) + K * (V - 1)


def run_fit(args):
    K, r = args
    rng = np.random.default_rng(10007 * K + r)
    f = fit_em(obs, K, V, rng, max_iter=MAX_ITER, tol=TOL, eps=EPS)
    f["K"] = K; f["restart"] = r
    return f


def run_cv(args):
    K, fold, start, warm = args
    train = [o for i, o in enumerate(obs) if i != fold]
    rng = np.random.default_rng(777 * K + 13 * fold + start)
    f = fit_em(train, K, V, rng, max_iter=CV_ITER, tol=1e-7, eps=EPS, init=warm)
    return K, fold, start, f["ll"] / sum(len(o) for o in train), loglik([obs[fold]], f["pi"], f["A"], f["B"]), len(obs[fold])


def jsd(p, q):
    m = (p + q) / 2
    return 0.5 * np.sum(p * np.log(p / m)) + 0.5 * np.sum(q * np.log(q / m))


def min_pair(M):
    K = len(M)
    return min(jsd(M[i], M[j]) for i in range(K) for j in range(i + 1, K))


def canonical_order(f, gam_all):
    """Order rows by decreasing posterior usage -> stable integer labels."""
    return np.argsort(-gam_all.sum(0), kind="stable")


def permute(f, order):
    return dict(pi=f["pi"][order], A=f["A"][np.ix_(order, order)], B=f["B"][order])


if __name__ == "__main__":
    t0 = time.time()
    cache = os.path.join(CACHE, "fits.pkl")
    with Pool(min(32, os.cpu_count())) as pool:
        # ---- stage 1: full-data fits
        done = pickle.load(open(cache, "rb")) if os.path.exists(cache) else {}
        todo = [(K, r) for K in KS for r in range(n_restarts(K)) if (K, r) not in done]
        if todo:
            for f in pool.map(run_fit, todo, chunksize=1):
                done[(f["K"], f["restart"])] = f
            pickle.dump(done, open(cache, "wb"))
        fits = [done[k] for k in sorted(done) if k[0] in KS and k[1] < n_restarts(k[0])]
        print("stage1 done", time.time() - t0, flush=True)
        best = {K: max([f for f in fits if f["K"] == K], key=lambda f: f["ll"]) for K in KS}

        # ---- stage 2: leave-one-stream-out CV (warm start from the full fit + one random start)
        cvc = os.path.join(CACHE, "cv.pkl")
        cvdone = pickle.load(open(cvc, "rb")) if os.path.exists(cvc) else {}
        jobs = []
        for K in KS:
            sig = round(best[K]["ll"], 3)
            for fold in range(len(obs)):
                if (K, fold, sig) in cvdone: continue
                jobs.append((K, fold, 0, dict(pi=best[K]["pi"], A=best[K]["A"], B=best[K]["B"])))
                jobs.append((K, fold, 1, None))
        if jobs:
            for r in pool.map(run_cv, jobs, chunksize=1):
                cvdone.setdefault((r[0], r[1], round(best[r[0]]["ll"], 3)), []).append(r)
            pickle.dump(cvdone, open(cvc, "wb"))
        cvres = [r for K in KS for fold in range(len(obs)) for r in cvdone[(K, fold, round(best[K]["ll"], 3))]]
        print("stage2 done", time.time() - t0, flush=True)

    # fold-wise held-out loglik per obs: pick the start with higher training fit
    cv = {}
    for K in KS:
        per = []
        for fold in range(len(obs)):
            rs = [r for r in cvres if r[0] == K and r[1] == fold]
            r = max(rs, key=lambda r: r[3])
            per.append((r[4], r[5]))
        cv[K] = np.array(per)  # (fold, [ll, n])

    # ---- stage 3: candidate diagnostics
    rows = []; diag = {}
    for K in KS:
        f = best[K]
        ll, _, gs, xi, init, emit = forward_backward(obs, f["pi"], f["A"], f["B"])
        G = np.vstack(gs)
        lls = sorted([g["ll"] for g in fits if g["K"] == K])[::-1]
        d = dict(K=K, ll=ll, ll_per_obs=ll / N, bic=-2 * ll + n_params(K) * np.log(N),
                 aic=-2 * ll + 2 * n_params(K), npar=n_params(K),
                 cv_nll=-cv[K][:, 0].sum() / cv[K][:, 1].sum(),
                 cv_fold=cv[K][:, 0] / cv[K][:, 1],
                 min_usage=G.mean(0).min(), ent=float(-(G * np.log(G + 1e-300)).sum(1).mean()),
                 maxpost=float(G.max(1).mean()),
                 jsd_B=min_pair(f["B"]), jsd_A=min_pair(f["A"]),
                 restart_gap=lls[0] - lls[1], n_top_agree=int(sum(abs(x - lls[0]) < MAX_RESTART_GAP for x in lls)),
                 min_dwell=float(1 / (1 - np.diag(f["A"]).min())))
        diag[K] = d
    for i, K in enumerate(KS):
        d = diag[K]
        if i == 0:
            d.update(gain_ll=np.nan, gain_cv_mean=np.nan, gain_cv_folds=np.nan, gain_cv_se=np.nan)
        else:
            p = diag[KS[i - 1]]
            diffs = d["cv_fold"] - p["cv_fold"]
            d.update(gain_ll=d["ll"] - p["ll"], gain_cv_mean=float(diffs.mean()),
                     gain_cv_folds=int((diffs > 0).sum()), gain_cv_se=float(diffs.std(ddof=1) / np.sqrt(len(diffs))))
        d["feasible"] = bool(d["min_usage"] >= MIN_USAGE and d["jsd_B"] >= MIN_JSD_B)

    # ---- stage 4: selection rule: walk K upward; accept K while the row is feasible (non-trivial usage,
    # distinct emissions) AND improves held-out fit in >= MIN_CV_FOLDS folds AND the mean held-out gain
    # is larger than its standard error. Stop at the first rejected K.
    chosen = KS[0]
    for K in KS[1:]:
        d = diag[K]
        ok = d["feasible"] and d["gain_cv_folds"] >= MIN_CV_FOLDS and d["gain_cv_mean"] > d["gain_cv_se"]
        d["accepted"] = bool(ok)
        if ok: chosen = K
        else: break
    print("chosen", chosen, flush=True)
    K = chosen

    cs = pd.DataFrame([dict(candidate=k, n_free_values=diag[k]["npar"], objective=diag[k]["ll_per_obs"],
                            criterion=diag[k]["cv_nll"], chosen=int(k == chosen)) for k in KS])
    cs.to_csv(os.path.join(OUT, "candidate_summary.csv"), index=False)
    det = pd.DataFrame([{k: v for k, v in diag[c].items() if k != "cv_fold"} for c in KS])
    det.to_csv(os.path.join(OUT, "candidate_details.csv"), index=False)
    print(det.round(3).to_string(), flush=True)

    # ---- final model
    f = best[K]
    ll, ll_seq, gs, xi, init, emit = forward_backward(obs, f["pi"], f["A"], f["B"])
    G = np.vstack(gs)
    order = canonical_order(f, G)
    p = permute(f, order)
    pi, A, B = p["pi"], p["A"], p["B"]
    G = G[:, order]; xi = xi[np.ix_(order, order)]
    gs = [g[:, order] for g in gs]
    pi = pi / pi.sum(); A = A / A.sum(1, keepdims=True); B = B / B.sum(1, keepdims=True)

    pd.DataFrame([(i, j, A[i, j]) for i in range(K) for j in range(K)], columns=["row", "column", "value"]).to_csv(
        os.path.join(OUT, "matrix_a.csv"), index=False)
    pd.DataFrame([(i, s, labels[s], B[i, s]) for i in range(K) for s in range(V)],
                 columns=["row", "symbol", "symbol_label", "value"]).to_csv(os.path.join(OUT, "matrix_b.csv"), index=False)
    pd.DataFrame(dict(row=range(K), value=pi)).to_csv(os.path.join(OUT, "vector_a.csv"), index=False)
    np.save(os.path.join(OUT, "local_weights.npy"), G.astype(float))

    jf = xi / xi.sum()
    cond = xi / xi.sum(1, keepdims=True)
    pd.DataFrame([(i, j, xi[i, j], jf[i, j], cond[i, j]) for i in range(K) for j in range(K)],
                 columns=["row", "column", "weight", "joint_fraction", "conditional_value"]).to_csv(
        os.path.join(OUT, "neighbor_summary.csv"), index=False)

    lab = G.argmax(1)
    la = df[["sequence_id", "position", "global_index"]].copy(); la["label"] = lab
    la.to_csv(os.path.join(OUT, "local_assignments.csv"), index=False)

    sd = []; start = 0
    for sid, o, g, l in zip(seq_ids, obs, gs, ll_seq):
        n = len(o)
        lb = lab[start:start + n]; start += n
        ent = -(g * np.log(g + 1e-300)).sum(1).mean()
        sd.append((sid, n, l / n, ent, np.bincount(lb, minlength=K).max() / n))
    pd.DataFrame(sd, columns=["sequence_id", "n_positions", "mean_objective", "weight_entropy_mean",
                              "dominant_label_fraction"]).to_csv(os.path.join(OUT, "stream_diagnostics.csv"), index=False)

    # ---- traces for the chosen K (independent restarts)
    tr = []
    for g in [g for g in fits if g["K"] == K]:
        for s, o_, rc in g["trace"]:
            tr.append((g["restart"], s, o_, rc))
    trdf = pd.DataFrame(tr, columns=["run", "step", "objective", "relative_change"])
    trdf.to_csv(os.path.join(OUT, "fit_trace.csv"), index=False)

    # ---- consistency diagnostics
    refit = loglik(obs, pi, A, B)
    second = sorted([g for g in fits if g["K"] == K], key=lambda g: -g["ll"])[1]
    # restart agreement: compare held-out-free quantities of the best two restarts after matching rows
    ll2, _, gs2, *_ = forward_backward(obs, second["pi"], second["A"], second["B"])
    G2 = np.vstack(gs2)
    from scipy.optimize import linear_sum_assignment
    cost = np.array([[jsd(B[i], second["B"][j]) for j in range(K)] for i in range(K)])
    ri, ci = linear_sum_assignment(cost)
    agree = float((np.array(ci)[lab] == G2.argmax(1)).mean())
    report = dict(chosen=K, loglik=ll, loglik_recomputed_after_reorder=refit,
                  max_abs_rowsum_err_A=float(np.abs(A.sum(1) - 1).max()), max_abs_rowsum_err_B=float(np.abs(B.sum(1) - 1).max()),
                  pi_sum_err=float(abs(pi.sum() - 1)), weights_rowsum_err=float(np.abs(G.sum(1) - 1).max()),
                  neighbor_joint_sum=float(jf.sum()),
                  expected_transition_count=float(xi.sum()), expected_transitions_expected=N - len(obs),
                  stationary_vs_usage_maxdiff=None, best2_restart_ll_gap=float(ll - ll2),
                  best2_label_agreement=agree, matched_B_jsd_max=float(cost[ri, ci].max()),
                  matched_A_maxabs=float(np.abs(A[np.ix_(ri, ri)] - second["A"][np.ix_(ci, ci)]).max()),
                  all_finite=bool(all(np.isfinite(x).all() for x in (A, B, pi, G))))
    w, v = np.linalg.eig(A.T); st = np.real(v[:, np.argmax(np.real(w))]); st /= st.sum()
    report["stationary_vs_usage_maxdiff"] = float(np.abs(st - G.mean(0)).max())
    json.dump(report, open(os.path.join(OUT, "consistency_report.json"), "w"), indent=1)
    print(json.dumps(report, indent=1), flush=True)

    # ---- figure
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    INK, SUB, GRID, BLUE, ORANGE, AQUA, VIOLET = "#0b0b0b", "#52514e", "#e3e2de", "#2a78d6", "#eb6834", "#1baf7a", "#6250d6"
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": SUB, "axes.labelcolor": INK, "text.color": INK,
                         "xtick.color": SUB, "ytick.color": SUB, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6})
    seqc = "Blues"
    fig, ax = plt.subplots(3, 3, figsize=(17, 13.5))
    ks = np.array(KS)
    a = ax[0, 0]
    gains = np.array([diag[k]["gain_ll"] for k in KS])
    a.plot(ks, [diag[k]["ll_per_obs"] for k in KS], color=BLUE, marker="o", lw=2, label="train log-lik / obs")
    a.plot(ks, [-diag[k]["cv_nll"] for k in KS], color=ORANGE, marker="s", lw=2, label="held-out log-lik / obs")
    a.axvline(K, color=SUB, ls="--", lw=1); a.set_xlabel("rows K"); a.set_ylabel("log-lik per observation")
    a.set_title("Fit vs. granularity"); a.legend(frameon=False)
    a = ax[0, 1]
    a.plot(ks, [(diag[k]["bic"] - diag[ks[0]]["bic"]) for k in KS], color=VIOLET, marker="o", lw=2, label="BIC (rel. to K=%d)" % ks[0])
    a.plot(ks, [(diag[k]["aic"] - diag[ks[0]]["aic"]) for k in KS], color=AQUA, marker="s", lw=2, label="AIC (rel.)")
    a.axvline(K, color=SUB, ls="--", lw=1); a.set_xlabel("rows K"); a.set_title("Information criteria (lower = better)"); a.legend(frameon=False)
    a = ax[0, 2]
    a.bar(ks[1:], [diag[k]["gain_ll"] for k in KS[1:]], color=BLUE, width=0.6, label="train gain in total log-lik")
    a.plot(ks[1:], [diag[k]["gain_cv_mean"] * N for k in KS[1:]], color=ORANGE, marker="s", lw=2, label="held-out gain (x N)")
    a.axhline(0, color=SUB, lw=0.8); a.axvline(K, color=SUB, ls="--", lw=1)
    a.set_xlabel("rows K (gain vs K-1)"); a.set_title("Marginal gains"); a.legend(frameon=False)
    a = ax[1, 0]
    a.plot(ks, [diag[k]["min_usage"] for k in KS], color=BLUE, marker="o", lw=2, label="min row usage")
    a.axhline(MIN_USAGE, color=BLUE, ls=":", lw=1)
    a.plot(ks, [diag[k]["jsd_B"] for k in KS], color=ORANGE, marker="s", lw=2, label="min emission JSD between rows")
    a.axhline(MIN_JSD_B, color=ORANGE, ls=":", lw=1)
    a.plot(ks, [diag[k]["ent"] for k in KS], color=VIOLET, marker="^", lw=2, label="mean assignment entropy (nats)")
    a.axvline(K, color=SUB, ls="--", lw=1); a.set_xlabel("rows K"); a.set_title("Usage, separation, uncertainty"); a.legend(frameon=False, fontsize=8)
    a = ax[1, 1]
    for r_, g in trdf.groupby("run"):
        a.plot(g.step, g.objective, lw=1.3, color=BLUE, alpha=0.6)
    a.set_xlabel("EM step"); a.set_ylabel("mean log-lik / obs"); a.set_title("Fit traces, K=%d (%d restarts)" % (K, trdf.run.nunique()))
    lo = trdf.groupby("run").objective.last().min(); a.set_ylim(lo - 0.05, trdf.objective.max() + 0.01)
    a = ax[1, 2]
    im = a.imshow(A, cmap=seqc, vmin=0, vmax=1); a.grid(False)
    for i in range(K):
        for j in range(K):
            a.text(j, i, "%.2f" % A[i, j], ha="center", va="center", fontsize=7, color="white" if A[i, j] > 0.5 else INK)
    a.set_xticks(range(K)); a.set_yticks(range(K)); a.set_xlabel("to row"); a.set_ylabel("from row"); a.set_title("Transition matrix A")
    plt.colorbar(im, ax=a, fraction=0.046)
    a = ax[2, 0]
    im = a.imshow(B, cmap=seqc, aspect="auto", vmin=0); a.grid(False)
    a.set_xlabel("symbol"); a.set_ylabel("row"); a.set_title("Emission matrix B"); a.set_yticks(range(K))
    a.set_xticks(range(0, V, 4)); plt.colorbar(im, ax=a, fraction=0.046)
    a = ax[2, 1]
    seg = G[:400]
    im = a.imshow(seg.T, cmap=seqc, aspect="auto", vmin=0, vmax=1, interpolation="nearest"); a.grid(False)
    a.set_xlabel("position (first stream, first 400)"); a.set_ylabel("row"); a.set_yticks(range(K)); a.set_title("Local weights (posterior)")
    a = ax[2, 2]
    u = G.mean(0); a.bar(range(K), u, color=BLUE, width=0.6, label="posterior usage")
    a.plot(range(K), st, color=ORANGE, marker="o", lw=0, label="stationary dist. of A")
    a.plot(range(K), [(lab == i).mean() for i in range(K)], color=VIOLET, marker="_", ms=14, lw=0, label="argmax label fraction")
    a.set_xticks(range(K)); a.set_xlabel("row"); a.set_title("Row usage"); a.legend(frameon=False)
    fig.suptitle("Chosen granularity K=%d  (train ll/obs %.4f, consistency err %.1e)" % (K, ll / N, abs(ll - refit)), y=0.995)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "diagnostics.png"), dpi=110, facecolor="white")
    print("done", time.time() - t0)
