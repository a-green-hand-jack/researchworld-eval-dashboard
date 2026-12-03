"""Synthetic checks of the theory (see THEORY.md). Writes CSV files to results/theory/.
python theory_check.py [outdir]"""
import sys, os, itertools, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bsp import FA, greedy_D, greedy_A, greedy_Aout

out = sys.argv[1] if len(sys.argv) > 1 else "results/theory"
os.makedirs(out, exist_ok=True)


def make_model(N, r, het=1.0, snr=1.0, rng=None, scale_het=0.0):
    """Loadings ~ N(0, 1) scaled; idiosyncratic variance psi_j = loadnorm_j^2 / (snr * exp(het*g_j)), g~N(0,1).
    scale_het > 0 gives benchmarks different loading magnitudes (lognormal)."""
    L = rng.normal(size=(N, r)) / np.sqrt(r)
    L *= np.exp(scale_het * rng.normal(size=(N, 1)))
    psi = (L ** 2).sum(1) / (snr * np.exp(het * rng.normal(size=N)))
    return L, psi


def precision(L, psi, S):
    S = list(S)
    return np.eye(L.shape[1]) + (L[S] / psi[S, None]).T @ L[S]


def excess_formula(L, psi, S):
    """target-wise excess error lam_j^T P_S^{-1} lam_j for all j."""
    Pinv = np.linalg.inv(precision(L, psi, S))
    return np.einsum("ja,ab,jb->j", L, Pinv, L)


# ---------------------------------------------------------------------------------------------------------------
def check_T1(rng, reps=40, n_mc=20000):
    """Theorem 1: E[(x_j - xhat_j)^2] = psi_j + lam_j^T P_S^{-1} lam_j, known Lambda, Gaussian model."""
    rows = []
    for rep in range(reps):
        N, r = 20, int(rng.integers(2, 7))
        L, psi = make_model(N, r, het=1.0, snr=float(rng.choice([0.3, 1, 3, 10])), rng=rng, scale_het=0.3)
        k = int(rng.integers(1, 10))
        S = list(rng.choice(N, k, replace=False))
        z = rng.normal(size=(n_mc, r))
        x = z @ L.T + rng.normal(size=(n_mc, N)) * np.sqrt(psi)
        Pinv = np.linalg.inv(precision(L, psi, S))
        zhat = ((x[:, S] / psi[S]) @ L[S]) @ Pinv
        err = ((x - zhat @ L.T) ** 2).mean(0)
        pred = psi + excess_formula(L, psi, S)
        T = [j for j in range(N) if j not in S]
        rows.append(dict(rep=rep, r=r, k=k, mean_pred=pred[T].mean(), mean_mc=err[T].mean(),
                         rel_err=abs(err[T].mean() - pred[T].mean()) / pred[T].mean(),
                         max_rel_err_j=np.max(np.abs(err[T] - pred[T]) / pred[T])))
    d = pd.DataFrame(rows)
    d.to_csv(f"{out}/T1_exact_error.csv", index=False)
    return d


def check_T2(rng, reps=60):
    """Theorem 2: tr(P_S^{-1}) >= r^2 / tr(P_S), tr(P_S) = r + sum_{i in S} ||lam_i||^2/psi_i; floor for best-k:
    r^2 / (r + sum of the k largest s_i). Check on every random subset and on greedy / exhaustive-best subsets."""
    rows = []
    for rep in range(reps):
        N, r = 14, int(rng.integers(2, 6))
        L, psi = make_model(N, r, het=1.0, snr=float(rng.choice([0.3, 1, 3])), rng=rng, scale_het=0.5)
        s = (L ** 2).sum(1) / psi
        for k in range(1, 8):
            best = min(np.trace(np.linalg.inv(precision(L, psi, S))) for S in itertools.combinations(range(N), k))
            gD = greedy_D(_FAobj(L, psi), list(range(N)), k)
            tD = np.trace(np.linalg.inv(precision(L, psi, gD)))
            floor = r ** 2 / (r + np.sort(s)[::-1][:k].sum())
            rand = [np.trace(np.linalg.inv(precision(L, psi, rng.choice(N, k, replace=False)))) for _ in range(20)]
            rows.append(dict(rep=rep, r=r, k=k, best=best, greedyD=tD, floor=floor, rand_mean=np.mean(rand),
                             bound_holds=bool(best >= floor - 1e-9), tight_ratio=floor / best))
    d = pd.DataFrame(rows)
    d.to_csv(f"{out}/T2_lower_bound.csv", index=False)
    return d


class _FAobj:
    def __init__(self, L, psi):
        self.L, self.psi, self.r = L, psi, L.shape[1]


