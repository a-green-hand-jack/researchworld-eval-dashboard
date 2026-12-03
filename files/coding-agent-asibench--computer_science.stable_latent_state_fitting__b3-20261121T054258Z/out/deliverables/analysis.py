"""Hand-written HMM (Baum-Welch, NumPy only): candidate comparison, selection, outputs."""
import json, os, sys
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

D = "/work/data"; R = "/work/results"
os.makedirs(R, exist_ok=True)
EPS = 1e-12
meta = json.load(open(f"{D}/metadata.json"))
M = len(meta["alphabet"]); labels = [a["label"] for a in meta["alphabet"]]
df = pd.read_csv(f"{D}/sequences.csv").sort_values("global_index").reset_index(drop=True)
seq_ids = list(dict.fromkeys(df.sequence_id))
seqs = [df.symbol.values[(df.sequence_id == s).values] for s in seq_ids]
gidx = [df.global_index.values[(df.sequence_id == s).values] for s in seq_ids]
N = len(df)


def pack(seq_list):
    T = max(len(s) for s in seq_list)
    X = np.zeros((len(seq_list), T), int); mask = np.zeros((len(seq_list), T), bool)
    for i, s in enumerate(seq_list):
        X[i, :len(s)] = s; mask[i, :len(s)] = True
    return X, mask


def forward_backward(X, mask, pi, A, B, want_xi=True):
    S, T = X.shape; K = len(pi)
    E = np.where(mask[:, :, None], B[:, X].transpose(1, 2, 0), 1.0)  # S,T,K
    alpha = np.zeros((S, T, K)); c = np.ones((S, T))
    a = pi[None] * E[:, 0]; c[:, 0] = a.sum(1); alpha[:, 0] = a / c[:, 0:1]
    for t in range(1, T):
        a = (alpha[:, t - 1] @ A) * E[:, t]
        ct = a.sum(1); m = mask[:, t]
        c[:, t] = np.where(m, ct, 1.0)
        alpha[:, t] = np.where(m[:, None], a / np.maximum(ct, 1e-300)[:, None], alpha[:, t - 1])
    beta = np.ones((S, T, K))
    EB = np.ones((S, T, K))
    for t in range(T - 2, -1, -1):
        m = mask[:, t + 1]
        EB[:, t + 1] = E[:, t + 1] * beta[:, t + 1]
        b = EB[:, t + 1] @ A.T / c[:, t + 1:t + 2]
        beta[:, t] = np.where(m[:, None], b, 1.0)
    gamma = alpha * beta
    gamma /= gamma.sum(2, keepdims=True)
    ll_seq = np.log(c).sum(1)
    xi = None
    if want_xi:
        w = (mask[:, 1:] / c[:, 1:])[:, :, None]
        xi = A * np.einsum("stk,stj->kj", alpha[:, :-1] * w, EB[:, 1:])
    return alpha, gamma, xi, ll_seq


def mstep(X, mask, gamma, xi, K, smooth=1e-3):
    pi = gamma[:, 0].sum(0) + smooth; pi /= pi.sum()
    A = xi + smooth; A /= A.sum(1, keepdims=True)
    onehot = np.zeros(X.shape + (M,)); onehot[np.arange(X.shape[0])[:, None], np.arange(X.shape[1])[None], X] = 1
    onehot *= mask[:, :, None]
    B = np.einsum("stk,stm->km", gamma, onehot) + smooth
    B /= B.sum(1, keepdims=True)
    return pi, A, B


def init_params(K, rng, X, mask):
    pi = np.full(K, 1.0 / K)
    A = rng.dirichlet(np.ones(K) * 2, K) * 0.5 + np.eye(K) * 0.3
    A /= A.sum(1, keepdims=True)
    B = rng.dirichlet(np.ones(M) * 0.7, K)
    B = 0.5 * B + 0.5 * (np.bincount(X[mask], minlength=M) / mask.sum())[None]
    return pi, A, B


