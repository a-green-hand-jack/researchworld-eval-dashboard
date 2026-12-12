"""Synthetic theory checks (T1-T5) for the rank-r Gaussian factor model y = B z + eps (centred, standardised
scale: mean ||b_j||^2 = 1 signal variance per benchmark).
usage: python3 -I synth.py OUT_DIR [--seed 0]
Writes: t1_recovery.csv, t2_law.csv (population curves), t2_cells.csv (per-cell k_eps / k_G observed vs predicted,
slope), t3_coherence.csv, t4_greedy.csv, t5_finiteM.csv. Population = exact T1 error with true parameters (no
sampling of y); `mc` = Monte Carlo with fresh test rows."""
import sys, os, itertools, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from scipy.linalg import qr
import core

ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--seed", type=int, default=0)
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
rng = np.random.default_rng(a.seed)


def make_model(N, r, sigma2, spread_c, spread_h, rng):
    """Loadings B (N x r): Gaussian rows scaled by lognormal(spread_c) row scales (heavy tail => high coherence);
    noise sigma_j^2 = sigma2 * lognormal(spread_h) (heteroscedasticity). Row scales normalised so mean ||b||^2 = 1."""
    U = rng.standard_normal((N, r))
    c = np.exp(spread_c * rng.standard_normal(N))
    B = U * c[:, None]
    B /= np.sqrt((B ** 2).sum(1).mean())
    h = np.exp(spread_h * rng.standard_normal(N))
    psi = sigma2 * h / h.mean()
    return B, psi


def pop_err(B, psi, S, T):
    """Exact per-target mean squared error (excess + floor) of the Bayesian imputer given S."""
    return (core.t1_excess(B, psi, S, T) + psi[T].sum()) / len(T)


def t1_mc(B, psi, S, T, n, rng):
    N, r = B.shape
    z = rng.standard_normal((n, r)); eps = rng.standard_normal((n, N)) * np.sqrt(psi)
    y = z @ B.T + eps
    pr = core.imp_fa(np.array([S]), None, y, T, dict(B=B, psi=psi))[0]
    e = ((pr - y[:, T]) ** 2).mean(1)
    return e.mean(), e.std() / np.sqrt(n)


def r_eff_of(B, psi, k, N):
    """r_eff(k) = #{i : (k/N) s_i^2 > 1} with s_i^2 eigenvalues of the whitened Gram (sigma^2 = 1 after whitening)."""
    Bt = B / np.sqrt(psi)[:, None]
    s2 = np.linalg.eigvalsh(Bt.T @ Bt)
    return int(np.sum(k / N * s2 > 1)), s2


# ----------------------------------------------------------------------------- T1 recovery (Monte Carlo)
rows = []
for (N, r, s2, sc, sh) in [(40, 4, 0.2, 0.0, 0.0), (40, 4, 0.2, 1.5, 0.0), (40, 4, 0.2, 0.0, 1.0), (40, 8, 0.5, 1.0, 1.0), (40, 2, 0.05, 0.0, 0.0)]:
    B, psi = make_model(N, r, s2, sc, sh, rng)
    nT = int(0.3 * N)
    for rep in range(3):
        perm = rng.permutation(N); T, P = perm[:nT], perm[nT:]
        for k in [kk for kk in (r, 2 * r, 4 * r) if kk <= len(P)]:
            S = rng.choice(P, k, replace=False)
            th = pop_err(B, psi, S, T)
            mc, se = t1_mc(B, psi, S, T, 200000, rng)
            rows.append(dict(N=N, r=r, sigma2=s2, spread_c=sc, spread_h=sh, rep=rep, k=k, t1=th, mc=mc, mc_se=se, z=(mc - th) / se))
t1 = pd.DataFrame(rows); t1.to_csv(f"{a.out}/t1_recovery.csv", index=False)
print("T1: max |z| =", t1.z.abs().max().round(2), " max rel err =", ((t1.mc - t1.t1).abs() / t1.t1).max().round(4), "n =", len(t1), flush=True)

