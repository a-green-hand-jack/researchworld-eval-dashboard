"""E9: H1 on the real matrices + the effective-rank comparison (Brief section 4).  Same split seeds as E1/E8 (1000+sid); history subsampled to M_h models.
Per (split, M_h):
  ranks    argmax and 1-SE likelihood rank (5-fold held-out marginal log-likelihood on history rows, ranks 0..16), rank_BBP (whitened rho_i > sqrt(N/M)),
           rank_shrink (Gavish-Donoho 2014 hard threshold on the whitened history matrix, sigma = 1 after whitening with the fitted psi; unknown-sigma variant too),
           task-optimal fixed rank (random observed sets, predict the rest) for k in {3,8,20}
  curve    predicted RMSE(k): plug-in (fitted model), shrunk plug-in (Gavish-Donoho 2017 Frobenius shrinker on the whitened matrix), shrunk + (d1) factor 1+k_e/(M-k_e-1), k_e=min(k,r_shrink);
           sanity floor (Ky Fan tail of W=Lambda_T'Lambda_T); measured per-model RMSE of the argmax-rank FA and of the shrunk FA ('fa_shr')
usage: python3 experiments/e9_h1.py <block A|E> <first_split> <last_split> <out_prefix> [M_h list comma, default 30,45,60,full]"""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np, pandas as pd
from blocks import get_block
from infer import Preproc, FAInfer
from fa import FA
import bsel