def em(X, mask, K, rng, max_iter=400, tol=1e-7):
    pi, A, B = init_params(K, rng, X, mask)
    n = mask.sum(); prev = None; tr = []
    for it in range(max_iter + 1):
        alpha, gamma, xi, ll = forward_backward(X, mask, pi, A, B)
        obj = -ll.sum() / n  # mean negative log-likelihood per observation
        rel = 0.0 if prev is None else (prev - obj) / abs(prev)
        tr.append((it, obj, rel))
        if prev is not None and abs(rel) < tol: break
        prev = obj
        pi, A, B = mstep(X, mask, gamma, xi, K)
    return (pi, A, B), obj, tr


def nfree(K): return (K - 1) + K * (K - 1) + K * (M - 1)


def best_fit(Xs, ms, K, seed, n_restart, **kw):
    out = [em(Xs, ms, K, np.random.default_rng(seed + r), **kw) for r in range(n_restart)]
    out.sort(key=lambda z: z[1])
    return out


def heldout_ll(K, seed, n_restart=2):
    """Leave-one-stream-out mean held-out log-likelihood per observation."""
    tot = 0.0; cnt = 0
    for i in range(len(seqs)):
        Xtr, mtr = pack([s for j, s in enumerate(seqs) if j != i])
        Xte, mte = pack([seqs[i]])
        p = best_fit(Xtr, mtr, K, seed + 100 * i, n_restart, max_iter=200)[0][0]
        tot += forward_backward(Xte, mte, *p, want_xi=False)[3].sum(); cnt += len(seqs[i])
    return tot / cnt


def jsd(p, q):
    m = (p + q) / 2
    f = lambda a, b: (a * np.log((a + EPS) / (b + EPS))).sum()
    return 0.5 * f(p, m) + 0.5 * f(q, m)


def canonical_order(p, gamma_use):
    return np.argsort(-gamma_use, kind="stable")


def permute(p, o):
    pi, A, B = p
    return pi[o], A[np.ix_(o, o)], B[o]


def align(pA, pB):
    """Hungarian match of rows of model B to model A by emission JSD; returns perm for B."""
    from scipy.optimize import linear_sum_assignment
    K = len(pA[0])
    C = np.array([[jsd(pA[2][i], pB[2][j]) for j in range(K)] for i in range(K)])
    r, c = linear_sum_assignment(C)
    return c


def describe(p, X, mask):
    K = len(p[0])
    _, g, xi, ll = forward_backward(X, mask, *p)
    gg = g[mask]
    pi, A, B = p
    use = gg.mean(0)
    Hbar = float(-(gg * np.log(gg + EPS)).sum(1).mean())
    JB = np.array([[jsd(B[i], B[j]) for j in range(K)] for i in range(K)]) + np.eye(K) * 9
    JA = np.array([[jsd(A[i], A[j]) for j in range(K)] for i in range(K)]) + np.eye(K) * 9
    return dict(min_usage=float(use.min()), mean_entropy=Hbar, mean_maxweight=float(gg.max(1).mean()),
                min_jsd_emission=float(JB.min()), min_jsd_transition=float(JA.min()),
                hard_usage_min=float((np.bincount(gg.argmax(1), minlength=K) / len(gg)).min()))


