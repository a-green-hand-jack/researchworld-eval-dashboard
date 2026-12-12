"""R5 (Brief rev. 4): does a loading-drift floor close rho under temporal shift?

For a test block (history before a cut, test rows after it) the fitted factor model (rank r, as in the run) predicts the unrevealed benchmarks of each
dense test row after the A-out design reveals k.  If the test loadings are Lambda + Delta with row-wise drift variance tau^2 (iid entries), the
expected squared z-error summed over the unrevealed benchmarks is  pv_k + tau^2 D_k,  D_k = r * sum_j (1 + ||K_S' l_j||^2),  K_S = P_S^-1 L_S' Psi_S^-1
(pv_k = the model's own predictive variance; the formula is checked by simulation in synth_drift.py).
Per board and block (B1 = the headline temporal split, B2 = the window (0.5, 0.75]; B3 = the window (0.25, 0.5]):
  tau2_k   (mean sse_k - pv_k) / D_k, one value per k: constant in k if the drift floor explains the excess (a drift floor does not depend on k; estimation error does)
  tau2_ls  least squares over k of sse - pv - tau^2 D (pooled over rows and k)
  tau2_ld  loading-based estimate: FA(r) fitted on history rows before the cut vs on the rows of the block just after the history, Procrustes-aligned,
           mean squared loading difference / r minus the same discrepancy between two random subsets of the earlier rows (same size: estimation-noise baseline)
Cross-block prediction: tau2_ls from the earlier block predicts the later block's sse = pv + tau2 D.  rho_aug = sse / (pv + tau2 D) vs rho = sse / pv with the
family-cluster bootstrap (B = 1000).  Output results/tables/drift_floor.csv (per k), drift_floor_summary.csv (per board x block), drift_tau_bench.csv (tau_j^2 per benchmark).
python3 src/analyze_drift.py
"""
import json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boards
import protocol as P
from bsp import FA, Transform, greedy_Aout

RAW, OUT = "results/raw", "results/tables"
BOARDS = {"mteb_eng": lambda: boards.mteb_board("eng"), "mteb_wide": lambda: boards.mteb_board("wide"),
          "olb_mmlu57": lambda: boards.olb_board("mmlu57"), "olb_head6": lambda: boards.olb_board("head6"),
          "olb_all62": lambda: boards.olb_board("all62"), "olb2_head6": boards.olb2_board}
BLOCKS = {"B1": ("temporal", "temporal__z", None), "B2": ("window", "window__z_w50", (0.5, 0.75)), "B3": ("window", "window__z_w25", (0.25, 0.5))}
KS = [1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 25, 30]
rng = np.random.default_rng(5)


def procrustes(A, Bm):
    """orthogonal R minimising ||Bm R - A||_F"""
    U, _, Vt = np.linalg.svd(Bm.T @ A)
    return U @ Vt


def fit_block(B, name, kind, win, meta):
    a = meta["args"]
    fold = P.make_splits(B, kind, kfold=(a.get("kfold") or None), seed=a["seed"], max_test=a.get("max_test") or None, win=win)[0]
    test, hist = fold
    r = int(meta["folds"][0]["rank"])
    mrng = np.random.default_rng(a["seed"])
    if len(hist) > a["mmax"]:
        hist = np.sort(mrng.choice(hist, a["mmax"], replace=False))
    Xh = B.X[hist]
    tf = Transform("z").fit(Xh)
    Zh = tf.forward(Xh)
    fa = FA(r, kappa=1.0, seed=0).fit(Zh)
    return test, hist, tf, Zh, fa, r