def check_T3(rng, reps=60):
    """Theorem 3: log det P_S submodular (random violation search) and greedy >= (1-1/e) exhaustive optimum."""
    viol, tot = 0, 0
    rows = []
    for rep in range(reps):
        N, r = 12, int(rng.integers(2, 6))
        L, psi = make_model(N, r, het=1.0, snr=float(rng.choice([0.3, 1, 3])), rng=rng, scale_het=0.5)
        f = lambda S: np.linalg.slogdet(precision(L, psi, S))[1] if len(S) else 0.0
        for _ in range(200):
            B_ = list(rng.choice(N, int(rng.integers(1, 8)), replace=False))
            A_ = B_[: int(rng.integers(0, len(B_)))]
            rest = [j for j in range(N) if j not in B_]
            e = int(rng.choice(rest))
            ga, gb = f(A_ + [e]) - f(A_), f(B_ + [e]) - f(B_)
            tot += 1
            viol += int(ga < gb - 1e-9)
        for k in (2, 4, 6):
            opt = max(f(list(S)) for S in itertools.combinations(range(N), k))
            gD = greedy_D(_FAobj(L, psi), list(range(N)), k)
            # f here is log det P; guarantee applies to f(S) - f(empty) = f(S) (f(empty)=0)
            rows.append(dict(rep=rep, k=k, ratio=f(gD) / opt))
    d = pd.DataFrame(rows)
    d.to_csv(f"{out}/T3_greedy_ratio.csv", index=False)
    pd.DataFrame([dict(trials=tot, violations=viol)]).to_csv(f"{out}/T3_submodularity_violations.csv", index=False)
    return d, viol, tot


def check_T3b(rng, reps=80):
    """A-type: empirical weak-submodularity ratio gamma = min over (S, L) of sum_e gain_e(S) / gain_L(S), and the
    A-greedy value vs exhaustive optimum. gamma lower bound derived in THEORY.md: gamma >= 1/(1 + max_i ||lam_i||^2/psi_i)."""
    rows = []
    for rep in range(reps):
        N, r = 10, int(rng.integers(2, 5))
        L, psi = make_model(N, r, het=1.0, snr=float(rng.choice([0.3, 1, 3, 10])), rng=rng, scale_het=0.5)
        G = L.T @ L
        fA = lambda S: np.trace(G) - np.trace(G @ np.linalg.inv(precision(L, psi, S))) if len(S) else 0.0
        gam = np.inf
        for _ in range(300):
            S = list(rng.choice(N, int(rng.integers(0, 5)), replace=False))
            rest = [j for j in range(N) if j not in S]
            Lset = list(rng.choice(rest, int(rng.integers(2, min(5, len(rest)) + 1)), replace=False))
            gL = fA(S + Lset) - fA(S)
            if gL > 1e-12:
                gam = min(gam, sum(fA(S + [e]) - fA(S) for e in Lset) / gL)
        bound = 1.0 / (1.0 + ((L ** 2).sum(1) / psi).max())          # derived in THEORY.md (Prop. 3b)
        k = 4
        opt = max(fA(list(S)) for S in itertools.combinations(range(N), k))
        gA = greedy_A(_FAobj(L, psi), list(range(N)), k)
        rows.append(dict(rep=rep, r=r, gamma_emp=gam, gamma_bound=bound, bound_ok=bool(gam >= bound - 1e-9),
                         greedyA_ratio=fA(gA) / opt, guarantee=1 - np.exp(-gam)))
    d = pd.DataFrame(rows)
    d.to_csv(f"{out}/T3b_A_weak_submodularity.csv", index=False)
    return d


def check_T4(rng):
    """Theorem 4: crossover at k = r, width set by SNR. Balanced orthogonal design: r orthogonal 'pure' benchmark
    groups of loading 1 and noise 1/snr; E_A(k) per factor = 1/(1 + m_i snr). Compares greedy-D realised
    tr(P^{-1}) with the closed form, and reports the crossover width k_hi - k_lo (error 90% -> 10% of the drop)."""
    rows = []
    r, per = 6, 6                      # r factors, `per` pure benchmarks per factor, N = r * per
    for snr in [0.1, 0.3, 1, 3, 10, 100]:
        L = np.zeros((r * per, r))
        for f in range(r):
            L[f * per:(f + 1) * per, f] = 1.0
        psi = np.full(r * per, 1.0 / snr)
        sel = greedy_D(_FAobj(L, psi), list(range(r * per)), r * per)
        for k in range(0, r * per + 1):
            S = sel[:k]
            e = np.trace(np.linalg.inv(precision(L, psi, S))) if k else float(r)
            m = np.array([sum(1 for j in S if L[j, f] == 1) for f in range(r)])
            closed = float(np.sum(1.0 / (1 + m * snr)))
            rows.append(dict(snr=snr, k=k, trPinv=e, closed_form=closed))
    d = pd.DataFrame(rows)
    d.to_csv(f"{out}/T4_crossover.csv", index=False)
    return d


