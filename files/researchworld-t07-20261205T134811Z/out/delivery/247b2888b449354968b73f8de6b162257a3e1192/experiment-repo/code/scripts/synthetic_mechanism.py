"""Synthetic mechanism and cross-fitting condition (Brief rev 9, requests 2 and 3). Exploratory; no frozen contrast depends on it.
Worlds with known structure: weak1 (one factor, small discriminations: item difficulty dominates), rasch1 (Rasch, discrimination 1),
strong4 (four factors, sharp discriminations); target abilities in range (shift 0) or shifted by +2 source-sd on the first factor.
Per replication a world is drawn (200 sources, 60 targets, N items), the predictor (latent-factor model, k = 1 Rasch or k = 4) is fitted on
the sources, and for designs random / strat (stratified by source difficulty) and n in {10, 25, 50, 100}, `draws` subsets are drawn.
Estimators (same code path as the study: fewitems.irt.irt_pieces): mean (plain sample mean), irt0 (lambda = 0), lambda in {n/N, 0.25, 0.5, 1}
with the cross-fitted (cf) and the in-sample (naive) residual, and lamhat = the lambda of that grid (cf residual) with the lowest MAE in a replay inside the
sources (40 pseudo-targets held out of the sources, same design and n, 3 draws), as in the study (sources only). Prior scale 1 (regularised, as in the study)
and 1e4 (unregularised, ~ maximum likelihood), the latter only to read the cross-fitting condition.
Output per (rep, cell): MAE, bias, normal (1.96 se, finite-population corrected) and t_{n-1} coverage of the difference-type estimators, in-sample residual bias,
the effective degrees of freedom of the target-ability fit, and the in-sample / cross-fitted residual against the full-population residual (y - f_N).
Rev 10 additions: `miss1`, a world the predictor's model class does not contain (one ability; 30% of the items non-monotone in the ability, the rest with a guessing floor
c ~ U(0, 0.3) and heterogeneous slopes); and `fit:<benchmark>`, a world whose items (4-factor loadings and difficulties) and ability distribution are the 4-factor logistic
fit to the real matrix (data/raw, data pinned in REPRODUCE.md); sources are 100 draws from the fitted ability distribution, targets in range or shifted by +2 sd along the leading
ability axis; N is the real item count and n = nominal_n(f, N) for f in 0.02, 0.05, 0.10 (--fs); the unregularised prior is skipped there (--priors 1).
python code/scripts/synthetic_mechanism.py --world strong4 --shift 0 --reps 60 --out results/synthetic_mech/strong4_s0.csv"""
import argparse, os, sys, time, warnings, zlib
import numpy as np, pandas as pd, torch
from scipy import stats
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from fewitems.irt import fit_lf, irt_pieces, fit_theta, _sig
from fewitems.designs import DesignCtx, draw_design
from fewitems.cells import nominal_n
from fewitems.data import load_bench

NS = [10, 25, 50, 100]
DESIGNS = ["random", "strat"]
LAMS = ["0", "n/N", "0.25", "0.5", "1"]
PRIORS = [1.0, 1e4]
CLASSES = [("rasch", 1), ("lf4", 4)]
M_SRC, M_INNER, T, DRAWS_INNER = 200, 40, 60, 3


_FIT = {}


def fitted(bench):
    """4-factor logistic fit to the real matrix (all models), cached per process: loadings V (N x 4), difficulties b, ability mean/covariance."""
    if bench not in _FIT:
        X, _, _ = load_bench(bench)
        m = fit_lf(X, 4, iters=250, seed=0)
        _FIT[bench] = (m.V.numpy().astype(np.float64), m.b.numpy().astype(np.float64), m.mu.numpy().astype(np.float64), m.Sigma.numpy().astype(np.float64), X.shape)
    return _FIT[bench]


