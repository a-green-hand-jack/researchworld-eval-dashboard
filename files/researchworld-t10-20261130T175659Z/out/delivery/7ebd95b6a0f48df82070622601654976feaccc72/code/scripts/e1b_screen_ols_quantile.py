"""E1b: population-ceiling screen for the secondary estimands (OLS coefficients, quantiles); label-side only, no coverage/width experiment.

Same logic as E1 (scripts/e1_screen.py), applied to the influence function psi of the estimand:
  V_eff  = E[Var(psi|S)]/n + Var(E[psi|S])/(n+N)            S = (X, f): information set; E[psi|S] from a cross-fitted calibrator
  V_PPI  = min_kappa  Var(psi - kappa c)/n + kappa^2 Var(c)/N   over the PPI control variate c (scalar kappa per coordinate)
  ceiling width ratio = sqrt(V_eff / V_PPI)   (<= 1)
OLS (census_income, census_education; X as shipped, no intercept added): coefficient j, psi = w_j (Y - X'theta), w_j = (Gamma^{-1} X)_j,
   c = w_j f, E[psi|S] = w_j (m_hat - X'theta) with m_hat(S) ~ E[Y|S] a cross-fitted calibrator.  The ceiling is reported in three steps (column `step`):
     (i)   linear weight: PPI++ with per-coordinate optimal kappa -- this is the reference (ratio 1 by construction); how much it gains over ppi-python's
           default scalar lambda is *measured* in E8 (`ppipp_coord` vs `ppipp`), not here; `linear_f` (cross-fitted affine regression of Y on f, X only in the score:
           an intercept and a free slope per coordinate) is the room that a *linear* function of f alone still has over the per-coordinate kappa;
     (ii)  `1d_calibration_f`: m_hat = cross-fitted isotonic regression of Y on f only (X enters only through the score weights w_j and X'theta);
     (iii) `linear_fX` (cross-fitted OLS of Y on (1,f,X)) and `full_fX` (cross-fitted boosted trees on (f,X)): the calibrator may learn the X-dependence from labels.
   PPI++ here is the per-coordinate optimal kappa (the strongest linear comparator; ppi-python's default scalar lambda is weaker).
Quantile tau (gene_expression, census_income, census_education): Y' = 1{Y <= q_tau}, PPI control variate c = 1{f <= q_tau} (the PPI quantile
   score), calibrator = cross-fitted decreasing isotonic regression of Y' on f. Ratios are those of the influence function; the density factor cancels.
Check: for the mean the same code reproduces results/headroom_screen.csv (D formula) -- see `check_mean_formula`.
10-fold out-of-fold, seed 20261206, 300 bootstrap resamples of pool rows (OOF predictions fixed).  Writes results/headroom_screen_secondary.csv
"""
import os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.isotonic import IsotonicRegression
from pwci.data import load

K, B, SEED = 10, 300, 20261206
GRID = [(100, 100), (100, 1000), (1000, 1000), (1000, 10000)]
OUT = sys.argv[1] if len(sys.argv) > 1 else "results/headroom_screen_secondary.csv"


def oof(fp, M, rng):
    fold = rng.permutation(M) % K
    out = np.empty(M)
    for k in range(K):
        tr, te = fold != k, fold == k
        out[te] = fp(tr, te)
    return out


def components(psi, c, Epsi_S, rs=None):
    """Moments of the influence function psi (per pool row), control variate c and calibrated mean Epsi_S (OOF)."""
    sl = slice(None) if rs is None else rs
    p, cc, e = psi[sl], c[sl], Epsi_S[sl]
    A = np.mean((p - e) ** 2)                     # E Var(psi|S): upper bound (OOF noise)
    Vm = max(p.var() - A, 0.0)                    # Var(E[psi|S])
    vc = cc.var()
    cv = np.mean((p - p.mean()) * (cc - cc.mean()))
    return A, Vm, vc, cv, p.var()


def ratio(mom, n, N):
    A, Vm, vc, cv, vp_ = mom
    V_eff = A / n + Vm / (n + N)
    # a constant control variate (vc = 0) gives kappa = 0, i.e. PPI++ = classical (an earlier version returned 1.0 here, wrong for gene_expression tau=.25)
    kappa = 0.0 if vc <= 1e-300 else cv / n / (vc * (1 / n + 1 / N))
    V_ppi = (vp_ - 2 * kappa * cv + kappa ** 2 * vc) / n + kappa ** 2 * vc / N
    return float(np.sqrt(min(V_eff / V_ppi, 1.0)))


def rows_for(label, dataset, info, psi, c, Epsi_S, rng, M, extra):
    mom = components(psi, c, Epsi_S)
    boots = [components(psi, c, Epsi_S, rng.integers(0, M, size=M)) for _ in range(B)]
    r = dict(dataset=dataset, estimand=label, info_set=info, n_pool=M, EVar_psi=mom[0], Var_Epsi_S=mom[1], Var_psi=mom[4],
             D_rel_psi=None, **extra)
    out = []
    for (n, N) in GRID:
        v = ratio(mom, n, N)
        bs = np.array([ratio(b, n, N) for b in boots])
        out.append(dict(r, n=n, N=N, N_over_n=N // n, width_ratio_ceiling=v, width_ratio_ceiling_lo=np.quantile(bs, 0.025),
                        width_ratio_ceiling_hi=np.quantile(bs, 0.975)))
    return out