def fit_and_eval(L, psi, M, S_rule, rng, miss=0.0, r_fit=None, nonlin=0.0, n_test=4000, k_list=(1, 2, 3, 5, 8, 12)):
    """Generate history of M rows (optionally MCAR-missing), fit FA by EM, select by greedy D on the fitted model,
    evaluate excess error (over irreducible psi) on fresh rows. Returns per-k dict of realised excess and predicted."""
    N, r = L.shape
    z = rng.normal(size=(M, r))
    X = z @ L.T + rng.normal(size=(M, N)) * np.sqrt(psi)
    if nonlin:
        X = X + nonlin * np.tanh(X)       # monotone nonlinearity applied after generation (misspecification)
    mu_, sd_ = X.mean(0), X.std(0)
    Zh = (X - mu_) / sd_
    if miss:
        Zh = np.where(rng.random(Zh.shape) < miss, np.nan, Zh)
    fa = FA(r_fit or r, kappa=1.0, iters=200).fit(Zh)
    zt = rng.normal(size=(n_test, r))
    Xt = zt @ L.T + rng.normal(size=(n_test, N)) * np.sqrt(psi)
    if nonlin:
        Xt = Xt + nonlin * np.tanh(Xt)
    Zt = (Xt - mu_) / sd_
    # noise-free truth for excess error: tilde x = (L z) transformed; use realised error on x minus psi (transformed)
    order = greedy_D(fa, list(range(N)), max(k_list)) if S_rule == "D" else list(rng.permutation(N))[: max(k_list)]
    res = {}
    for k in k_list:
        S = order[:k]
        rest = [j for j in range(N) if j not in S]
        pred, var = fa.predict_static(S, Zt[:, S])
        err = ((pred - Zt) ** 2)[:, rest].mean()
        res[k] = (err, var[rest].mean(), S)
    return res, fa


def check_T5(rng, reps=12):
    """Theorem 5 / finite history: realised excess error vs M. Predicted:  known-Lambda formula (floor in M) plus
    (psi_j / M) * (r - tr P_S^{-1}) from estimated target loadings. The prediction is for standardised data."""
    rows = []
    N, r, k_list = 30, 4, (2, 4, 8)
    for rep in range(reps):
        L, psi = make_model(N, r, het=0.7, snr=2.0, rng=rng, scale_het=0.3)
        # work on standardised model so formulas apply in z-units
        tot = (L ** 2).sum(1) + psi
        Ls, ps = L / np.sqrt(tot[:, None]), psi / tot
        for M in [30, 60, 120, 250, 500, 1000, 4000]:
            res, fa = fit_and_eval(Ls, ps, M, "D", rng, k_list=k_list)
            for k in k_list:
                S = res[k][2]
                rest = [j for j in range(N) if j not in S]
                P = precision(Ls, ps, S)
                Pinv = np.linalg.inv(P)
                known = (np.einsum("ja,ab,jb->j", Ls, Pinv, Ls) + ps)[rest].mean()
                extra = (ps[rest] / M).mean() * (r - np.trace(Pinv))
                rows.append(dict(rep=rep, M=M, k=k, realised=res[k][0], model_var=res[k][1],
                                 pred_known=known, pred_with_M=known + extra, irreducible=ps[rest].mean()))
    d = pd.DataFrame(rows)
    d.to_csv(f"{out}/T5_finite_history.csv", index=False)
    return d


def check_misspec(rng, reps=10):
    """Realised vs model-predicted error under misspecification: nonlinearity, heavy tails, high missingness, M small."""
    rows = []
    N, r = 30, 4
    for rep in range(reps):
        L, psi = make_model(N, r, het=0.7, snr=2.0, rng=rng, scale_het=0.3)
        tot = (L ** 2).sum(1) + psi
        Ls, ps = L / np.sqrt(tot[:, None]), psi / tot
        for name, kw in [("correct", {}), ("nonlinear", dict(nonlin=1.5)), ("miss30", dict(miss=0.3)),
                         ("miss60", dict(miss=0.6)), ("small_M", dict(M=40)), ("rank_under", dict(r_fit=2)),
                         ("rank_over", dict(r_fit=8))]:
            M = kw.pop("M", 400)
            for rule in ("D", "random"):
                res, fa = fit_and_eval(Ls, ps, M, rule, rng, k_list=(2, 4, 8), **kw)
                for k, (e, v, S) in res.items():
                    rows.append(dict(rep=rep, setting=name, rule=rule, k=k, realised=e, model_pred=v, ratio=e / v))
    d = pd.DataFrame(rows)
    d.to_csv(f"{out}/T5b_misspecification.csv", index=False)
    return d