def world(rng, kind, M, T, N, shift):
    if kind == "miss1":
        a = np.exp(rng.normal(0, 0.5, N)); b = rng.normal(0, 1.2, N); c = rng.uniform(0, 0.3, N); bump = rng.random(N) < 0.3; t0 = rng.normal(0, 1, N)
        def f(t):
            t = t[:, :1]
            mono = c + (1 - c) / (1 + np.exp(-(a * t + b)))
            bmp = 1 / (1 + np.exp(-(b + 2 - a * (t - t0) ** 2)))
            return np.where(bump, bmp, mono)
        th = rng.normal(0, 1, (M, 1)); tt = rng.normal(0, 1, (T, 1)); tt[:, 0] += shift
        return (rng.random((M, N)) < f(th)).astype(np.uint8), (rng.random((T, N)) < f(tt)).astype(np.uint8)
    if kind.startswith("fit:"):
        V, b, mu, Sg, _ = fitted(kind[4:])
        ev, evec = np.linalg.eigh(Sg); lead = evec[:, -1]; lead = lead if (V @ lead).mean() >= 0 else -lead; sd = float(np.sqrt(ev[-1]))  # sign: towards higher accuracy
        th = rng.multivariate_normal(mu, Sg, M); tt = rng.multivariate_normal(mu, Sg, T) + shift * sd * lead
        f = lambda t: 1 / (1 + np.exp(-(t @ V.T + b)))
        return (rng.random((M, N)) < f(th)).astype(np.uint8), (rng.random((T, N)) < f(tt)).astype(np.uint8)
    d = 4 if kind == "strong4" else 1
    if kind == "strong4":
        V = rng.normal(0, 1.0, (N, d)); V[:, 0] = np.exp(rng.normal(0.3, 0.3, N))
    else:
        V = np.full((N, 1), 0.4 if kind == "weak1" else 1.0)
    b = rng.normal(0, 1.2, N)
    th = rng.normal(0, 1, (M, d)); tt = rng.normal(0, 1, (T, d)); tt[:, 0] += shift
    f = lambda t: 1 / (1 + np.exp(-(t @ V.T + b)))
    return (rng.random((M, N)) < f(th)).astype(np.uint8), (rng.random((T, N)) < f(tt)).astype(np.uint8)


def edf_of(m, idx, w, prior, theta):
    """Effective degrees of freedom of the MAP ability fit per target: trace of W^1/2 Vs H^-1 Vs' W^1/2 at the MAP (H = Vs' W Vs + prior precision)."""
    c = torch.as_tensor(w * len(idx), dtype=torch.float32)
    Vs, bs = m.V[idx], m.b[idx]
    P = m.prior_precision(prior)
    p = _sig(theta @ Vs.T + bs); W = p * (1 - p) * c[None, :]
    H = torch.einsum("tn,nk,nl->tkl", W, Vs, Vs) + P
    A = torch.einsum("tn,nk->tnk", W, Vs)  # W Vs
    return torch.einsum("tnk,tkl,nl->t", A, torch.linalg.inv(H), Vs).numpy()


def lam_val(l, n, N):
    return n / N if l == "n/N" else float(l)