# ----------------------------------------------------------------------------- T2 law, k_eps / k_G, T3 coherence
cells, curves, coh = [], [], []
N, nT = 60, 18
KG = [1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 32, 42]
for (r, s2, sc, sh) in itertools.product([2, 4, 8], [0.05, 0.2, 0.8], [0.0, 1.0, 2.0], [0.0, 1.0]):
    for rep in range(5):
        B, psi = make_model(N, r, s2, sc, sh, rng)
        perm = rng.permutation(N); T, P = np.sort(perm[:nT]), np.sort(perm[nT:])
        mu_t, _ = core.coherence(B[:], psi)                      # whitened coherence (all benchmarks)
        floor = psi[T].sum() / nT
        var0 = (np.sum(B[T] ** 2, 1) + psi[T]).mean()           # k=0 column-mean MSE
        errP = pop_err(B, psi, P, T)
        ex_rand, ex_qr, ex_gr = {}, {}, {}
        # designed sets: pivoted QR on the whitened loadings of the pool (rows = benchmarks) and variance-greedy
        Bt = B / np.sqrt(psi)[:, None]
        _, _, piv = qr(Bt[P].T, mode="economic", pivoting=True)
        order_qr = list(P[piv]); order_gr = core.greedy_variance_order(B, psi, P, T, len(P))
        for k in KG:
            if k >= len(P):
                continue
            draws = [rng.choice(P, k, replace=False) for _ in range(200)]
            e_r = np.mean([pop_err(B, psi, S, T) for S in draws])
            e_q = pop_err(B, psi, np.array(order_qr[:k]), T); e_g = pop_err(B, psi, np.array(order_gr[:k]), T)
            re_, s2e = r_eff_of(B, psi, k, N)
            # T2 closed-form excess (per target), whitened scale: sum_i (1-k/N) s_i^2/(1+(k/N) s_i^2) in noise units -> times mean psi_T
            t2_ex = floor / N * np.sum(s2e / (1 + k / N * s2e))  # T2 per-target excess (G_T ~ (|T|/N) G, whitened s_i^2)
            curves.append(dict(r=r, sigma2=s2, spread_c=sc, spread_h=sh, rep=rep, k=k, mu=mu_t, r_eff=re_, floor=floor,
                               exc_random=e_r - floor, exc_qr=e_q - floor, exc_greedy=e_g - floor,
                               t2_excess=t2_ex, var0=var0, errP=errP))
c = pd.DataFrame(curves); c.to_csv(f"{a.out}/t2_law.csv", index=False)
print("T2/T3 curves", c.shape, flush=True)

# per-cell summary: k_eps, k_G observed vs predicted, slope of log(excess/floor) vs log(r_eff/k)
for key, g in c.groupby(["r", "sigma2", "spread_c", "spread_h", "rep"]):
    g = g.sort_values("k")
    floor = g.floor.iloc[0]; var0 = g.var0.iloc[0]; errP = g.errP.iloc[0]
    res = dict(zip(["r", "sigma2", "spread_c", "spread_h", "rep"], key)); res["mu"] = g.mu.iloc[0]
    rmse_k = np.sqrt(g.exc_random + floor); rmse0, rmseP = np.sqrt(var0), np.sqrt(errP)
    Gk = (rmse0 - rmse_k) / (rmse0 - rmseP)
    rho = var0 / floor
    for eps in (0.5, 1.0):
        ok = g[(g.exc_random / floor <= eps)]
        res[f"k_eps_obs_{eps}"] = ok.k.min() if len(ok) else np.nan
        # self-consistent prediction: smallest k with r_eff(k)/k <= eps and k >= r_eff(k)
        pr = g[(g.r_eff / g.k <= eps)]
        res[f"k_eps_pred_{eps}"] = pr.k.min() if len(pr) else np.nan
    okG = g[Gk.values >= 0.9]
    res["k_G_obs"] = okG.k.min() if len(okG) else np.nan
    reff_for_G = g.r_eff.max()
    res["k_G_pred"] = float(core.k_g_pred(reff_for_G, rho)); res["rho"] = rho; res["r_eff_max"] = reff_for_G
    sel = g[(g.r_eff > 0) & (g.k >= g.r_eff)]
    if len(sel) >= 4 and (sel.exc_random > 0).all():
        x = np.log(sel.r_eff / sel.k); y = np.log(sel.exc_random / floor)
        res["slope"] = np.polyfit(x, y, 1)[0] if x.std() > 0 else np.nan
    # T3: designed vs random gap at k = r..2r, ratio of excess
    kk = g[(g.k >= res["r"]) & (g.k <= 2 * res["r"])]
    res["gap_random_minus_qr"] = (kk.exc_random - kk.exc_qr).mean(); res["gap_random_minus_greedy"] = (kk.exc_random - kk.exc_greedy).mean()
    res["gap_rel_greedy"] = ((kk.exc_random - kk.exc_greedy) / (kk.exc_random + floor)).mean()
    cells.append(res)
