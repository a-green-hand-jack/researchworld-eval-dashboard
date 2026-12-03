"""Discrete-emission HMM fitted from scratch (NumPy/SciPy only): EM with scaled
forward-backward, multi-restart, candidate comparison over row counts."""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
import json, pickle, sys, time
from multiprocessing import Pool
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

DATA, OUT = "data", "results"
EPS = 1e-12
rng_master = np.random.default_rng(20240607)

df = pd.read_csv(f"{DATA}/sequences.csv").sort_values("global_index").reset_index(drop=True)
meta = json.load(open(f"{DATA}/metadata.json"))
alphabet = sorted(meta["alphabet"], key=lambda d: d["symbol"])
M = len(alphabet)
seq_ids = list(dict.fromkeys(df.sequence_id))
seqs = [df.loc[df.sequence_id == s, "symbol"].to_numpy() for s in seq_ids]
seq_idx = [df.index[df.sequence_id == s].to_numpy() for s in seq_ids]
N = len(df)
LENS = np.array([len(o) for o in seqs]); S = len(seqs)


def pack(seq_list):
    """Pad streams into one (S,T) array plus a validity mask (batched recursions)."""
    lens = np.array([len(o) for o in seq_list]); T = lens.max()
    X = np.zeros((len(seq_list), T), dtype=int)
    for i, o in enumerate(seq_list):
        X[i, :len(o)] = o
    return X, np.arange(T)[None, :] < lens[:, None]


def forward_backward(X, mask, pi, A, B):
    """Scaled forward-backward over all streams at once.
    Returns gamma (S,T,K), expected transition counts (K,K), per-stream loglik (S,), scales."""
    S_, T, K = X.shape[0], X.shape[1], len(pi)
    E = B[:, X].transpose(1, 2, 0)  # S,T,K
    E = np.where(mask[:, :, None], E, 1.0)  # padded steps are neutral
    alpha = np.empty((S_, T, K)); c = np.empty((S_, T))
    a = pi[None] * E[:, 0]; c[:, 0] = a.sum(1); alpha[:, 0] = a / c[:, 0, None]
    for t in range(1, T):
        a = (alpha[:, t - 1] @ A) * E[:, t]
        c[:, t] = a.sum(1); alpha[:, t] = a / c[:, t, None]
    beta = np.ones((S_, T, K))
    for t in range(T - 2, -1, -1):
        beta[:, t] = ((E[:, t + 1] * beta[:, t + 1]) / c[:, t + 1, None]) @ A.T
    gamma = alpha * beta
    gamma /= gamma.sum(2, keepdims=True)
    W = E[:, 1:] * beta[:, 1:] / c[:, 1:, None] * mask[:, 1:, None]
    xi = np.einsum("stk,stj->kj", alpha[:, :-1], W) * A
    return gamma, xi, np.log(c).sum(1), c


def loglik(X, mask, pi, A, B):
    return forward_backward(X, mask, pi, A, B)[2].sum()


def init_params(K, rng, mode):
    pi = rng.dirichlet(np.ones(K) * 5)
    A = rng.dirichlet(np.ones(K) * 2, size=K)
    if K > 1 and mode % 2 == 0:  # sticky init on even restarts
        A = 0.5 * A + 0.5 * np.eye(K)
    A /= A.sum(1, keepdims=True)
    B = rng.dirichlet(np.ones(M) * 0.5, size=K)
    return pi, A, B


def em(seq_list, K, rng, mode=0, max_iter=1000, tol=1e-8, params=None):
    X, mask = pack(seq_list)
    pi, A, B = params if params is not None else init_params(K, rng, mode)
    n = int(mask.sum()); trace = []; prev = None
    onehot = np.eye(M)[X] * mask[:, :, None]  # S,T,M
    for it in range(max_iter):
        g, xi, ll, _ = forward_backward(X, mask, pi, A, B)
        obj = -ll.sum() / n
        trace.append(obj)
        pic = g[:, 0].sum(0)
        Bc = np.einsum("stk,stm->km", g, onehot)
        pi = (pic + 1e-3) / (pic + 1e-3).sum()
        A = xi + 1e-3; A /= A.sum(1, keepdims=True)
        B = Bc + 1e-3; B /= B.sum(1, keepdims=True)
        if prev is not None and abs(prev - obj) / abs(prev) < tol:
            break
        prev = obj
    obj = -loglik(X, mask, pi, A, B) / n
    trace.append(obj)
    return dict(pi=pi, A=A, B=B, obj=obj, trace=np.array(trace))