def gbm_oof(Z, Y, rng):
    M = len(Y)
    return oof(lambda tr, te: HistGradientBoostingRegressor(max_iter=200, learning_rate=0.1, max_leaf_nodes=31, random_state=0)
               .fit(Z[tr], Y[tr]).predict(Z[te]), M, rng)


def ols(name, rng):
    Y, f, X = load(name)
    return ols_steps(name, Y, f, X, rng)


def ols_steps(name, Y, f, X, rng):
    M = len(Y)
    G = X.T @ X / M
    theta = np.linalg.solve(G, X.T @ Y / M)
    W = X @ np.linalg.inv(G)                       # row i: Gamma^{-1} x_i (symmetric Gamma)
    Z = np.column_stack([np.ones(M), f, X])
    cals = [("linear_f", "OLS of Y on (1,f)", oof(lambda tr, te: Z[te][:, :2] @ np.linalg.lstsq(Z[tr][:, :2], Y[tr], rcond=None)[0], M, rng)),
            ("1d_calibration_f", "isotonic of Y on f (X only in the score)",
             oof(lambda tr, te: IsotonicRegression(increasing="auto", out_of_bounds="clip").fit(f[tr], Y[tr]).predict(f[te]), M, rng)),
            ("linear_fX", "OLS of Y on (1,f,X)", oof(lambda tr, te: Z[te] @ np.linalg.lstsq(Z[tr], Y[tr], rcond=None)[0], M, rng)),
            ("full_fX", "GBM(f,X)", gbm_oof(np.column_stack([f, X]), Y, rng))]
    res = []
    for step, cname, m_hat in cals:
        for j in range(X.shape[1]):
            w = W[:, j]
            psi = w * (Y - X @ theta)
            res += rows_for(f"ols_coef{j}", name, "f+X", psi, w * f, w * (m_hat - X @ theta), rng, M,
                            dict(theta=theta[j], calibrator=cname, step=step, control_variate="w_j*f"))
    return res


def quantile(name, rng, taus=(0.25, 0.5, 0.75)):
    Y, f, X = load(name)
    M = len(Y)
    res = []
    for tau in taus:
        q = np.quantile(Y, tau)
        yb = (Y <= q).astype(float)
        fb = (f <= q).astype(float)
        m_hat = oof(lambda tr, te: IsotonicRegression(increasing=False, out_of_bounds="clip").fit(f[tr], yb[tr]).predict(f[te]), M, rng)
        res += rows_for(f"quantile_{tau}", name, "f", yb - yb.mean(), fb, m_hat - yb.mean(), rng, M,
                        dict(theta=q, calibrator="isotonic(decreasing) of 1{Y<=q} on f", step="1d_calibration_f", control_variate="1{f<=q}",
                              control_variate_constant=bool(fb.var() <= 1e-300)))
    return res


def check_mean_formula(name="forest"):
    """For the mean (psi = Y - theta, c = f) the kappa-minimisation equals V_eff + D N / (n(n+N)) with D the linear-vs-calibrator gap."""
    Y, f, _ = load(name)
    rng = np.random.default_rng(0)
    cal = oof(lambda tr, te: IsotonicRegression(out_of_bounds="clip").fit(f[tr], Y[tr]).predict(f[te]), len(Y), rng)
    mom = components(Y - Y.mean(), f, cal - Y.mean())
    A, Vm, vc, cv, vp_ = mom
    lin_mse = np.mean((Y - np.polyval(np.polyfit(f, Y, 1), f)) ** 2)
    D = lin_mse - A
    n, N = 200, 1000
    v_formula = A / n + Vm / (n + N) + D * N / (n * (n + N))
    kappa = cv / n / (vc * (1 / n + 1 / N))
    v_min = (vp_ - 2 * kappa * cv + kappa ** 2 * vc) / n + kappa ** 2 * vc / N
    print(f"check_mean_formula({name}): V_ppi by kappa-min {v_min:.6e}  by formula {v_formula:.6e}")
    assert abs(v_min / v_formula - 1) < 1e-6, "kappa-min and the D formula disagree"


if __name__ == "__main__":
    check_mean_formula()
    rng = np.random.default_rng(SEED)
    rows = []
    for name in ("census_income", "census_education"):
        rows += ols(name, rng)
        print(name, "ols done", flush=True)
    for name in ("gene_expression", "census_income", "census_education"):
        rows += quantile(name, rng)
        print(name, "quantile done", flush=True)
    df = pd.DataFrame(rows).drop(columns=["D_rel_psi"])
    df["computed_on"] = "whole pool (population), 10-fold out-of-fold calibrator, 300 bootstrap resamples of pool rows; ceiling is a lower bound of headroom"
    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    df.to_csv(OUT, index=False)
    pd.set_option("display.width", 250)
    print(df[["dataset", "estimand", "n", "N", "width_ratio_ceiling", "width_ratio_ceiling_lo", "width_ratio_ceiling_hi"]].round(4).to_string())