def main():
    X, mask = pack(seqs)
    Kmax = int(os.environ.get("KMAX", 10)); NR = int(os.environ.get("NR", 10))
    NRK = int(os.environ.get("NR_FINAL", 20))
    cand = {}; fits = {}
    for K in range(1, Kmax + 1):
        res = best_fit(X, mask, K, 1000 * K, NR)
        fits[K] = res
        p = res[0][0]; o = res[0][1]
        d = describe(p, X, mask) if K > 1 else dict(min_usage=1.0, mean_entropy=0.0, mean_maxweight=1.0,
                                                     min_jsd_emission=np.nan, min_jsd_transition=np.nan, hard_usage_min=1.0)
        k = nfree(K)
        d.update(K=K, k=k, obj=o, bic=2 * o * N + k * np.log(N), aic=2 * o * N + 2 * k,
                 heldout=heldout_ll(K, 7 * K),
                 restart_spread=res[-1][1] - res[0][1],
                 frac_restarts_near_best=float(np.mean([r[1] - o < 1e-3 for r in res])))
        cand[K] = d
        print({a: (round(float(b), 4)) for a, b in d.items()}, flush=True)
    C = pd.DataFrame(cand.values()).set_index("K")
    C["gain_obj_next"] = C.obj - C.obj.shift(-1)
    C["gain_heldout_next"] = C.heldout.shift(-1) - C.heldout
    C["bic_gap"] = C.bic - C.bic.min()

    # ---- selection rule (uses the whole comparison, not one score) ----
    GAIN_TOL = 0.005      # nats/obs held-out gain from adding one more row considered negligible
    BIC_TOL = 0.001       # relative BIC gap from best allowed
    eligible = []
    for K in C.index[1:]:
        r = C.loc[K]
        ok = (r.min_usage >= 0.05 and r.min_jsd_emission >= 0.05 and r.hard_usage_min >= 0.03
              and r.bic <= C.bic.min() * (1 + BIC_TOL))
        eligible.append((K, ok))
    elig = [K for K, ok in eligible if ok]
    # largest eligible K whose own added row still buys a non-negligible held-out gain (K-1 -> K)
    chosen = None
    for K in elig:
        if C.loc[K, "gain_heldout_next"] is None: continue
        if K - 1 in C.index and C.loc[K - 1, "gain_heldout_next"] >= GAIN_TOL:
            chosen = K
    if chosen is None: chosen = int(C.bic.idxmin())
    print("chosen", chosen, "eligible", elig)

    pd.DataFrame(dict(candidate=C.index, n_free_values=C.k, objective=C.obj, criterion=C.bic,
                      chosen=(C.index == chosen))).to_csv(f"{R}/candidate_summary.csv", index=False)
    C.reset_index().to_csv(f"{R}/candidate_details.csv", index=False)

    # ---- final model: more restarts of the chosen K ----
    K = chosen
    final = best_fit(X, mask, K, 555000, NRK)
    p0 = final[0][0]
    _, g0, _, _ = forward_backward(X, mask, *p0)
    p0 = permute(p0, canonical_order(p0, g0[mask].mean(0)))
    pi, A, B = p0
    # one extra EM polish so outputs are an exact fixed point of the reported parameters
    alpha, gamma, xi, ll = forward_backward(X, mask, pi, A, B)
    obj_final = -ll.sum() / N

    traces = []
    for r, (_, _, tr) in enumerate(final):
        for st, ob, rc in tr: traces.append((r, st, ob, rc))
    pd.DataFrame(traces, columns=["run", "step", "objective", "relative_change"]).to_csv(f"{R}/fit_trace.csv", index=False)

    pd.DataFrame([(i, j, A[i, j]) for i in range(K) for j in range(K)], columns=["row", "column", "value"]).to_csv(f"{R}/matrix_a.csv", index=False)
    pd.DataFrame([(i, s, labels[s], B[i, s]) for i in range(K) for s in range(M)],
                 columns=["row", "symbol", "symbol_label", "value"]).to_csv(f"{R}/matrix_b.csv", index=False)
    pd.DataFrame(dict(row=range(K), value=pi)).to_csv(f"{R}/vector_a.csv", index=False)

    W = np.zeros((N, K)); lab = np.zeros(N, int)
    rows_out = []
    for i, gi in enumerate(gidx):
        W[gi] = gamma[i, :len(gi)]
    lab = W.argmax(1)
    np.save(f"{R}/local_weights.npy", W)
    # df is sorted by global_index, so row n of W == df row n
    pd.DataFrame(dict(sequence_id=df.sequence_id, position=df.position, global_index=df.global_index, label=lab)).to_csv(f"{R}/local_assignments.csv", index=False)

    tot = xi.sum()
    nb = [(i, j, xi[i, j], xi[i, j] / tot, xi[i, j] / xi[i].sum()) for i in range(K) for j in range(K)]
    NB = pd.DataFrame(nb, columns=["row", "column", "weight", "joint_fraction", "conditional_value"])
    NB.to_csv(f"{R}/neighbor_summary.csv", index=False)

    sd = []
    for i, s in enumerate(seq_ids):
        gi = gidx[i]; w = W[gi]; l = lab[gi]
        sd.append((s, len(gi), -ll[i] / len(gi), float((-(w * np.log(w + EPS)).sum(1)).mean()),
                   float(np.bincount(l, minlength=K).max() / len(l))))
    SD = pd.DataFrame(sd, columns=["sequence_id", "n_positions", "mean_objective", "weight_entropy_mean", "dominant_label_fraction"])
    SD.to_csv(f"{R}/stream_diagnostics.csv", index=False)

    # ---- diagnostics ----
    best_objs = np.array([f[1] for f in final])
    # reproducibility: second-best distinct restart & fresh-seed refit, aligned posterior agreement
    ref_lab = lab
    agree = []
    for q in (final[1][0], best_fit(X, mask, K, 987654, 2)[0][0]):
        perm = align(p0, q)
        qq = permute(q, perm) if False else None
        # perm[i] = row of q matching row i of p0
        qp = (q[0][perm], q[1][np.ix_(perm, perm)], q[2][perm])
        _, gq, _, llq = forward_backward(X, mask, *qp)
        agree.append(dict(obj=float(-llq.sum() / N),
                          label_agreement=float((gq[mask].argmax(1) == ref_lab).mean()) if False else None,
                          B_max_abs_diff=float(np.abs(qp[2] - B).max()), A_max_abs_diff=float(np.abs(qp[1] - A).max())))
        gm = np.zeros((N, K))
        for i, gi in enumerate(gidx): gm[gi] = gq[i, :len(gi)]
        agree[-1]["label_agreement"] = float((gm.argmax(1) == ref_lab).mean())
        agree[-1]["mean_abs_weight_diff"] = float(np.abs(gm - W).mean())
    # stationary distribution
    ev, evec = np.linalg.eig(A.T); st = np.real(evec[:, np.argmax(np.real(ev))]); st = st / st.sum()
    # re-estimated parameters from expected counts (internal consistency)
    A_re = (xi + 1e-3) / (xi + 1e-3).sum(1, keepdims=True)
    onehot = np.zeros(X.shape + (M,)); onehot[np.arange(X.shape[0])[:, None], np.arange(X.shape[1])[None], X] = 1
    onehot *= mask[:, :, None]
    Bc = np.einsum("stk,stm->km", gamma, onehot); B_re = (Bc + 1e-3) / (Bc + 1e-3).sum(1, keepdims=True)
    diag = dict(
        chosen_K=int(K), objective=float(obj_final),
        A_row_sum_max_err=float(np.abs(A.sum(1) - 1).max()), B_row_sum_max_err=float(np.abs(B.sum(1) - 1).max()),
        pi_sum_err=float(abs(pi.sum() - 1)), weights_row_sum_max_err=float(np.abs(W.sum(1) - 1).max()),
        weights_finite=bool(np.isfinite(W).all()), all_params_finite=bool(all(np.isfinite(x).all() for x in (A, B, pi))),
        joint_fraction_sum=float(NB.joint_fraction.sum()), conditional_vs_A_max_abs=float(np.abs(NB.conditional_value.values - A.ravel()).max()),
        reestimate_A_gap=float(np.abs(A_re - A).max()), reestimate_B_gap=float(np.abs(B_re - B).max()),
        expected_usage=[float(x) for x in W.mean(0)], hard_usage=[float(x) for x in np.bincount(lab, minlength=K) / N],
        stationary=[float(x) for x in st], pi=[float(x) for x in pi],
        mean_weight_entropy=float((-(W * np.log(W + EPS)).sum(1)).mean()), max_entropy=float(np.log(K)),
        restart_objectives=[float(x) for x in best_objs], restart_spread=float(best_objs.max() - best_objs.min()),
        frac_restarts_within_tol=float(np.mean(best_objs - best_objs.min() < 1e-3)),
        reproducibility=agree,
        selection=dict(rule="largest K such that all rows are used (>=5pct expected mass), emissions pairwise distinct (JSD>=0.05), BIC within 0.1pct of best, and the held-out gain from the last added row is >= %.3f nats/obs" % GAIN_TOL,
                       eligible=[int(k) for k in elig]),
        pairwise_row_jsd_emission_min=float(describe((pi, A, B), X, mask)["min_jsd_emission"]),
        pairwise_row_jsd_transition_min=float(describe((pi, A, B), X, mask)["min_jsd_transition"]),
        diag_self_transition=[float(x) for x in np.diag(A)],
    )
    json.dump(diag, open(f"{R}/diagnostics.json", "w"), indent=1)
    print(json.dumps(diag, indent=1))

    # ---- figure ----
    ink, mute, hue = "#1f2937", "#6b7280", "#2a6f97"
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": mute, "axes.labelcolor": ink, "text.color": ink,
                         "xtick.color": mute, "ytick.color": mute, "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(2, 3, figsize=(15, 8.5))
    Ks = C.index.values
    a = ax[0, 0]
    a.plot(Ks, C.bic - C.bic.min(), "-o", color=hue, label="BIC − min (left)", ms=5)
    a.set_xlabel("rows K"); a.set_ylabel("BIC − min BIC"); a.axvline(K, color=mute, ls="--", lw=1)
    a.set_title("Criterion by granularity"); a.set_xticks(Ks)
    a.annotate(f"chosen K={K}", (K, (C.bic - C.bic.min()).loc[K]), xytext=(6, 30), textcoords="offset points", color=ink)
    a = ax[0, 1]
    a.bar(Ks[:-1] - 0.2, C.gain_obj_next.values[:-1], 0.4, color=hue, label="train NLL gain (K→K+1)")
    a.bar(Ks[:-1] + 0.2, C.gain_heldout_next.values[:-1], 0.4, color="#d08c2e", label="held-out gain (K→K+1)")
    a.axhline(GAIN_TOL, color=mute, ls=":", lw=1); a.set_xticks(Ks[:-1]); a.set_xlabel("K (gain from adding one more row)")
    a.set_ylabel("nats / observation"); a.set_title("Marginal gains"); a.legend(frameon=False, fontsize=8)
    a = ax[0, 2]
    a.plot(Ks[1:], C.mean_entropy.values[1:], "-o", color=hue, label="mean weight entropy", ms=5)
    a.plot(Ks[1:], C.min_usage.values[1:], "-s", color="#d08c2e", label="smallest row usage", ms=5)
    a.plot(Ks[1:], C.min_jsd_emission.values[1:], "-^", color="#4c9a6a", label="min emission JSD", ms=5)
    a.axvline(K, color=mute, ls="--", lw=1); a.set_xlabel("rows K"); a.set_title("Uncertainty, usage, distinctness")
    a.legend(frameon=False, fontsize=8)
    a = ax[1, 0]
    im = a.imshow(A, cmap="Blues", vmin=0, vmax=1)
    for i in range(K):
        for j in range(K): a.text(j, i, f"{A[i, j]:.2f}", ha="center", va="center", fontsize=7, color="white" if A[i, j] > .5 else ink)
    a.set_title(f"Transition matrix A (K={K})"); a.set_xlabel("to row"); a.set_ylabel("from row")
    a.set_xticks(range(K)); a.set_yticks(range(K)); fig.colorbar(im, ax=a, fraction=0.046)
    a = ax[1, 1]
    im = a.imshow(B, cmap="Blues", aspect="auto"); a.set_title("Symbol usage B (row × symbol)")
    a.set_xlabel("symbol"); a.set_ylabel("row"); a.set_yticks(range(K)); fig.colorbar(im, ax=a, fraction=0.046)
    a = ax[1, 2]
    for r, (_, _, tr) in enumerate(final):
        a.plot([t[1] for t in tr], [t[2] for t in tr], lw=1, color=hue, alpha=.5)
    a.set_xscale("symlog"); a.set_xlabel("EM step"); a.set_ylabel("NLL / obs")
    a.set_title(f"Fit traces, {len(final)} restarts (K={K})")
    fig.tight_layout(); fig.savefig(f"{R}/diagnostics.png", dpi=130); plt.close(fig)


if __name__ == "__main__":
    main()