def n_free(K):
    return (K - 1) + K * (K - 1) + K * (M - 1)



# ----------------------------------------------------------------------------
# parallel helpers
# ----------------------------------------------------------------------------
def _fit_task(args):
    K, seed, mode, held_out = args
    train = [o for i, o in enumerate(seqs) if i != held_out]
    f = em(train, K, np.random.default_rng(seed), mode=mode)
    f["K"], f["seed"], f["held_out"] = K, seed, held_out
    if held_out >= 0:
        Xh, mh = pack([seqs[held_out]])
        f["test_ll"] = loglik(Xh, mh, f["pi"], f["A"], f["B"])
        f["test_n"] = len(seqs[held_out])
    return f


def js_div(p, q):
    m = (p + q) / 2
    return 0.5 * (p * np.log((p + EPS) / (m + EPS))).sum() + 0.5 * (q * np.log((q + EPS) / (m + EPS))).sum()


def pairwise_min(rows, fn):
    K = len(rows)
    return min((fn(rows[i], rows[j]) for i in range(K) for j in range(i + 1, K)), default=np.nan)


def canonical_order(fit):
    """Relabel rows by decreasing posterior usage so integer labels are stable."""
    X, mask = pack(seqs)
    g = forward_backward(X, mask, fit["pi"], fit["A"], fit["B"])[0][mask]
    order = np.argsort(-g.sum(0), kind="stable")
    return dict(fit, pi=fit["pi"][order], A=fit["A"][np.ix_(order, order)], B=fit["B"][order])


def match_rows(B1, B2):
    from scipy.optimize import linear_sum_assignment
    C = np.array([[js_div(b1, b2) for b2 in B2] for b1 in B1])
    r, c = linear_sum_assignment(C)
    return c, C[r, c]