def per_row(fa, Zt, ks):
    N = fa.L.shape[0]
    order = greedy_Aout(fa, list(range(N)), max(ks))
    out = {}
    for k in ks:
        S = order[:k]
        rest = [j for j in range(N) if j not in S]
        pred, var = fa.predict_static(S, Zt[:, S])
        sse = ((pred - Zt) ** 2)[:, rest].sum(1)
        LS = fa.L[S]
        Pinv = np.linalg.inv(np.eye(fa.r) + (LS / fa.psi[S, None]).T @ LS)
        K = Pinv @ (LS / fa.psi[S, None]).T
        C = K.T @ fa.L[rest].T
        D = fa.r * (1 + (C ** 2).sum(0)).sum()
        # per-target version for the per-benchmark tau: D_j = r (1 + ||c_j||^2)
        out[k] = dict(sse=sse, pv=float(var[rest].sum()), D=float(D), nt=len(rest), rest=rest,
                      Dj=fa.r * (1 + (C ** 2).sum(0)), ej=((pred - Zt) ** 2)[:, rest].mean(0), pvj=var[rest])
    return out


def loading_tau(B, tf, Zfun, hist, cut_mask_block, r, N, nrep=5):
    """tau2 from loadings: earlier rows (hist) vs block rows (cut_mask_block), same-size subsets; returns tau2_ld, noise baseline, per-benchmark excess"""
    Za = Zfun(B.X[hist])
    Zb = Zfun(B.X[cut_mask_block])
    m = min(len(Zb), len(Za) // 2)
    if m < 12:
        return np.nan, np.nan, np.full(N, np.nan), m
    def disc(Z1, Z2):
        f1 = FA(r, kappa=1.0).fit(Z1)
        f2 = FA(r, kappa=1.0).fit(Z2)
        R = procrustes(f1.L, f2.L)
        d = (f2.L @ R - f1.L) ** 2
        return d.mean(), d.mean(1)
    dd, bb, dj, bj = [], [], [], []
    for _ in range(nrep):
        ia = rng.permutation(len(Za))
        ib = rng.choice(len(Zb), m, replace=False)
        x, xj = disc(Za[ia[:m]], Zb[ib])
        y, yj = disc(Za[ia[:m]], Za[ia[m:2 * m]])
        dd.append(x); bb.append(y); dj.append(xj); bj.append(yj)
    return float(np.mean(dd) - np.mean(bb)), float(np.mean(bb)), np.mean(dj, 0) - np.mean(bj, 0), m


rows, summ, bench = [], [], []
for bn, mk in BOARDS.items():
    B = mk()
    N = B.N
    res = {}
    for blk, (kind, tag, win) in BLOCKS.items():
        meta = json.load(open(f"{RAW}/{bn}__{tag}.meta.json"))
        ks = [k for k in KS if k <= N - 2]
        test, hist, tf, Zh, fa, r = fit_block(B, bn, kind, win, meta)
        Zt = tf.forward(B.X[test])
        pr = per_row(fa, Zt, ks)
        fam = B.family[test]
        # check against the run's own records (fa, Aout)
        rec = pd.read_parquet(f"{RAW}/{bn}__{tag}.records.parquet", filters=[("sel", "==", "Aout"), ("imp", "==", "fa")])
        rk = rec[rec.draw == 0].groupby("k").sse.mean()
        for k in ks:
            res[(blk, k)] = pr[k]
            rows.append(dict(board=bn, block=blk, k=k, rank=r, M=len(hist), n_test=len(test), n_fam=len(set(fam)),
                             sse=pr[k]["sse"].mean(), sse_run=float(rk.get(k, np.nan)), pv=pr[k]["pv"], D=pr[k]["D"],
                             tau2_k=(pr[k]["sse"].mean() - pr[k]["pv"]) / pr[k]["D"], rho=pr[k]["sse"].mean() / pr[k]["pv"]))
        res[(blk, "meta")] = (test, fam, ks, r, len(hist))
        # loading-based tau
        d = B.date; ok = ~np.isnat(d)
        dense_idx = np.where(B.dense)[0]
        allh = np.where(B.hist_ok | B.dense)[0]
        dd = d[dense_idx][ok[dense_idx]].astype("int64")
        if blk == "B1":
            lo_f, hi_f = 0.75, 1.0
        else:
            lo_f, hi_f = win
        lo = np.datetime64(int(np.quantile(dd, lo_f)), "D")
        hi = np.datetime64(int(np.quantile(dd, hi_f)), "D") if hi_f < 1 else np.datetime64("2100-01-01")
        # rows after the cut that could stand as 'the next window' (history-eligible rows dated in (lo, hi]) -- includes sparse rows
        nxt = np.array([i for i in allh if ok[i] and lo < d[i] <= hi])
        prev = np.array([i for i in allh if ok[i] and d[i] <= lo])
        if len(prev) > 2000:
            prev = np.sort(rng.choice(prev, 2000, replace=False))
        tfa = Transform("z").fit(B.X[prev])
        tau_ld, base, tj, m = loading_tau(B, tfa, tfa.forward, prev, nxt, r, N)
        res[(blk, "ld")] = (tau_ld, base, m, len(nxt))
        for j in range(N):
            bench.append(dict(board=bn, block=blk, bench=B.tasks[j], tau2_ld=float(tj[j]) if np.isfinite(tj[j]) else np.nan, m=m))
    # tau estimates and predictions
    def ls(blk):
        num = den = 0.0
        for k in res[(blk, "meta")][2]:
            c = res[(blk, k)]
            num += ((c["sse"] - c["pv"]) * c["D"]).sum(); den += (c["D"] ** 2) * len(c["sse"])
        return max(num / den, 0.0)
    taus = {b: ls(b) for b in BLOCKS}
    def boot(blk, tau, B_=1000):
        test, fam, ks, r, M = res[(blk, "meta")]
        fams = sorted(set(fam)); fi = np.array([fams.index(f) for f in fam])
        W = np.stack([np.bincount(rng.integers(0, len(fams), len(fams)), minlength=len(fams)) for _ in range(B_)]).astype(float)
        out = {}
        for k in ks:
            c = res[(blk, k)]
            a_s = np.bincount(fi, weights=c["sse"], minlength=len(fams)); n = np.bincount(fi, minlength=len(fams)).astype(float)
            plain = (W @ a_s) / ((W @ n) * c["pv"]); aug = (W @ a_s) / ((W @ n) * (c["pv"] + tau * c["D"]))
            out[k] = (a_s.sum() / (n.sum() * c["pv"]), np.percentile(plain, [2.5, 97.5]), a_s.sum() / (n.sum() * (c["pv"] + tau * c["D"])), np.percentile(aug, [2.5, 97.5]))
        return out
    for tgt, src in [("B1", "B2"), ("B1", "B3"), ("B2", "B3"), ("B1", "B1"), ("B2", "B2")]:
        b = boot(tgt, taus[src])
        test, fam, ks, r, M = res[(tgt, "meta")]
        for k in ks:
            rows_k = dict(board=bn, target_block=tgt, tau_from=src, tau2=taus[src], k=k, rho=b[k][0], rho_lo=b[k][1][0], rho_hi=b[k][1][1],
                          rho_aug=b[k][2], rho_aug_lo=b[k][3][0], rho_aug_hi=b[k][3][1])
            summ.append(rows_k)
    for blk in BLOCKS:
        t = res[(blk, "ld")]
        print(bn, blk, "tau2_ls %.4f" % taus[blk], "tau2_ld %.4f (noise %.4f, m %d, next-window rows %d)" % (t[0], t[1], t[2], t[3]), flush=True)
        for r_ in rows:
            if r_["board"] == bn and r_["block"] == blk:
                r_["tau2_ls_block"] = taus[blk]; r_["tau2_ld"] = t[0]; r_["tau2_ld_noise"] = t[1]
os.makedirs(OUT, exist_ok=True)
pd.DataFrame(rows).to_csv(f"{OUT}/drift_floor.csv", index=False)
pd.DataFrame(summ).to_csv(f"{OUT}/drift_floor_pred.csv", index=False)
pd.DataFrame(bench).to_csv(f"{OUT}/drift_tau_bench.csv", index=False)