def rep_rows(world_kind, shift, rep, draws, N, m_src=M_SRC, ns=NS, priors=PRIORS):
    seed = zlib.crc32(f"mech|{world_kind}|{shift}|{rep}".encode())
    rng = np.random.default_rng(seed)
    Xs, Xt = world(rng, world_kind, m_src, T, N, shift)
    y = Xt.mean(1)
    rows, diag = [], None
    for cls, k in CLASSES:
        m = fit_lf(Xs, k, rasch=(k == 1), iters=250, seed=rep)
        m4 = m if k == 4 else fit_lf(Xs, 4, iters=250, seed=rep)
        ctx = DesignCtx(Xs, m4)
        # replay inside the sources for lamhat: 160 pseudo-sources, 40 pseudo-targets
        perm = rng.permutation(m_src); ps, pt = perm[M_INNER:], perm[:M_INNER]
        mi = fit_lf(Xs[ps], k, rasch=(k == 1), iters=250, seed=rep)
        ctxi = DesignCtx(Xs[ps], fit_lf(Xs[ps], 4, iters=250, seed=rep) if k == 1 else mi)
        yi = Xs[pt].mean(1)
        for prior in priors:
            for design in DESIGNS:
                for n in ns:
                    lam_err = {l: [] for l in LAMS}
                    for d in range(DRAWS_INNER):
                        idx, w = draw_design(design, ctxi, n, rng, seed % 100000 + 1000 + d)
                        q = irt_pieces(mi, Xs[pt][:, idx].astype(np.float32), idx, w, prior, rng=rng)
                        for l in LAMS:
                            lam_err[l].append(np.abs(q["fN"] + lam_val(l, n, N) * q["rcf"] - yi).mean())
                    lamhat = min(LAMS, key=lambda l: np.mean(lam_err[l]))
                    acc = {}
                    for d in range(draws):
                        idx, w = draw_design(design, ctx, n, rng, seed % 100000 + d)
                        nn = len(idx); fpc = max(1 - nn / N, 0.0)
                        Y = Xt[:, idx].astype(np.float32)
                        q = irt_pieces(m, Y, idx, w, prior, rng=rng)
                        th = fit_theta(m, torch.as_tensor(Y), idx, torch.as_tensor(w * nn, dtype=torch.float32), prior)
                        edf = edf_of(m, idx, w, prior, th)
                        rtrue = y - q["fN"]
                        se = np.sqrt(q["rvar"] / nn * fpc)
                        est = {"mean": q["ybar"], "irt0": q["fN"]}
                        for l in LAMS[1:]:
                            lv = lam_val(l, nn, N); est[f"lam{l}_cf"] = q["fN"] + lv * q["rcf"]; est[f"lam{l}_naive"] = q["fN"] + lv * q["rnaive"]
                        est["lamhat_cf"] = q["fN"] + lam_val(lamhat, nn, N) * q["rcf"]
                        tcrit = stats.t.ppf(0.975, max(nn - 1, 1))
                        for name, e in est.items():
                            err = e - y
                            r = dict(mae=np.abs(err).mean(), bias=err.mean(), mse=(err ** 2).mean())
                            if name in ("lam1_cf", "lam1_naive"):
                                r.update(cover_normal=float((np.abs(err) <= 1.96 * se).mean()), cover_t=float((np.abs(err) <= tcrit * se).mean()), width_t=float((2 * tcrit * se).mean()))
                            if name in ("lam1_cf", "lam1_naive"):
                                rr = q["rnaive"] if name.endswith("naive") else q["rcf"]
                                r.update(resid_mean=float(rr.mean()), resid_true_mean=float(rtrue.mean()), resid_bias=float((rr - rtrue).mean()),
                                         resid_abs_bias=float(np.abs(rr - rtrue).mean()), edf=float(edf.mean()), edf_over_n=float((edf / nn).mean()),
                                         slope=float(np.cov(rr, rtrue)[0, 1] / max(np.var(rtrue, ddof=1), 1e-12)), lamhat=np.nan)
                            if name == "lamhat_cf":
                                r.update(lamhat_n_over_N=float(lamhat == "n/N"), lamhat=lam_val(lamhat, nn, N))
                            acc.setdefault(name, []).append(r)
                    for name, lst in acc.items():
                        agg = {kk: float(np.nanmean([x.get(kk, np.nan) for x in lst])) for kk in set().union(*[x.keys() for x in lst])}
                        rows.append(dict(world=world_kind, shift=shift, rep=rep, predictor=cls, prior=prior, design=design, n=n, N=N, estimator=name, **agg))
    p = Xs.mean(0); Z = Xs - Xs.mean(0, keepdims=True); s = np.linalg.svd(Z.astype(np.float32), compute_uv=False) ** 2; s /= s.sum()
    diag = dict(world=world_kind, shift=shift, rep=rep, N=N, eff_rank=float(np.exp(-(s * np.log(s + 1e-12)).sum())), difficulty_sd=float(p.std()),
                n_items_p_near_half=int(((p > 0.4) & (p < 0.6)).sum()), target_acc_sd=float(y.std()), mean_target_acc=float(y.mean()))
    return rows, diag


warnings.filterwarnings("ignore", message="Mean of empty slice")  # nanmean over keys that only some estimators have


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--world", required=True, help="weak1 | rasch1 | strong4 | miss1 | fit:<benchmark>"); ap.add_argument("--shift", type=float, required=True)
    ap.add_argument("--reps", type=int, default=60); ap.add_argument("--draws", type=int, default=4); ap.add_argument("--N", type=int, default=1000)
    ap.add_argument("--fs", type=float, nargs="*", default=None, help="budgets as fractions of N (n = nominal_n); default n in 10, 25, 50, 100")
    ap.add_argument("--priors", type=float, nargs="*", default=PRIORS); ap.add_argument("--m_src", type=int, default=M_SRC)
    ap.add_argument("--threads", type=int, default=1); ap.add_argument("--rep0", type=int, default=0); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    torch.set_num_threads(a.threads)
    rows, dg, t0 = [], [], time.time()
    N = fitted(a.world[4:])[4][1] if a.world.startswith("fit:") else a.N
    ns = NS if a.fs is None else sorted({nominal_n(N, f) for f in a.fs})
    for rep in range(a.rep0, a.rep0 + a.reps):
        r, d = rep_rows(a.world, a.shift, rep, a.draws, N, a.m_src, ns, a.priors); rows += r; dg.append(d)
        print(a.world, a.shift, rep, f"{time.time() - t0:.0f}s", flush=True)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    pd.DataFrame(rows).to_csv(a.out, index=False); pd.DataFrame(dg).to_csv(a.out.replace(".csv", "_diag.csv"), index=False)


if __name__ == "__main__":
    main()
