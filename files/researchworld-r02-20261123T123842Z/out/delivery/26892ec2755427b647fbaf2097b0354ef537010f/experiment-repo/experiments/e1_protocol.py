"""E1 (H1): calibration-conditional coverage vs Beta(k, n+1-k); randomised PIT of the test count; raw max-slice gap vs its null.
Usage: e1_protocol.py FAMILY OUT_PREFIX [R]"""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, pandas as pd
from scipy.stats import betabinom, kstest
from compconf import gen, predictor, scores as S, evalx

fam, out = sys.argv[1], sys.argv[2]
R = int(sys.argv[3]) if len(sys.argv) > 3 else 500
K, tv, alpha, m, NS = 10, 0.10, 0.1, 20000, (50, 200, 1000)
rng = np.random.default_rng(424242)
pop = gen.Population(K); par = gen.tune(fam, K, tv, pop)
x, p, y = gen.draw(pop, fam, par, 4000, rng)
pr = predictor.SoftmaxReg(3, "clr" if fam in gen.LOGISTIC_FAMILIES else "ce").fit(x[:2000], y[:2000])
yd, phd = y[2000:], pr.predict(x[2000:])
bh, ci, _ = S.beta_hat(yd, phd, pmax=0.2)
gam = S.gamma_from_beta(bh)
cdir = S.fit_conc(yd, phd)
meth = {"euc": S.power_score(1.0), "hel": S.power_score(0.5), "ait": S.power_score(0), "ilrM": S.maha_score(0, yd, phd),
        "loc": S.local_score(yd, phd), "dirnll": S.dirnll_score(cdir), "pw": S.power_score(gam), "pwM": S.maha_score(gam, yd, phd)}
print(fam, "beta_hat", bh, "gamma", gam, flush=True)
rows, t0 = [], time.time()
for r in range(R):
    xs, ps, ys = gen.draw(pop, fam, par, NS[-1] + m, rng)
    phs = pr.predict(xs); phs = np.maximum(phs, 1e-12); phs /= phs.sum(1, keepdims=True)
    yc, phc, xc = ys[:NS[-1]], phs[:NS[-1]], xs[:NS[-1]]
    yt, pht, xt = ys[NS[-1]:], phs[NS[-1]:], xs[NS[-1]:]
    st = {k: f(yt, pht) for k, f in meth.items()}
    sc = {k: f(yc, phc) for k, f in meth.items()}
    for n in NS:
        k = int(np.ceil((n + 1) * (1 - alpha)))
        bb = betabinom(m, k, n + 1 - k)
        M, fm = evalx.slice_matrix(phc[:n], pht[:4000], xc[:n], xt[:4000])
        nul = evalx.null_gaps(M, fm, n, alpha, 200, rng)
        for name in meth:
            q = S.conf_threshold(sc[name][:n], alpha)
            cov = st[name] <= q
            T = int(cov.sum())
            pit = bb.cdf(T - 1) + rng.random() * bb.pmf(T)
            g = evalx.gaps(cov[:4000], M, fm, alpha)
            rows.append(dict(family=fam, method=name, n=n, rep=r, T=T, cov_cond=T / m, pit=pit, gap_raw=g["all"],
                             null_med=nul["all"], gap_min_raw=g["min"], null_min=nul["min"]))
    if r % 50 == 49:
        print(f"HUTIAN_WAKE: {fam} rep {r+1} {time.time()-t0:.0f}s" if r == R - 1 else f"{fam} rep {r+1} {time.time()-t0:.0f}s", flush=True)
df = pd.DataFrame(rows)
df.to_csv(out + ".csv.gz", index=False)
summ = []
for (mth, n), d in df.groupby(["method", "n"]):
    k = int(np.ceil((n + 1) * (1 - alpha)))
    ks = kstest(d.pit.values, "uniform")
    summ.append(dict(family=fam, method=mth, n=n, R=len(d), ks_stat=ks.statistic, ks_p=ks.pvalue, mean_cov=d.cov_cond.mean(),
                     beta_mean=k / (n + 1), var_cond=d.cov_cond.var(), var_beta=(k * (n + 1 - k)) / ((n + 1) ** 2 * (n + 2)),
                     gap_raw=d.gap_raw.mean(), null_med=d.null_med.mean()))
pd.DataFrame(summ).to_csv(out + "_summary.csv", index=False)
