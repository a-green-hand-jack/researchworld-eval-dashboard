"""Theory-vs-simulation checks (independent of the main grid).

T1  coverage given the calibration set ~ Beta(k, n+1-k)  and the false-flag rate of naive single-split coverage CIs.
T2  conditional coverage of constant-radius balls under Dirichlet noise: first-order (Gaussian/chi-square) theory
    for the L2, Hellinger and Aitchison geometries vs. Monte-Carlo with exact Dirichlet sampling.
python -I theory_check.py results/theory
"""
import sys, os, json
import numpy as np
from scipy import stats
from scipy.special import digamma, polygamma, softmax
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cp_lib as C

out = sys.argv[1]; os.makedirs(out, exist_ok=True)
ALPHA = 0.1
res = {}

# ------------------------------------------------------------------ T1
def dirichlet(rng, A):
    G = rng.gamma(np.maximum(A, 1e-3)); return G / G.sum(1, keepdims=True)

def mu_law(rng, n, K, s=0.9):
    return softmax(s * rng.standard_normal((n, K)), axis=1)

def t1(K=3, kappa=30.0, R=3000, n_test_big=20000, n_test_naive=2000, seed=1):
    rng = np.random.default_rng(seed); rows = []
    for n in (50, 200, 1000):
        for meth in (C.L2(), C.Hell()):
            k = C.conformal_k(n, ALPHA); Cs = []; flag2 = []; flag_lo = []
            for r in range(R):
                mu = mu_law(rng, n + n_test_big, K); Y = dirichlet(rng, kappa * mu)
                s = meth.raw(Y, mu); q = C.conformal_quantile(s[:n], ALPHA)
                Cs.append((s[n:] <= q).mean())
                # naive single-split CI with only n_test_naive test points (first ones of the big test block)
                T = int((s[n:n + n_test_naive] <= q).sum())
                lo, hi = stats.beta.ppf(0.025, T, n_test_naive - T + 1) if T > 0 else 0.0, \
                         stats.beta.ppf(0.975, T + 1, n_test_naive - T) if T < n_test_naive else 1.0
                flag2.append(not (lo <= 1 - ALPHA <= hi)); flag_lo.append(hi < 1 - ALPHA)
            Cs = np.array(Cs)
            ks = stats.kstest(Cs, stats.beta(k, n + 1 - k).cdf)
            # exact theory for the naive flag rate: T | C ~ Bin(m, C), C ~ Beta(k, n+1-k)
            m = n_test_naive; Ts = np.arange(m + 1)
            pmf = stats.betabinom.pmf(Ts, m, k, n + 1 - k)
            acc = np.array([(stats.beta.ppf(0.025, t, m - t + 1) if t > 0 else 0.0) <= 1 - ALPHA <=
                            (stats.beta.ppf(0.975, t + 1, m - t) if t < m else 1.0) for t in Ts])
            th_flag = float(pmf[~acc].sum())
            th_lo = float(pmf[np.array([(stats.beta.ppf(0.975, t + 1, m - t) if t < m else 1.0) < 1 - ALPHA for t in Ts])].sum())
            b = stats.beta(k, n + 1 - k)
            rows.append(dict(K=K, kappa=kappa, n=n, method=meth.name, R=R, k=k,
                             mean_emp=float(Cs.mean()), mean_beta=float(b.mean()),
                             sd_emp=float(Cs.std(ddof=1)), sd_beta=float(b.std()),
                             ks_stat=float(ks.statistic), ks_p=float(ks.pvalue),
                             flag_emp=float(np.mean(flag2)), flag_theory=th_flag,
                             flag_se=float(np.sqrt(np.mean(flag2) * (1 - np.mean(flag2)) / R)),
                             flaglo_emp=float(np.mean(flag_lo)), flaglo_theory=th_lo))
            print(rows[-1], flush=True)
    return rows

# ------------------------------------------------------------------ T2
def quad_cdf_mc(L, shift, q2, Z):
    """P(||shift + L Z||^2 <= q2) for each row.  L:(n,d,d) lower factors, shift:(n,d), Z:(m,d)."""
    V = np.einsum("nij,mj->nmi", L, Z) + shift[:, None, :]
    return ((V ** 2).sum(-1) <= q2).mean(1)

