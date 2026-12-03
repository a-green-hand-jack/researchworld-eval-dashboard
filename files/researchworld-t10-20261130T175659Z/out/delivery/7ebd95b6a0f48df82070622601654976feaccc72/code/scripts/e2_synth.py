"""E2: synthetic known-truth sweep (design in scripts/synth_grid.py). Same draws for all methods.

Usage: e2_synth.py SCENARIO OUTDIR WORKERS [R]
Writes OUTDIR/e2_<scenario>.csv (coverage_width rows + the scenario's known D, E Var(Y|S), D_rel and the formula's predicted ratio),
_matched.csv (nominal sweep) and _diagnostic.csv (label-only D_hat_n vs measured isotonic_xfit/ppipp ratio).
"""
import os, sys, zlib, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import synth_grid as G
from pwci import sim, summary, estimators as E
from pwci.diagnostic import dhat_n, predicted_ratio

REF = "ppipp"


def build_methods(S):
    binary = S.ytype == "binary"
    wil = ("wilson",) if binary else ()
    a, b = S.lin
    g_m = S.m

    def oracle(y, fl, fu, rng):
        lam = len(fu) / (len(y) + len(fu)) * b
        return y, lam * fl, lam * fu

    def oracle_m(y, fl, fu, rng):         # g = m, the efficient benchmark (not a method: needs the truth)
        rho = len(y) / (len(y) + len(fu))
        return y, (1 - rho) * g_m(fl), (1 - rho) * g_m(fu)

    return [
        ("classical", lambda y, fl, fu, rng: E.classical(y, fl, fu), ("wald", "t") + wil),
        ("ppi", lambda y, fl, fu, rng: E.ppi(y, fl, fu, 1.0), ("wald",) + wil),
        ("ppipp", lambda y, fl, fu, rng: E.ppi_pp(y, fl, fu), ("wald",) + wil),
        ("ppipp_oracle", oracle, ("wald",)),
        ("ppipp_pooled", lambda y, fl, fu, rng: E.aipw(y, fl, fu, "linear", crossfit=False), ("wald",)),
        ("poststrat_ppi", lambda y, fl, fu, rng: E.aipw(y, fl, fu, "binned", 5, rng), ("wald",)),
        ("isotonic_xfit", lambda y, fl, fu, rng: E.aipw(y, fl, fu, "isotonic", 5, rng), ("wald", "t") + wil),
        ("oracle_m", oracle_m, ("wald",)),
    ]


def main(name, outdir, workers, R=None):
    S = G.SCEN[name]
    R = R or G.R
    methods = build_methods(S)
    os.makedirs(outdir, exist_ok=True)

    def sampler(rng, n, N):
        f, y = S.sample(rng, n + N)
        return f[:n], y[:n], f[n:], S.theta

    def extras(y, fl, fu, rng):
        return {f"diag_{k}": v for k, v in dhat_n(y, fl, 5, rng).items()}

    rows, mrows, drows = [], [], []
    tag = f"e2_{name}"
    for (n, N) in G.cells():
        t0 = time.time()
        key = zlib.crc32(f"{name}|{n}|{N}".encode())
        res = sim.run_cell(sampler, methods, n, N, R, G.SEED_BASE, key, workers=workers, extras=extras)
        meta = dict(source="synthetic", scenario=name, ytype=S.ytype, estimand="mean", info_set="f", D_true=S.D, EVar=S.EVar,
                    D_rel=S.D_rel, ceiling_width_ratio=float(np.sqrt(S.V_eff(n, N) / S.V_ppi(n, N))))
        r_, m_, w = summary.cell_rows(res, methods, n, N, ref=REF, seed=key % 2**31, meta=meta)
        for r in r_:
            r.update(seed_base=G.SEED_BASE, cell_key=key, truth=S.theta, predicted_excess=S.D * N / (n * (n + N)))
        rows += r_
        mrows += [dict(m, scenario=name) for m in m_]
        dh, dse, ev, vy = (res[f"diag_{k}"] for k in ("dhat", "dhat_se", "evar", "vary"))
        pr = np.array([predicted_ratio(a, b, c_, n, N) for a, b, c_ in zip(dh, ev, vy)])
        pr_hi = np.array([predicted_ratio(a - 1.96 * s, b, c_, n, N) for a, s, b, c_ in zip(dh, dse, ev, vy)])
        pr_lo = np.array([predicted_ratio(a + 1.96 * s, b, c_, n, N) for a, s, b, c_ in zip(dh, dse, ev, vy)])
        mr, mlo, mhi = sim.paired_ratio_ci(w[("isotonic_xfit", "wald")], w[(REF, "wald")], B=1000, seed=key % 2**31)
        drows.append(dict(source="synthetic", dataset=name, D_true=S.D, D_rel=S.D_rel, n=n, N=N, N_over_n=N // n, n_draws=R,
                          Dhat_mean=dh.mean(), Dhat_sd_across_draws=dh.std(ddof=1), Dhat_se_mean=dse.mean(), evar_hat_mean=ev.mean(),
                          predicted_ratio=np.median(pr), predicted_ratio_mean=pr.mean(), predicted_ratio_q025=np.quantile(pr, 0.025),
                          predicted_ratio_q975=np.quantile(pr, 0.975), predicted_ratio_ciD_lo=np.median(pr_lo),
                          predicted_ratio_ciD_hi=np.median(pr_hi), frac_draws_Dhat_ci_excludes0=(dh - 1.96 * dse > 0).mean(),
                          measured_ratio=mr, measured_ratio_lo=mlo, measured_ratio_hi=mhi,
                          ceiling_width_ratio=float(np.sqrt(S.V_eff(n, N) / S.V_ppi(n, N)))))
        print(f"{name} n={n} N={N} R={R} {time.time()-t0:.0f}s", flush=True)
        pd.DataFrame(rows).to_csv(os.path.join(outdir, tag + ".csv"), index=False)
        pd.DataFrame(mrows).to_csv(os.path.join(outdir, tag + "_matched.csv"), index=False)
        pd.DataFrame(drows).to_csv(os.path.join(outdir, tag + "_diagnostic.csv"), index=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else None)
