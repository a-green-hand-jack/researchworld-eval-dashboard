"""Population (pool) values behind the quantile intervals: for psi_t = 1{Y<=t} at t = the pool q-quantile,
r_t2 = corr^2(psi_t, 1{f<=t}) (PPI++ control), eta_t2 = correlation ratio of psi_t on f (cross-fitted isotonic/bin, the floor control),
and the asymptotic variance ratios of PPI (lam=1), PPI++ and the floor at kappa = N/(n+N):
   V_ppi = [Var(psi-b)]/n + Var(b)/N ; V_ppipp = Var(psi)(1-kappa r2)/n ; V_floor = Var(psi)(1-kappa eta2)/n.
Width ratios = sqrt of variance ratios (same density factor in the quantile CI cancels).  -> results/oracle_quantile.csv"""
import os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from calppi.paths import RESULTS
from calppi.pools import get_source, QS, SynthSource, SYNTH
from sklearn.isotonic import IsotonicRegression


def cf_eta2(f, psi, rng, K=10, dec=True):
    n = len(psi); fold = rng.permutation(n) % K; pred = np.empty(n)
    e = np.unique(np.quantile(f, np.linspace(0, 1, 51)[1:-1])); b = np.searchsorted(e, f, side="right")
    predb = np.empty(n)
    for k in range(K):
        tr, te = fold != k, fold == k
        ir = IsotonicRegression(increasing=not dec, out_of_bounds="clip").fit(f[tr], psi[tr]); pred[te] = ir.predict(f[te])
        nb = b.max() + 1; s = np.bincount(b[tr], psi[tr], nb); c = np.bincount(b[tr], minlength=nb)
        m = np.where(c > 0, s / np.maximum(c, 1), psi[tr].mean()); predb[te] = m[b[te]]
    v = psi.var()
    return max(1 - np.mean((psi - pred) ** 2) / v, 1 - np.mean((psi - predb) ** 2) / v)


rows = []; rng = np.random.default_rng(0)
for name in ["gene_expression", "census_income", "acs_income", "california_housing"]:
    src = get_source(name); Y, f = src.Y, src.f; valid = src.q_valid(QS); tq = src.truth_q(QS)
    for q, t, ok in zip(QS, tq, valid):
        if not ok: continue
        psi = (Y <= t).astype(float); b = (f <= t).astype(float)
        Vpsi = psi.var(); Vb = b.var(); cov = np.mean((psi - psi.mean()) * (b - b.mean()))
        r2 = cov ** 2 / (Vpsi * Vb) if Vb > 0 else 0.0
        eta2 = max(cf_eta2(f, psi, rng), r2)
        rows.append(dict(source=name, q=q, t=t, F_f=b.mean(), r2_t=r2, eta2_t=eta2, Vpsi=Vpsi, Vb=Vb, covpb=cov))
for name in list(SYNTH):
    src = get_source(name)
    tq = src.truth_q(QS)
    for q, t in zip(QS, tq):
        m = src.moments(t); Vpsi = m["F"] * (1 - m["F"]); Vb = m["Pb"] * (1 - m["Pb"])
        cov = np.sqrt(m["r2"] * Vpsi * Vb) * (np.sign(-1))  # sign irrelevant for variances
        rows.append(dict(source=name, q=q, t=t, F_f=m["Pb"], r2_t=m["r2"], eta2_t=m["eta2"], Vpsi=Vpsi, Vb=Vb, covpb=-np.sqrt(m["r2"] * Vpsi * Vb)))
df = pd.DataFrame(rows)
for nm, (n, N) in {"n100_N5000": (100, 5000), "n300_N5000": (300, 5000), "n1000_N5000": (1000, 5000), "n3000_N5000": (3000, 5000), "n3000_N10000": (3000, 10000), "n1000_N10000": (1000, 10000), "n300_N2000": (300, 2000), "n1000_N2000": (1000, 2000)}.items():
    kap = N / (n + N)
    vppipp = df.Vpsi * (1 - kap * df.r2_t); vfloor = df.Vpsi * (1 - kap * df.eta2_t)
    vppi = (df.Vpsi - 2 * df.covpb + df.Vb) / n + df.Vb / N
    df[f"floor_over_ppipp_{nm}"] = np.sqrt(vfloor / n / (vppipp / n))
    df[f"ppipp_over_ppi_{nm}"] = np.sqrt(vppipp / n / vppi)
    df[f"floor_over_ppi_{nm}"] = np.sqrt(vfloor / n / vppi)
    df[f"ppipp_over_classical_{nm}"] = np.sqrt(1 - kap * df.r2_t)
df.to_csv(os.path.join(RESULTS, "oracle_quantile.csv"), index=False)
pd.set_option("display.width", 250)
print(df[["source", "q", "F_f", "r2_t", "eta2_t", "floor_over_ppipp_n3000_N5000", "floor_over_ppi_n3000_N5000"]].round(3).to_string())
