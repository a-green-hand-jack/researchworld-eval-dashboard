"""Numerical check of the theory statements exactly as stated in the paper (Props 1-4; paper-repo paper/sec/theory.tex).
Notation of the paper: sigma_j^2 = psi_j (idiosyncratic variance), omega_i = ||lam_i||^2 / sigma_i^2, A_T = mean_{j in T} lam_j lam_j^T,
E_T(S) = tr(P_S^{-1} A_T).  Writes results/theory/P*.csv and the figure CSVs results/figtab/theory_*.csv.
python3 src/theory_paper.py [P1 P2 P3 P4 curve slope real]        (seed 2027; no argument = all)
"""
import sys, os, itertools, time, glob, json
import numpy as np, pandas as pd
from scipy.optimize import minimize
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
args = sys.argv[1:]
sys.argv = sys.argv[:1]
from theory_check import make_model, precision, _FAobj, fit_and_eval
from bsp import FA, greedy_D, greedy_A, Transform, choose_rank

OUT = "results/theory"
FT = "results/figtab"
os.makedirs(OUT, exist_ok=True)
os.makedirs(FT, exist_ok=True)


def ET(L, psi, S, T):
    A = L[T].T @ L[T] / len(T)
    return float(np.trace(np.linalg.inv(precision(L, psi, S)) @ A))


def sqrtm_psd(A):
    w, V = np.linalg.eigh(A)
    return (V * np.sqrt(np.clip(w, 0, None))) @ V.T


def floor_bound(L, psi, S, T):
    A = L[T].T @ L[T] / len(T)
    om = (L ** 2).sum(1) / psi
    return float(np.trace(sqrtm_psd(A)) ** 2 / (L.shape[1] + om[list(S)].sum()))


def best_subset(L, psi, k, T, cand=None):
    cand = list(range(L.shape[0])) if cand is None else cand
    A = L[T].T @ L[T] / len(T)
    best = (np.inf, None)
    for S in itertools.combinations(cand, k):
        e = float(np.trace(np.linalg.inv(precision(L, psi, S)) @ A))
        if e < best[0]:
            best = (e, S)
    return best


# ------------------------------------------------------------------------------------------------ P1
def p1(rng):
    rows = []
    for rep in range(40):
        N, r = 24, int(rng.choice([2, 4, 6]))
        L, psi = make_model(N, r, het=float(rng.choice([0.3, 1.0])), snr=float(rng.choice([0.5, 1, 3])), rng=rng, scale_het=0.3)
        for design in ["random", "greedyD"]:
            for k in (2, 5, 10):
                S = list(rng.choice(N, k, replace=False)) if design == "random" else greedy_D(_FAobj(L, psi), list(range(N)), k)
                rest = [j for j in range(N) if j not in S]
                n = 40000
                z = rng.normal(size=(n, r))
                X = z @ L.T + rng.normal(size=(n, N)) * np.sqrt(psi)
                Pinv = np.linalg.inv(precision(L, psi, S))
                pred = (X[:, S] / psi[S]) @ L[S] @ Pinv @ L.T
                e2 = (X - pred) ** 2
                formula = psi + np.einsum("ja,ab,jb->j", L, Pinv, L)
                rel_j = np.abs(e2.mean(0) - formula)[rest] / formula[rest]
                # independence of the revealed values: error averaged over targets, in 5 bins of the Mahalanobis norm of x_S
                cov_S = L[S] @ L[S].T + np.diag(psi[S])
                md = np.einsum("ni,ij,nj->n", X[:, S], np.linalg.inv(cov_S), X[:, S])
                bins = np.digitize(md, np.quantile(md, [0.2, 0.4, 0.6, 0.8]))
                cond = np.array([e2[bins == b][:, rest].mean() for b in range(5)])
                tgt = formula[rest].mean()
                var = (L ** 2).sum(1) + psi
                skill_real = 1 - e2[:, rest].sum() / (n * var[rest].sum())
                skill_form = 1 - formula[rest].sum() / var[rest].sum()
                rows.append(dict(rep=rep, r=r, design=design, k=k, mean_rel_err=rel_j.mean(), max_rel_err=rel_j.max(),
                                 cond_dev=np.abs(cond / tgt - 1).max(), skill_real=skill_real, skill_formula=skill_form,
                                 skill_abs_err=abs(skill_real - skill_form)))
    d = pd.DataFrame(rows)
    d.to_csv(f"{OUT}/P1_exact_error.csv", index=False)
    return d