def main():
    t0 = time.time()
    Ks = list(range(1, 11))
    N_RESTART, N_CV_RESTART = 24, 4
    pool = Pool(min(36, os.cpu_count() or 1))

    # ---- full-data fits, all candidates
    tasks = [(K, 7000 * K + r, r, -1) for K in Ks for r in range(N_RESTART if K > 1 else 2)]
    res = pool.map(_fit_task, tasks, chunksize=1)
    pickle.dump(res, open('/tmp/res_cache.pkl', 'wb'))
    fits = {K: [f for f in res if f["K"] == K] for K in Ks}
    best = {K: min(fits[K], key=lambda f: f["obj"]) for K in Ks}
    print("full fits done", round(time.time() - t0), flush=True)

    # ---- leave-one-stream-out held-out likelihood
    ctasks = [(K, 91000 + 100 * K + 10 * h + r, r, h) for K in Ks if K > 1 for h in range(S) for r in range(N_CV_RESTART)]
    cres = pool.map(_fit_task, ctasks, chunksize=1)
    pickle.dump(cres, open('/tmp/cres_cache.pkl', 'wb'))
    pool.close()
    cv = {}  # K -> per-fold test NLL per obs
    for K in Ks:
        if K == 1:  # closed form: train-fold frequencies
            vals = []
            for h in range(S):
                cnt = np.bincount(np.concatenate([o for i, o in enumerate(seqs) if i != h]), minlength=M) + 1e-3
                p = cnt / cnt.sum(); vals.append(-np.log(p[seqs[h]]).mean())
            cv[K] = np.array(vals)
        else:
            v = np.zeros(S)
            for h in range(S):
                cand = [f for f in cres if f["K"] == K and f["held_out"] == h]
                b = min(cand, key=lambda f: f["obj"])  # chosen by training fit only
                v[h] = -b["test_ll"] / b["test_n"]
            cv[K] = v
    print("cv done", round(time.time() - t0), flush=True)

    # ---- per-candidate diagnostics
    X, mask = pack(seqs)
    rows = []
    for K in Ks:
        b = best[K]
        g = forward_backward(X, mask, b["pi"], b["A"], b["B"])[0][mask]
        use = g.sum(0) / len(g)
        ent = -(g * np.log(g + EPS)).sum(1).mean()
        lab = g.argmax(1)
        hard_use = np.bincount(lab, minlength=K) / len(lab)
        objs = np.array([f["obj"] for f in fits[K]])
        nfree = n_free(K)
        rows.append(dict(
            candidate=K, n_free_values=nfree, objective=b["obj"],
            bic=2 * N * b["obj"] + nfree * np.log(N), aic=2 * N * b["obj"] + 2 * nfree,
            cv_nll=np.average(cv[K], weights=LENS), min_usage=use.min(), min_hard_usage=hard_use.min(),
            mean_post_entropy=ent / np.log(K) if K > 1 else 0.0, mean_max_post=g.max(1).mean(),
            min_js_emission=pairwise_min(list(b["B"]), js_div),
            min_tv_transition=pairwise_min(list(b["A"]), lambda p, q: 0.5 * np.abs(p - q).sum()),
            min_self_trans=np.diag(b["A"]).min(),
            n_restarts_at_best=int((objs < objs.min() + 2e-4).sum()), n_restarts=len(objs)))
    D = pd.DataFrame(rows)
    D["train_gain"] = -D.objective.diff()
    D["cv_gain"] = -D.cv_nll.diff()
    D["bic_gain_nats"] = -D.bic.diff() / 2
    # paired per-stream held-out gains vs. previous candidate
    D["cv_gain_folds_positive"] = [np.nan] + [int((cv[K - 1] - cv[K] > 0).sum()) for K in Ks[1:]]
    D["cv_gain_z"] = [np.nan] + [float((cv[K - 1] - cv[K]).mean() / ((cv[K - 1] - cv[K]).std(ddof=1) / np.sqrt(S) + 1e-12)) for K in Ks[1:]]

    # ---- selection rule (documented in the README/printout)
    # K is supported over K-1 when (i) held-out gain is positive in >=5/6 streams AND mean paired z >= 2,
    # (ii) every row carries >=3% of posterior mass and >=2.5% of hard assignments,
    # (iii) rows are distinguishable by emissions (min JS >= 0.10 nats) and reproducibly found.
    # Chosen = last K of the unbroken chain of supported candidates starting from K=1.
    D["supported"] = False
    for i, K in enumerate(Ks):
        r = D.iloc[i]
        if K == 1:
            ok = True
        else:
            ok = (r.cv_gain_folds_positive >= 5 and r.cv_gain_z >= 2 and r.min_usage >= 0.03 and r.min_hard_usage >= 0.025
                  and r.min_js_emission >= 0.10 and r.n_restarts_at_best >= 2)
        D.loc[i, "supported"] = bool(ok)
    chosen = 1
    for K in Ks[1:]:
        if D.loc[D.candidate == K, "supported"].item():
            chosen = K
        else:
            break
    D["chosen"] = D.candidate == chosen
    print(D.to_string(), "\nchosen", chosen, flush=True)
    D.to_csv(f"{OUT}/candidate_diagnostics.csv", index=False)
    D.assign(criterion=D.bic)[["candidate", "n_free_values", "objective", "criterion", "chosen"]].assign(chosen=lambda d: d.chosen.astype(int)).to_csv(f"{OUT}/candidate_summary.csv", index=False)

    # ---- final model
    K = chosen
    final = canonical_order(best[K])
    pi, A, B = final["pi"], final["A"], final["B"]
    gam, xi, ll_s, _ = forward_backward(X, mask, pi, A, B)
    W = np.zeros((N, K)); labels = np.zeros(N, dtype=int)
    for i in range(S):
        W[seq_idx[i]] = gam[i, :LENS[i]]
    W /= W.sum(1, keepdims=True)
    labels = W.argmax(1)

    # reproducibility: independent restarts with fresh seeds; compare to the submitted optimum
    pool = Pool(min(36, os.cpu_count() or 1))
    rep = pool.map(_fit_task, [(K, 555000 + r, r, -1) for r in range(12)], chunksize=1)
    pool.close()
    rep_best = canonical_order(min(rep, key=lambda f: f["obj"]))
    perm, dists = match_rows(B, rep_best["B"])
    rep_dA = np.abs(A - rep_best["A"][np.ix_(perm, perm)]).max()
    rep_dB = np.abs(B - rep_best["B"][perm]).max()
    rep_dobj = abs(final["obj"] - rep_best["obj"])
    rep_w = forward_backward(X, mask, rep_best["pi"], rep_best["A"], rep_best["B"])[0][mask][:, perm]
    rep_agree = float((rep_w.argmax(1) == labels).mean())

    pd.DataFrame([(r, c, A[r, c]) for r in range(K) for c in range(K)], columns=["row", "column", "value"]).to_csv(f"{OUT}/matrix_a.csv", index=False)
    pd.DataFrame([(r, m, alphabet[m]["label"], B[r, m]) for r in range(K) for m in range(M)], columns=["row", "symbol", "symbol_label", "value"]).to_csv(f"{OUT}/matrix_b.csv", index=False)
    pd.DataFrame({"row": range(K), "value": pi}).to_csv(f"{OUT}/vector_a.csv", index=False)
    np.save(f"{OUT}/local_weights.npy", W)

    tr = []
    for r, f in enumerate(fits[K]):
        t = f["trace"]
        rel = np.r_[0.0, np.diff(t) / np.abs(t[:-1])]
        tr += [(r, s, t[s], rel[s]) for s in range(len(t))]
    pd.DataFrame(tr, columns=["run", "step", "objective", "relative_change"]).to_csv(f"{OUT}/fit_trace.csv", index=False)

    Cnt = xi  # expected transition counts under the final parameters
    tot = Cnt.sum()
    pd.DataFrame([(r, c, Cnt[r, c], Cnt[r, c] / tot, Cnt[r, c] / Cnt[r].sum()) for r in range(K) for c in range(K)],
                 columns=["row", "column", "weight", "joint_fraction", "conditional_value"]).to_csv(f"{OUT}/neighbor_summary.csv", index=False)

    pd.DataFrame({"sequence_id": df.sequence_id, "position": df.position, "global_index": df.global_index, "label": labels}).to_csv(f"{OUT}/local_assignments.csv", index=False)

    sd = []
    for i, sid in enumerate(seq_ids):
        w = W[seq_idx[i]]
        sd.append((sid, LENS[i], -ll_s[i] / LENS[i], float(-(w * np.log(w + EPS)).sum(1).mean()), float(np.bincount(labels[seq_idx[i]], minlength=K).max() / LENS[i])))
    pd.DataFrame(sd, columns=["sequence_id", "n_positions", "mean_objective", "weight_entropy_mean", "dominant_label_fraction"]).to_csv(f"{OUT}/stream_diagnostics.csv", index=False)

    # ---- consistency diagnostics
    diag = dict(
        chosen_K=int(K), final_objective=float(final["obj"]),
        max_abs_rowsum_A=float(np.abs(A.sum(1) - 1).max()), max_abs_rowsum_B=float(np.abs(B.sum(1) - 1).max()),
        abs_sum_pi=float(abs(pi.sum() - 1)), max_abs_rowsum_W=float(np.abs(W.sum(1) - 1).max()),
        max_abs_cond_minus_A=float(np.abs(Cnt / Cnt.sum(1, keepdims=True) - A).max()),
        joint_fraction_sum=float(Cnt.sum() / tot),
        weighted_usage=W.mean(0).tolist(), hard_usage=(np.bincount(labels, minlength=K) / N).tolist(),
        repro_obj_diff=float(rep_dobj), repro_max_dA=float(rep_dA), repro_max_dB=float(rep_dB),
        repro_max_row_JS=float(dists.max()), repro_label_agreement=rep_agree,
        n_restarts_at_best=int(D.loc[D.candidate == K, "n_restarts_at_best"].item()),
        trace_monotone_violations=int(sum((np.diff(f["trace"][:-1]) > 1e-9).sum() for f in fits[K])),
        runtime_s=time.time() - t0)
    json.dump(diag, open(f"{OUT}/diagnostics.json", "w"), indent=1)
    print(json.dumps(diag, indent=1))
    make_figure(D, cv, fits[K], final, W, labels, Cnt)