cl = pd.DataFrame(cells); cl.to_csv(f"{a.out}/t2_cells.csv", index=False)
print("T2 cells", cl.shape, flush=True)

# ----------------------------------------------------------------------------- T4 greedy vs exhaustive
rows = []
for rep in range(60):
    N4, r = 24, int(rng.choice([2, 4]))
    B, psi = make_model(N4, r, float(rng.choice([0.05, 0.2, 0.8])), float(rng.choice([0.0, 1.0, 2.0])), float(rng.choice([0.0, 1.0])), rng)
    perm = rng.permutation(N4); T, P = perm[:7], perm[7:7 + 12]
    VarT = (np.sum(B[T] ** 2, 1) + psi[T]).sum()
    for k in range(2, 7):
        best = min(itertools.combinations(P, k), key=lambda S: core.t1_excess(B, psi, np.array(S), T))
        e_opt = core.t1_excess(B, psi, np.array(best), T)
        og = core.greedy_variance_order(B, psi, P, T, k)
        e_gr = core.t1_excess(B, psi, np.array(og), T)
        f_opt, f_gr = VarT - psi[T].sum() - e_opt, VarT - psi[T].sum() - e_gr   # explained variance f(S) (signal part)
        # f(S)= sum_T Var(y_j)-Var(y_j|y_S) = signal variance - excess ; (floor cancels)
        C = B[P] @ B[P].T + np.diag(psi[P]); gamma_lb = psi[P].min() / np.diag(C).max()
        rows.append(dict(rep=rep, r=r, k=k, f_opt=f_opt, f_greedy=f_gr, ratio=f_gr / f_opt, bound=1 - np.exp(-gamma_lb),
                         gamma_lb=gamma_lb, exc_opt=e_opt, exc_greedy=e_gr))
t4 = pd.DataFrame(rows); t4.to_csv(f"{a.out}/t4_greedy.csv", index=False)
print("T4: min ratio", t4.ratio.min().round(4), "median", t4.ratio.median().round(4), "bound median", t4.bound.median().round(4), flush=True)

# ----------------------------------------------------------------------------- T5 finite M, selector overfit
rows = []
N5, r5, s5, T5n = 40, 4, 0.2, 12
for rep in range(20):
    B, psi = make_model(N5, r5, s5, 1.5, 0.0, rng)
    perm = rng.permutation(N5); T, P = np.sort(perm[:T5n]), np.sort(perm[T5n:])
    test = (rng.standard_normal((4000, r5)) @ B.T + rng.standard_normal((4000, N5)) * np.sqrt(psi))
    floor = psi[T].mean()
    for M in [30, 60, 120, 240, 480]:
        tr = rng.standard_normal((M, r5)) @ B.T + rng.standard_normal((M, N5)) * np.sqrt(psi)
        mu, sd = tr.mean(0), tr.std(0)
        Ztr, Zte = (tr - mu) / sd, (test - mu) / sd
        sdT = sd[T]
        Bh, ph = core.fit_fa(Ztr, r5)
        ctx = dict(B=Bh, psi=ph)
        for kk in [r5, 2 * r5, 4 * r5]:
            out = dict(rep=rep, M=M, k=kk, floor=floor)
            for name, S in [("ours", core.greedy_variance_order(Bh, ph, P, T, kk)),
                            ("wrapper", core.wrapper_greedy_order(Ztr, P, T, kk)),
                            ("random", list(rng.choice(P, kk, replace=False)))]:
                pr = core.imp_fa(np.array([S]), None, Zte, T, ctx)[0]
                out[f"mse_fa_{name}"] = (((pr - Zte[:, T]) * sdT) ** 2).mean()
                pe = core.IMPUTERS["ridge"](np.array([S]), Ztr, Zte, T, ctx)[0]
                out[f"mse_ridge_{name}"] = (((pe - Zte[:, T]) * sdT) ** 2).mean()
            # true-parameter reference with the same S ('ours' order on TRUE B) in raw units of this draw
            St = core.greedy_variance_order(B / sd[:, None], psi / sd ** 2, P, T, kk)
            out["t1_true_ours"] = pop_err(B, psi, np.array(St), T)
            rows.append(out)
t5 = pd.DataFrame(rows); t5.to_csv(f"{a.out}/t5_finiteM.csv", index=False)
print(t5.groupby("M")[["mse_fa_ours", "mse_fa_wrapper", "mse_fa_random", "mse_ridge_ours", "mse_ridge_wrapper", "t1_true_ours"]].mean().round(3), flush=True)