blk, s0, s1, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
MH = sys.argv[5].split(",") if len(sys.argv) > 5 else ["30", "45", "60", "full"]
B = get_block(blk); Braw, cost, cover = B["X"], B["cost"], B["cover"]; M0, N = Braw.shape
kgrid = [k for k in [1, 2, 3, 5, 8, 12, 20] if k <= N // 2]; KT = [k for k in [3, 8, 20] if k <= N // 2]
RANKS = [q for q in range(0, 17) if q < N // 2]; FIXED = [q for q in [1, 2, 3, 4, 5, 6, 8, 10, 12, 16] if q < N // 2]


def gd_lambda(beta):  # Gavish-Donoho 2014 optimal hard threshold, known noise, beta=m/n<=1, in units of sqrt(n) sigma
    return np.sqrt(2 * (beta + 1) + 8 * beta / ((beta + 1) + np.sqrt(beta ** 2 + 14 * beta + 1)))


def gd_shrink(y, beta):  # Gavish-Donoho 2017 Frobenius-optimal shrinker of the (normalised) singular value y; 0 below the bulk edge
    out = np.zeros_like(y); ok = y > 1 + np.sqrt(beta)
    out[ok] = np.sqrt((y[ok] ** 2 - beta - 1) ** 2 - 4 * beta) / y[ok]
    return out


def make_shr(Xh, fa):
    M, Nn = Xh.shape; Xt = (Xh - fa.mu) / np.sqrt(fa.psi)
    U, s, Vt = np.linalg.svd(Xt, full_matrices=False); n = max(M, Nn); beta = min(M, Nn) / n; y = s / np.sqrt(n)
    ell = gd_shrink(y, beta); keep = ell > 0; rho = (ell[keep] * np.sqrt(n)) ** 2 / M
    out = FA(int(keep.sum()), psi_floor=fa.psi_floor); out.mu = fa.mu.copy(); out.psi = fa.psi.copy()
    out.L = np.sqrt(fa.psi)[:, None] * (Vt[keep].T * np.sqrt(rho)); out.r = int(keep.sum())
    r_hard = int((y > gd_lambda(beta)).sum())
    # unknown-sigma variant: sigma estimated as median(y)/sqrt(mu_beta) via the Marchenko-Pastur median approximated by the empirical bulk (here: median singular value / sqrt(n) vs MP median)
    return out, r_hard, int(keep.sum()), y, beta


def mp_median_sv(beta):
    # median of the Marchenko-Pastur singular-value distribution by numerical integration (sqrt of eigenvalue law of Z Z'/n)
    from scipy.integrate import quad
    from scipy.optimize import brentq
    lo, hi = (1 - np.sqrt(beta)) ** 2, (1 + np.sqrt(beta)) ** 2
    f = lambda t: np.sqrt((hi - t) * (t - lo)) / (2 * np.pi * beta * t)
    cdf = lambda x: quad(f, lo, x)[0]
    return np.sqrt(brentq(lambda x: cdf(x) - 0.5, lo + 1e-9, hi - 1e-9))


rows, ranks = [], []
for sid in range(s0, s1):
    rng0 = np.random.default_rng(1000 + sid); p = rng0.permutation(M0); nt = int(round(0.2 * M0)); te, hi_all = p[:nt], p[nt:]
    for mh in MH:
        t0 = time.time(); hi = hi_all if mh == "full" else hi_all[:int(mh)]
        if len(hi) > len(hi_all): continue
        rng = np.random.default_rng(5000 + sid)
        pre = Preproc("none").fit(Braw[hi]); Xh = pre.forward(Braw[hi]); Xt = pre.forward(Braw[te]); M = len(hi)
        # held-out likelihood by rank, paired rows
        folds = np.array_split(np.random.default_rng(1000 + sid).permutation(M), 5); ll = {}
        for r in RANKS:
            v = np.zeros(M)
            for f in folds:
                tr = np.setdiff1d(np.arange(M), f); v[f] = FA(r).fit(Xh[tr]).loglik(Xh[f])
            ll[r] = v
        mean = {r: ll[r].mean() for r in RANKS}; rb = max(mean, key=mean.get)
        se = {r: ll[rb].__sub__(ll[r]).std(ddof=1) / np.sqrt(M) for r in RANKS}
        r1 = min(r for r in RANKS if mean[r] >= mean[rb] - se[r]); r_arg10 = max([r for r in RANKS if r <= 10], key=lambda r: mean[r])
        fa = FA(r_arg10).fit(Xh); shr, r_hard, r_edge, y, beta = make_shr(Xh, fa)
        # BBP on the whitened loadings of a fit with rank 16 (psi from that fit), threshold sqrt(N/M)
        f16 = FA(min(16, RANKS[-1])).fit(Xh); rho16 = np.sort(np.linalg.eigvalsh((f16.L / np.sqrt(f16.psi)[:, None]).T @ (f16.L / np.sqrt(f16.psi)[:, None])))[::-1]
        r_bbp = int((rho16 > np.sqrt(N / M)).sum())
        # unknown-sigma Gavish-Donoho (median rule): omega(beta) = lambda*(beta)/sqrt(mu_beta)
        sm = np.median(y); r_hard_med = int((y > gd_lambda(beta) * sm / mp_median_sv(beta)).sum())
        ranks.append(dict(split=sid, M_h=M, block=blk, r_argmax=rb, r_argmax_cap10=r_arg10, r_1se=r1, r_bbp=r_bbp, r_shrink=r_hard, r_shrink_unknown_sigma=r_hard_med, r_edge=r_edge, sigma_med_ratio=float(sm / mp_median_sv(beta)), beta=beta, ll_best=mean[rb]))
        # fixed ranks, random observed sets -> task-optimal rank
        fx = {q: FA(q).fit(Xh) for q in FIXED}
        S_rand = {k: [sorted(rng.choice(N, k, replace=False)) for _ in range(10)] for k in kgrid}
        for k in KT:
            err = {q: [] for q in FIXED}; errs = []
            for S in S_rand[k]:
                T = np.setdiff1d(np.arange(N), S)
                for q in FIXED: err[q].append(((fx[q].predict(Xt[:, S], S)[:, T] - Xt[:, T]) ** 2).mean(1))
            for q in FIXED: rows.append((sid, M, "task_rank", f"fa_r{q}", k, -1, float(np.mean(err[q]))))
        # curves
        ctx = dict(Xh=Xh, fa=fa, rng=rng, cover=cover, cost=cost, cand=None, targets=None)
        order = list(bsel.greedy_aopt_sel(ctx, max(kgrid), "comp"))
        for sel in ["aopt_comp", "random"]:
            for k in kgrid:
                sets = [order[:k]] if sel == "aopt_comp" else S_rand[k]
                pp, ps, pd1, fl = [], [], [], []
                ea, es = [], []
                for S in sets:
                    T = np.setdiff1d(np.arange(N), S)
                    var = fa.predict(Xh[:1, S], S, return_var=True)[1][T]; pp.append(var.mean())
                    vs = shr.predict(Xh[:1, S], S, return_var=True)[1][T]; ps.append(vs.mean())
                    ke = min(k, max(shr.r, 0)); pd1.append(vs.mean() * (1 + ke / (M - ke - 1)))
                    W = fa.L[T].T @ fa.L[T]; lam = np.sort(np.linalg.eigvalsh(W))[::-1]; fl.append(fa.psi[T].mean() + lam[k:].sum() / len(T))
                    ea.append(((fa.predict(Xt[:, S], S)[:, T] - Xt[:, T]) ** 2).mean(1)); es.append(((shr.predict(Xt[:, S], S)[:, T] - Xt[:, T]) ** 2).mean(1))
                for kind, v in [("pred_plug", pp), ("pred_shr", ps), ("pred_shr_d1", pd1), ("floor", fl)]: rows.append((sid, M, kind, sel, k, -1, float(np.mean(v))))
                for nm, e in [("fa", ea), ("fa_shr", es)]:
                    m = np.mean(e, 0)
                    for i, mi in enumerate(te): rows.append((sid, M, "test_" + nm, sel, k, int(mi), float(m[i])))
        print(f"split {sid} M_h {M} r_arg {rb} r_1se {r1} r_bbp {r_bbp} r_shr {r_hard} r_edge {r_edge} time {time.time() - t0:.0f}s", flush=True)
    pd.DataFrame(rows, columns=["split", "M_h", "kind", "name", "k", "model", "mse"]).to_parquet(out + "_curves.parquet"); pd.DataFrame(ranks).to_csv(out + "_ranks.csv", index=False)
print("done")
