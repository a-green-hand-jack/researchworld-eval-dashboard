"""E2a (claim C1): is  Var(theta_g) = V_eff + Var(m - g) N / (n (n + N))  right?  Vectorised exact simulation, synthetic, known m(f).

For each scenario of synth_grid.SCEN and each cell, R draws (chunks of B), the estimators (all paired on the same draws)
  oracle_m        g = m (the efficient benchmark; its variance estimates V_eff)
  oracle_lin      g = a + b f with the population least-squares line, pooled form  mean_lab(Y-g)+mean_all(g)  (= PPI++ with oracle lambda)
  ppipp           ppi-python 0.2.3 lambda-hat rule (re-implemented in estimators.ppi_lambda; vectorised here, checked equal in tests)
measured_excess_<x> = Var(theta_x - theta) - Var(theta_m - theta)   (paired), bootstrap CI over draws (resampling draws),
predicted_excess    = D N / (n (n + N)),   D = E (m(f) - a - b f)^2  (quadrature on a 2e6-point quantile grid).
Usage: e2a_formula.py OUT.csv R [scenario ...]
"""
import os, sys, zlib, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import synth_grid as G

CELLS = [(200, 200), (200, 800), (200, 3200), (1000, 1000), (1000, 4000), (1000, 16000)]
SEED = 20261202


def ppipp_lambda_vec(y, fl, fu):
    """(B,) lambda-hat of ppi-python 0.2.3 (overall, clipped to [0,1]); see estimators.ppi_lambda."""
    n, N = y.shape[1], fu.shape[1]
    th = (y - fl).mean(1) + fu.mean(1)
    gy, gf, gfu = y - th[:, None], fl - th[:, None], fu - th[:, None]
    cov = (gy * gf).mean(1) - gy.mean(1) * gf.mean(1)
    allf = np.concatenate([gf, gfu], axis=1)
    var = allf.var(1, ddof=1)
    lam = np.where(var > 1e-300, cov / ((1 + n / N) * np.where(var > 1e-300, var, 1.0)), 0.0)
    return np.clip(lam, 0, 1)


def run(S, n, N, R, rng, B=500):
    a, b = S.lin
    out = {k: [] for k in ("m", "lin", "ppipp")}
    for _ in range(int(np.ceil(R / B))):
        f, y = S.sample(rng, B * (n + N))
        f, y = f.reshape(B, n + N), y.reshape(B, n + N)
        fl, yl, fu = f[:, :n], y[:, :n], f[:, n:]
        rho = n / (n + N)
        mm = S.m(f)
        out["m"].append((yl - (1 - rho) * mm[:, :n]).mean(1) + (1 - rho) * mm[:, n:].mean(1) - S.theta)
        gl = a + b * fl
        out["lin"].append((yl - (1 - rho) * gl).mean(1) + (1 - rho) * (a + b * fu).mean(1) - S.theta)
        lam = ppipp_lambda_vec(yl, fl, fu)[:, None]
        out["ppipp"].append((yl - lam * fl).mean(1) + lam[:, 0] * fu.mean(1) - S.theta)
    return {k: np.concatenate(v) for k, v in out.items()}


def main(outcsv, R, names):
    rows = []
    for sname in names:
        S = G.SCEN[sname]
        for (n, N) in CELLS:
            rng = np.random.default_rng(np.random.SeedSequence([SEED, zlib.crc32(f"{sname}|{n}|{N}".encode())]))
            e = run(S, n, N, R, rng)
            Rr = len(e["m"])
            sq = {k: v ** 2 for k, v in e.items()}     # estimators are unbiased: mean square error = variance
            idx = np.random.default_rng(1).integers(0, Rr, size=(1000, Rr))
            row = dict(scenario=sname, ytype=S.ytype, D_true=S.D, EVar=S.EVar, D_rel=S.D_rel, n=n, N=N, N_over_n=N // n, n_draws=Rr,
                       V_eff_formula=S.V_eff(n, N), V_ppi_formula=S.V_ppi(n, N), predicted_excess=S.D * N / (n * (n + N)),
                       var_oracle_m=sq["m"].mean(), var_oracle_m_se=sq["m"].std() / np.sqrt(Rr), bias_oracle_m=e["m"].mean(),
                       seed=SEED, computed_on="synthetic known-truth; exact vectorised draws; f~Beta(0.6,1.2)")
            for k, nm in (("lin", "ppipp_oracle"), ("ppipp", "ppipp")):
                d = sq[k] - sq["m"]
                bs = d[idx].mean(1)
                row.update({f"measured_excess_{nm}": d.mean(), f"measured_excess_{nm}_lo": np.quantile(bs, 0.025),
                            f"measured_excess_{nm}_hi": np.quantile(bs, 0.975), f"var_{nm}": sq[k].mean()})
            rows.append(row)
            print(sname, n, N, flush=True)
        pd.DataFrame(rows).to_csv(outcsv, index=False)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3:] or list(G.SCEN))