def check_design_vs_random(rng, reps=30):
    """H2 synthetic: gap between D-greedy and random as a function of heterogeneity of psi_j (known Lambda)."""
    rows = []
    N, r = 40, 5
    for het in [0.0, 0.5, 1.0, 1.5, 2.0]:
        for rep in range(reps):
            L, psi = make_model(N, r, het=het, snr=1.0, rng=rng, scale_het=0.5 * het)
            for k in (2, 4, 6, 8, 12, 16, 24):
                D = greedy_D(_FAobj(L, psi), list(range(N)), k)
                eD = (excess_formula(L, psi, D) + psi)[[j for j in range(N) if j not in D]].mean()
                A = greedy_A(_FAobj(L, psi), list(range(N)), k)
                eA = (excess_formula(L, psi, A) + psi)[[j for j in range(N) if j not in A]].mean()
                Ao = greedy_Aout(_FAobj(L, psi), list(range(N)), k)
                eAo = (excess_formula(L, psi, Ao) + psi)[[j for j in range(N) if j not in Ao]].mean()
                er = np.mean([(excess_formula(L, psi, S) + psi)[[j for j in range(N) if j not in S]].mean()
                              for S in (rng.choice(N, k, replace=False) for _ in range(30))])
                rows.append(dict(het=het, rep=rep, k=k, err_D=eD, err_A=eA, err_Aout=eAo, err_random=er))
    d = pd.DataFrame(rows)
    d.to_csv(f"{out}/H2_design_vs_random_synthetic.csv", index=False)
    return d


def check_T5c(rng, reps=6):
    """Constant of the 1/M law: c = M * (realised - known-Lambda prediction) over a grid of (N, r, snr, het); n_test large
    so the excess (small) is resolved.  Compared with the heuristic extra*M = psibar_T (r - tr P^-1)."""
    rows = []
    for N in (20, 40):
        for r in (2, 4, 6):
            for snr in (1.0, 2.0, 4.0):
                for rep in range(reps):
                    L, psi = make_model(N, r, het=0.7, snr=snr, rng=rng, scale_het=0.3)
                    tot = (L ** 2).sum(1) + psi
                    Ls, ps = L / np.sqrt(tot[:, None]), psi / tot
                    for M in (60, 120, 250):
                        res, fa = fit_and_eval(Ls, ps, M, "D", rng, n_test=20000, k_list=(2, 4, 8))
                        for k in (2, 4, 8):
                            S = res[k][2]
                            rest = [j for j in range(N) if j not in S]
                            Pinv = np.linalg.inv(precision(Ls, ps, S))
                            known = (np.einsum("ja,ab,jb->j", Ls, Pinv, Ls) + ps)[rest].mean()
                            rows.append(dict(N=N, r=r, snr=snr, rep=rep, M=M, k=k, realised=res[k][0], pred_known=known,
                                             psibar=ps[rest].mean(), trPinv=np.trace(Pinv),
                                             heur=ps[rest].mean() * (r - np.trace(Pinv))))
    d = pd.DataFrame(rows)
    d["c"] = (d.realised - d.pred_known) * d.M
    d.to_csv(f"{out}/T5c_constant.csv", index=False)
    return d


if __name__ == "__main__":
    rng = np.random.default_rng(2026)
    if len(sys.argv) > 2 and sys.argv[2] == "T5c":
        rng = np.random.default_rng(77)
        check_T5c(rng); sys.exit()
    t = time.time()
    d1 = check_T1(rng); print("T1 max rel err of mean:", d1.rel_err.max().round(4), "max per-target:", d1.max_rel_err_j.max().round(3), flush=True)
    d2 = check_T2(rng); print("T2 bound holds:", d2.bound_holds.all(), "median tightness", d2.tight_ratio.median().round(3), flush=True)
    d3, v, tot = check_T3(rng); print("T3 submod violations", v, "/", tot, "greedy ratio min", d3.ratio.min().round(4), flush=True)
    d3b = check_T3b(rng); print("T3b gamma bound ok:", d3b.bound_ok.all(), "min gamma_emp", d3b.gamma_emp.min().round(3), flush=True)
    d4 = check_T4(rng)
    d5 = check_T5(rng); print("T5 done", time.time() - t, flush=True)
    d5b = check_misspec(rng)
    dh = check_design_vs_random(rng)
    print("all done", time.time() - t)