def make_figure(D, cv, kfits, final, W, labels, Cnt):
    K = len(final["pi"]); ch = int(D.candidate[D.chosen].item())
    INK, MUT, ACC = "#222222", "#777777", "#1f5fa8"
    fig, ax = plt.subplots(2, 3, figsize=(16, 9))
    for a_ in ax.ravel():
        a_.spines[["top", "right"]].set_visible(False); a_.tick_params(colors=MUT); a_.grid(alpha=.2)
    a_ = ax[0, 0]
    a_.plot(D.candidate, D.bic - D.bic.min(), "o-", color=ACC, label="BIC (train)")
    a_.plot(D.candidate, D.aic - D.aic.min(), "s--", color=MUT, label="AIC (train)")
    a_.plot(D.candidate, (D.cv_nll - D.cv_nll.min()) * 2 * N, "^:", color="#c0561b", label="held-out stream, 2·N·ΔNLL")
    a_.axvline(ch, color=INK, lw=1); a_.set_yscale("symlog", linthresh=50)
    a_.set_title("Criteria vs. row count (relative to own minimum)", color=INK); a_.set_xlabel("rows K"); a_.legend(frameon=False, fontsize=8)
    a_ = ax[0, 1]
    a_.bar(D.candidate[1:] - .2, D.train_gain[1:], .4, color=ACC, label="train gain/obs")
    a_.bar(D.candidate[1:] + .2, D.cv_gain[1:], .4, color="#c0561b", label="held-out gain/obs")
    a_.axhline(0, color=INK, lw=.8); a_.axvline(ch, color=INK, lw=1)
    a_.set_title("Marginal gain of K over K−1 (nats/obs)", color=INK); a_.set_xlabel("rows K"); a_.legend(frameon=False, fontsize=8)
    a_ = ax[0, 2]
    a_.plot(D.candidate, D.min_usage, "o-", color=ACC, label="min row usage")
    a_.plot(D.candidate, D.mean_post_entropy, "s--", color=MUT, label="mean norm. assignment entropy")
    a_.plot(D.candidate[1:], D.min_js_emission[1:], "^:", color="#c0561b", label="min emission JS between rows")
    a_.axvline(ch, color=INK, lw=1); a_.set_title("Row usage, uncertainty, distinctness", color=INK); a_.set_xlabel("rows K"); a_.legend(frameon=False, fontsize=8)
    a_ = ax[1, 0]
    for f in kfits:
        a_.plot(f["trace"][:-1], color=ACC, alpha=.35, lw=1)
    a_.set_ylim(final["obj"] - .002, final["obj"] + .03); a_.set_xlabel("EM step"); a_.set_ylabel("objective (mean NLL / obs)")
    a_.set_title(f"EM traces, {len(kfits)} restarts at K={K}", color=INK)
    a_ = ax[1, 1]
    im = a_.imshow(final["A"], cmap="Blues", vmin=0, vmax=1)
    for i in range(K):
        for j in range(K):
            a_.text(j, i, f"{final['A'][i, j]:.2f}", ha="center", va="center", fontsize=7, color="white" if final["A"][i, j] > .5 else INK)
    a_.set_xticks(range(K)); a_.set_yticks(range(K)); a_.grid(False)
    a_.set_title("Row-to-row transition matrix A", color=INK); a_.set_xlabel("next row"); a_.set_ylabel("row")
    a_ = ax[1, 2]
    im = a_.imshow(final["B"], aspect="auto", cmap="Blues")
    a_.set_xlabel("symbol"); a_.set_ylabel("row"); a_.set_yticks(range(K)); a_.grid(False)
    a_.set_title("Emission rows B (symbol use per row)", color=INK)
    fig.colorbar(im, ax=a_, fraction=.03)
    fig.tight_layout(); fig.savefig(f"{OUT}/diagnostics.png", dpi=130); plt.close(fig)


if __name__ == "__main__":
    main()