# ------------------------------------------------------------------------------------------------ P2
def p2(rng):
    rows, fl = [], []
    for rep in range(40):
        N, r = 14, int(rng.choice([2, 3, 4]))
        L, psi = make_model(N, r, het=1.0, snr=float(rng.choice([0.5, 1, 3])), rng=rng, scale_het=0.5)
        for tname in ["all", "half"]:
            T = list(range(N)) if tname == "all" else sorted(rng.choice(N, N // 2, replace=False))
            for k in (1, 2, 3, 5):
                cands = [("random", list(rng.choice(N, k, replace=False))) for _ in range(10)]
                cands.append(("greedyD", greedy_D(_FAobj(L, psi), list(range(N)), k)))
                cands.append(("greedyA", greedy_A(_FAobj(L, psi), list(range(N)), k, targets=T)))
                for name, S in cands:
                    e, b = ET(L, psi, S, T), floor_bound(L, psi, S, T)
                    rows.append(dict(rep=rep, r=r, T=tname, k=k, design=name, E=e, bound=b, holds=bool(e >= b - 1e-10), ratio=b / e))
                eb, Sb = best_subset(L, psi, k, T)
                om = np.sort((L ** 2).sum(1) / psi)[::-1]
                A = L[T].T @ L[T] / len(T)
                fl.append(dict(rep=rep, r=r, T=tname, k=k, best_E=eb, floor_Wk=float(np.trace(sqrtm_psd(A)) ** 2 / (r + om[:k].sum())),
                               bound_of_best=floor_bound(L, psi, Sb, T)))
    d = pd.DataFrame(rows)
    f = pd.DataFrame(fl)
    f["floor_ratio"] = f.floor_Wk / f.best_E
    f["floor_holds"] = f.floor_Wk <= f.best_E + 1e-10
    # equality case: axis-aligned unit-noise benchmarks, A_T = diag(a), choose omega so that P_S = c A^{1/2}
    eq = []
    for r in (2, 3, 5):
        a = rng.uniform(0.5, 2.0, r)
        c = 1.0 / np.sqrt(a).min() * 1.5          # c sqrt(a_i) >= 1.5 > 1 so omega_i = c sqrt(a_i) - 1 > 0
        w = c * np.sqrt(a) - 1
        L = np.diag(np.sqrt(w))                    # one benchmark per axis, psi = 1, omega_i = w_i
        psi = np.ones(r)
        # target set whose A_T is diag(a): use the closed form directly (T = axes weighted by a)
        A = np.diag(a)
        P = np.eye(r) + np.diag(w)
        E = float(np.trace(np.linalg.inv(P) @ A))
        b = float(np.trace(np.sqrt(A)) ** 2 / (r + w.sum()))
        # a non-proportional design with the same total omega
        w2 = np.full(r, w.mean())
        E2 = float(np.trace(np.linalg.inv(np.eye(r) + np.diag(w2)) @ A))
        eq.append(dict(r=r, E_equal_case=E, bound=b, rel_gap=abs(E - b) / b, E_same_total_omega_not_proportional=E2, bound_same=b))
    d.to_csv(f"{OUT}/P2_floor_bound.csv", index=False)
    f.to_csv(f"{OUT}/P2_floor_curve.csv", index=False)
    pd.DataFrame(eq).to_csv(f"{OUT}/P2_equality_case.csv", index=False)
    return d, f, pd.DataFrame(eq)


# ------------------------------------------------------------------------------------------------ P3
def gain_E(Pinv, A, L, psi, new):
    """tr(A (Pinv - Pinv_new)) when adding the rows `new` (batch Woodbury)."""
    Ln = L[new]
    M = np.diag(psi[new]) + Ln @ Pinv @ Ln.T
    W = Pinv @ Ln.T @ np.linalg.solve(M, Ln @ Pinv)
    return float(np.trace(A @ W))


def gamma_emp(L, psi, rng, T=None, n=6000, hill=15, smax=12, lmax=6):
    N, r = L.shape
    T = list(range(N)) if T is None else T
    A = L[T].T @ L[T] / len(T)

    def ratio(S, Lset):
        Pinv = np.linalg.inv(precision(L, psi, S))
        num = sum(gain_E(Pinv, A, L, psi, [e]) for e in Lset)
        den = gain_E(Pinv, A, L, psi, list(Lset))
        return num / den if den > 1e-14 else np.inf

    best = np.inf
    for _ in range(n):
        s = int(rng.integers(0, min(smax, N - 3) + 1))
        l = int(rng.integers(2, min(lmax, N - s) + 1))
        idx = rng.choice(N, s + l, replace=False)
        best = min(best, ratio(list(idx[:s]), list(idx[s:])))
    for _ in range(hill):                       # adversarial local search from the best random start
        s = int(rng.integers(0, min(smax, N - 3) + 1))
        l = int(rng.integers(2, min(lmax, N - s) + 1))
        idx = list(rng.choice(N, s + l, replace=False))
        cur = ratio(idx[:s], idx[s:])
        for _ in range(60):
            i, j = int(rng.integers(0, s + l)), int(rng.integers(0, N))
            if j in idx:
                continue
            new = idx.copy()
            new[i] = j
            v = ratio(new[:s], new[s:])
            if v < cur:
                idx, cur = new, v
        best = min(best, cur)
    return best


def gammas(L, psi):
    om = (L ** 2).sum(1) / psi
    g_mine = 1.0 / (1.0 + om.max())
    g_paper = float(psi.min() / (psi + (L ** 2).sum(1)).max())
    return g_mine, g_paper


def p3_synth(rng):
    rows = []
    # (i) submodularity of 1/2 logdet P_S on random chains
    viol = tot = 0
    worst = 0.0
    for rep in range(300):
        N, r = 20, int(rng.choice([2, 4, 6]))
        L, psi = make_model(N, r, het=1.0, snr=float(rng.choice([0.5, 1, 3])), rng=rng, scale_het=0.5)
        for _ in range(40):
            perm = rng.permutation(N)
            a, b = sorted(rng.integers(0, N - 1, 2))
            S, S2, e = list(perm[:a]), list(perm[:b + 1]), perm[N - 1]
            g = lambda Sx: 0.5 * (np.linalg.slogdet(precision(L, psi, list(Sx) + [e]))[1] - np.linalg.slogdet(precision(L, psi, Sx))[1])
            d = g(S) - g(S2)
            tot += 1
            worst = min(worst, d)
            viol += d < -1e-10
    rows.append(dict(kind="submodularity_logdet", n_checks=tot, violations=viol, worst_margin=worst))
    # (ii) gamma on synthetic models; greedy-A vs best subset
    out = []
    for rep in range(40):
        N, r = 14, int(rng.choice([2, 3, 4]))
        L, psi = make_model(N, r, het=float(rng.choice([0.3, 1.0, 2.0])), snr=float(rng.choice([0.5, 1, 3])), rng=rng, scale_het=0.5)
        g_m, g_p = gammas(L, psi)
        ge = gamma_emp(L, psi, rng, n=2000, hill=8, smax=6, lmax=5)
        T = list(range(N))
        for k in (2, 3, 4):
            Sg = greedy_A(_FAobj(L, psi), list(range(N)), k, targets=T)
            A = L.T @ L / N
            gred = float(np.trace(A) - ET(L, psi, Sg, T))
            eb, _ = best_subset(L, psi, k, T)
            best = float(np.trace(A) - eb)
            out.append(dict(rep=rep, N=N, r=r, k=k, gamma_emp=ge, gamma0_paper=g_p, gamma0_derived=g_m,
                            bound_paper_ok=bool(ge >= g_p - 1e-9), bound_derived_ok=bool(ge >= g_m - 1e-9),
                            greedy_over_best=gred / best, guarantee_paper=1 - np.exp(-g_p), guarantee_derived=1 - np.exp(-g_m)))
    pd.DataFrame(rows).to_csv(f"{OUT}/P3_submodularity.csv", index=False)
    d = pd.DataFrame(out)
    d.to_csv(f"{OUT}/P3_gamma_synthetic.csv", index=False)
    return d


def fit_board(name, r=None, seed=0):
    import boards
    B = {"mteb_eng": lambda: boards.mteb_board("eng"), "mteb_wide": lambda: boards.mteb_board("wide"),
         "olb_mmlu57": lambda: boards.olb_board("mmlu57"), "olb_head6": lambda: boards.olb_board("head6"),
         "olb_all62": lambda: boards.olb_board("all62"), "olb2_head6": boards.olb2_board}[name]()
    X = B.X[B.hist_ok]
    tf = Transform("z").fit(X)
    Z = tf.forward(X)
    if r is None:
        sub = Z if len(Z) <= 1500 else Z[np.random.default_rng(seed).choice(len(Z), 1500, replace=False)]
        r, _ = choose_rank(sub, seed=seed, reps=1)
    fa = FA(r, kappa=1.0, seed=seed).fit(Z)
    return fa, B


def p3_real(rng, boards_=("mteb_eng", "mteb_wide", "olb_head6", "olb2_head6", "olb_mmlu57", "olb_all62")):
    rows = []
    for name in boards_:
        fa, B = fit_board(name)
        L, psi = fa.L, fa.psi
        N = len(psi)
        g_m, g_p = gammas(L, psi)
        ge = gamma_emp(L, psi, rng, n=3000, hill=10, smax=10, lmax=6)
        row = dict(board=name, N=N, r=fa.r, gamma0_paper=g_p, gamma0_derived=g_m, gamma_emp=ge, omega_max=float(((L ** 2).sum(1) / psi).max()),
                   guarantee_paper=1 - np.exp(-g_p), guarantee_derived=1 - np.exp(-g_m))
        T = list(range(N))
        for k in (1, 2, 3):
            Sg = greedy_A(_FAobj(L, psi), list(range(N)), k, targets=T)
            A = L.T @ L / N
            eb, _ = best_subset(L, psi, k, T)
            row[f"greedy_over_best_k{k}"] = float((np.trace(A) - ET(L, psi, Sg, T)) / (np.trace(A) - eb))
        rows.append(row)
        print("p3_real", name, flush=True)
    d = pd.DataFrame(rows)
    d.to_csv(f"{OUT}/P3_gamma_real.csv", index=False)
    return d


# ------------------------------------------------------------------------------------------------ P4
def p4_curve(r, s, k, rng, restarts=12):
    """min over k loadings of norm^2 = s (psi = 1) of tr(P^{-1})  (A_T = I/r up to the factor r)."""
    def f(x):
        V = x.reshape(k, r)
        V = V / np.linalg.norm(V, axis=1, keepdims=True) * np.sqrt(s)
        return float(np.trace(np.linalg.inv(np.eye(r) + V.T @ V)))
    best = np.inf
    for _ in range(restarts):
        res = minimize(f, rng.normal(size=k * r), method="L-BFGS-B")
        best = min(best, res.fun)
    return best


def p4_formula(r, s, k):
    return (r - k) + k / (1 + s) if k <= r else r / (1 + k * s / r)


def p4(rng):
    rows = []
    for r in (3, 5):
        for s in (0.1, 0.3, 1, 3, 10, 30):
            for k in range(1, 3 * r + 1):
                num = p4_curve(r, s, k, rng, restarts=8 if k < 2 * r else 4)
                rows.append(dict(r=r, snr=s, k=k, optimum_numeric=num, formula=p4_formula(r, s, k),
                                 rel_gap=(num - p4_formula(r, s, k)) / p4_formula(r, s, k)))
    d = pd.DataFrame(rows)
    d.to_csv(f"{OUT}/P4_crossover_numeric.csv", index=False)
    # slope ratio at k = r: discrete (E(r-1)-E(r)) / (E(r)-E(r+1)) of the numeric optimum vs the formula, and the derivative ratio 1+s
    sr, cw = [], []
    for (r, s), g in d.groupby(["r", "snr"]):
        E = {0: float(r), **dict(zip(g.k, g.optimum_numeric))}
        F = {0: float(r), **dict(zip(g.k, g.formula))}
        sr.append(dict(r=r, snr=s, slope_ratio_numeric=(E[r - 1] - E[r]) / (E[r] - E[r + 1]), slope_ratio_formula_discrete=(F[r - 1] - F[r]) / (F[r] - F[r + 1]),
                       slope_ratio_derivative_1_plus_s=1 + s))
        # crossover width: k between the 90 % and 10 % points of the remaining excess error (k = 0 .. 3r), interpolated
        def width(Ed):
            ks = np.arange(0, 3 * r + 1)
            v = np.array([Ed[k] for k in ks])
            frac = (v - v[-1]) / (v[0] - v[-1])
            k90 = np.interp(0.9, frac[::-1], ks[::-1])
            k10 = np.interp(0.1, frac[::-1], ks[::-1])
            return k10 - k90
        cw.append(dict(r=r, snr=s, k_width=width(E), predicted_width=width(F)))
    pd.DataFrame(sr).to_csv(f"{OUT}/P4_slope_ratio.csv", index=False)
    cwd = pd.DataFrame(cw)
    cwd.to_csv(f"{OUT}/P4_width.csv", index=False)
    # also greedy-D on a finite pool of 60 random unit-direction candidates (the practical design) vs the continuous optimum
    gr = []
    for r in (3, 5):
        for s in (0.3, 1, 3, 10):
            Vp = rng.normal(size=(60, r))
            Vp = Vp / np.linalg.norm(Vp, axis=1, keepdims=True) * np.sqrt(s)
            sel = greedy_D(_FAobj(Vp, np.ones(60)), list(range(60)), 3 * r)
            for k in range(1, 3 * r + 1):
                gr.append(dict(r=r, snr=s, k=k, greedyD_pool=float(np.trace(np.linalg.inv(precision(Vp, np.ones(60), sel[:k])))),
                               formula=p4_formula(r, s, k)))
    pd.DataFrame(gr).to_csv(f"{OUT}/P4_greedy_pool.csv", index=False)
    return d, pd.DataFrame(sr), cwd


# ------------------------------------------------------------------------------------------------ figure CSVs from synthetic fits
SETTINGS = [  # setting_id, r, snr, label, M, missing, nonlin
    ("base_r4_snr2", 4, 2.0, "sigma_med", None, 0.0, 0.0),
    ("r2", 2, 2.0, "sigma_med", None, 0.0, 0.0),
    ("r6", 6, 2.0, "sigma_med", None, 0.0, 0.0),
    ("snr05", 4, 0.5, "sigma_high", None, 0.0, 0.0),
    ("snr8", 4, 8.0, "sigma_low", None, 0.0, 0.0),
    ("miss40", 4, 2.0, "sigma_med", None, 0.4, 0.0),
    ("misspec", 4, 2.0, "sigma_med", None, 0.0, 0.6),
]
KS = (1, 2, 3, 4, 5, 6, 8, 10, 12, 16)


def boot_ci(x, rng, B=2000):
    x = np.asarray(x, float)
    bs = rng.choice(x, (B, len(x))).mean(1)
    return np.percentile(bs, [2.5, 97.5])


def curve_and_slope(rng, reps=20):
    cur, slp = [], []
    for sid, r, snr, lab, _, miss, nl in SETTINGS:
        for Mfit in (60, 250, 1000):
            per_k = {k: [] for k in KS}
            per_k_pred = {k: [] for k in KS}
            exc = []
            for rep in range(reps):
                N = 30
                L, psi = make_model(N, r, het=0.7, snr=snr, rng=rng, scale_het=0.3)
                tot = (L ** 2).sum(1) + psi
                Ls, ps = L / np.sqrt(tot[:, None]), psi / tot
                res, fa = fit_and_eval(Ls, ps, Mfit, "D", rng, miss=miss, nonlin=nl, n_test=20000, k_list=KS)
                for k in KS:
                    S = res[k][2]
                    per_k[k].append(res[k][0])
                    per_k_pred[k].append(res[k][1])
                    if nl == 0 and miss == 0 and k in (2, 4, 8):
                        rest = [j for j in range(N) if j not in S]
                        Pinv = np.linalg.inv(precision(Ls, ps, S))
                        known = (np.einsum("ja,ab,jb->j", Ls, Pinv, Ls) + ps)[rest].mean()
                        exc.append(res[k][0] - known)
            for k in KS:
                lo, hi = boot_ci(per_k[k], rng)
                cur.append(dict(setting_id=f"{sid}_M{Mfit}", r=r, sigma_label=lab, M=Mfit, missing=miss, misspec=nl, k=k,
                                predicted=np.mean(per_k_pred[k]), realised=np.mean(per_k[k]), ci_lo=lo, ci_hi=hi, n_models=reps))
            if exc:
                lo, hi = boot_ci(exc, rng)
                slp.append(dict(setting_id=sid, M=Mfit, excess_err=np.mean(exc), ci_lo=lo, ci_hi=hi))
        print("curve", sid, flush=True)
    c = pd.DataFrame(cur)
    s = pd.DataFrame(slp)
    # prediction of the 1/M law: c_hat/M with c_hat the least-squares constant of the setting itself over M in {60,250,1000}
    s["predicted"] = np.nan
    for sid, g in s.groupby("setting_id"):
        chat = (g.excess_err * (1 / g.M)).sum() / ((1 / g.M) ** 2).sum()
        s.loc[g.index, "predicted"] = chat / g.M
        sl = np.polyfit(np.log(g.M), np.log(np.clip(g.excess_err, 1e-9, None)), 1)[0]
        s.loc[g.index, "loglog_slope"] = sl
    c.to_csv(f"{FT}/theory_curve.csv", index=False)
    s.to_csv(f"{FT}/theory_M_slope.csv", index=False)
    return c, s


def crossover_csv(rng):
    cw = pd.read_csv(f"{OUT}/P4_width.csv")
    sr = pd.read_csv(f"{OUT}/P4_slope_ratio.csv")
    d = cw.assign(ci_lo=cw.k_width, ci_hi=cw.k_width).merge(sr, on=["r", "snr"])
    d["predicted_slope_ratio"] = 1 + d.snr + d.snr / d.r          # unit-step slope ratio at k = r; 1 + snr is the derivative ratio
    d = d[["snr", "r", "k_width", "ci_lo", "ci_hi", "predicted_width", "slope_ratio_numeric", "predicted_slope_ratio", "slope_ratio_derivative_1_plus_s"]]
    d.to_csv(f"{FT}/theory_crossover.csv", index=False)


if __name__ == "__main__":
    rng = np.random.default_rng(2027)
    todo = args or ["P1", "P2", "P3", "P4", "curve", "real"]
    t = time.time()
    if "P1" in todo:
        d = p1(rng)
        print("P1 mean rel err", d.mean_rel_err.mean().round(4), "max", d.max_rel_err.max().round(3), "cond dev max", d.cond_dev.max().round(3),
              "skill abs err max", d.skill_abs_err.max().round(4), flush=True)
    if "P2" in todo:
        d, f, eq = p2(rng)
        print("P2 bound holds", d.holds.all(), "violations", int((~d.holds).sum()), "median tightness", d.ratio.median().round(3),
              "floor holds", f.floor_holds.all(), "floor_ratio median", f.floor_ratio.median().round(3), "equality gap max", eq.rel_gap.max(), flush=True)
    if "P3" in todo:
        d = p3_synth(rng)
        print("P3 gamma_emp min", d.gamma_emp.min().round(3), "paper bound ok", d.bound_paper_ok.all(), "derived ok", d.bound_derived_ok.all(),
              "greedy/best min", d.greedy_over_best.min().round(3), flush=True)
    if "P4" in todo:
        d, sr, cw = p4(rng)
        print("P4 max |rel gap|", d.rel_gap.abs().max().round(4), "worst:", d.loc[d.rel_gap.abs().idxmax(), ["r", "snr", "k"]].to_dict(), flush=True)
        crossover_csv(rng)
    if "curve" in todo:
        curve_and_slope(rng)
    if "real" in todo:
        p3_real(rng)
    print("done", time.time() - t)