def t2(K=3, kappa=30.0, n=300000, nth=2000, seed=2):
    rng = np.random.default_rng(seed)
    mu = mu_law(rng, n, K); Y = dirichlet(rng, kappa * mu)
    meths = {"L2": C.L2(), "Hell": C.Hell(), "Ait_eps0": C.Ait(1e-12), "Ait": C.Ait()}
    bins = C.slice_bins(mu, 5)
    sim = {}; qsim = {}
    for nm, m in meths.items():
        s = m.raw(Y, mu); q = np.quantile(s, 1 - ALPHA); qsim[nm] = float(q)
        cov = s <= q
        sim[nm] = [float(cov[bins == b].mean()) for b in range(5)]
    # theory on an independent mu sample
    mu_t = mu_law(rng, nth, K); bins_t = C.slice_bins(mu_t, 5)
    Z = rng.standard_normal((4000, K - 1))
    # tangent-space orthonormal basis of {sum=0}
    Q, _ = np.linalg.qr(np.c_[np.ones(K), np.eye(K)[:, :K - 1]]); H = Q[:, 1:]          # (K, K-1)
    th = {}
    # Hellinger: 4(kappa+1)||sqrt(y)-sqrt(mu)||^2 ~ chi2_{K-1}: conditional coverage independent of mu (first order)
    # L2: ||y-mu||^2 = sum_j lam_j Z_j^2, lam = eig(diag(mu)-mu mu')/(kappa+1)
    Ls = []
    for m_ in mu_t:
        S = (np.diag(m_) - np.outer(m_, m_)) / (kappa + 1)
        w, V = np.linalg.eigh(S); w = np.clip(w, 0, None)[1:]; V = V[:, 1:]                # drop the null direction
        Ls.append(V * np.sqrt(w))
    Ls = np.array(Ls)                                                                   # (n,K,K-1)
    f_l2 = lambda q: quad_cdf_mc(Ls, np.zeros((nth, K)), q * q, Z[:2000, :])
    # coarse grid + interpolation for the theoretical calibrated radius
    grid = np.linspace(0.02, 0.8, 40)
    cc = np.array([f_l2(g).mean() for g in grid]); q_l2 = float(np.interp(1 - ALPHA, cc, grid))
    c = f_l2(q_l2); th["L2"] = [float(c[bins_t == b].mean()) for b in range(5)]
    th["Hell"] = [1 - ALPHA] * 5
    # Aitchison (eps=0): clr(y) ~ N(m, C Sigma_psi C), m = psi(a) - mean psi(a); predictor clr(mu)
    a = kappa * mu_t
    Lc, shifts = [], []
    Cm = np.eye(K) - np.ones((K, K)) / K
    for i in range(nth):
        Sg = np.diag(polygamma(1, a[i])) - polygamma(1, a[i].sum()) * np.ones((K, K))
        S = Cm @ Sg @ Cm; w, V = np.linalg.eigh(S); w = np.clip(w, 0, None)[1:]; V = V[:, 1:]
        Lc.append(V * np.sqrt(w))
        m_ = digamma(a[i]) - digamma(a[i]).mean(); shifts.append(m_ - (np.log(mu_t[i]) - np.log(mu_t[i]).mean()))
    Lc = np.array(Lc); shifts = np.array(shifts)
    f_ai = lambda q: quad_cdf_mc(Lc, shifts, q * q, Z[:2000, :])
    grid = np.linspace(0.2, 40, 60)
    cc = np.array([f_ai(g).mean() for g in grid]); q_ai = float(np.interp(1 - ALPHA, cc, grid))
    c = f_ai(q_ai); th["Ait_eps0"] = [float(c[bins_t == b].mean()) for b in range(5)]
    # heteroscedasticity index: sd over mu of the first-order E[score^2 | mu] relative to its mean
    e2 = {"L2": (1 - (mu_t ** 2).sum(1)) / (kappa + 1),
          "Hell": np.full(nth, (K - 1) / (4 * (kappa + 1))),
          "Ait_eps0": (1 - 1 / K) * polygamma(1, a).sum(1)}
    cv = {k: float(v.std() / v.mean()) for k, v in e2.items()}
    return dict(K=K, kappa=kappa, sim_cov_by_bin=sim, theory_cov_by_bin=th, q_sim=qsim,
                q_theory=dict(L2=q_l2, Ait_eps0=q_ai, Hell=float(np.sqrt(stats.chi2.ppf(1 - ALPHA, K - 1) / (4 * (kappa + 1))))),
                cv_expected_sq_score=cv)

if __name__ == "__main__":
    which = sys.argv[2] if len(sys.argv) > 2 else "all"
    if which in ("all", "t1"):
        res["T1"] = t1()
    if which in ("all", "t2"):
        res["T2"] = []
        for K in (3, 8):
            for kappa in (15.0, 60.0):
                r = t2(K, kappa); res["T2"].append(r); print(json.dumps(r), flush=True)
    json.dump(res, open(os.path.join(out, f"theory_{which}.json"), "w"), indent=1)
