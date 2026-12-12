"""Review-only check of E1b: asymptotic width-ratio ceiling for a pool quantile, PPI++ (linear control
variate on 1{f<=q}) vs the efficient estimator (control variate P(Y<=q|f), 2-fold cross-fitted isotonic).
Usage: python3 -I quantile_ceiling_check.py DATADIR"""
import sys, numpy as np
from sklearn.isotonic import IsotonicRegression
d = np.load(sys.argv[1] + '/gene_expression.npz'); Y = d['Y']; f = d['Yhat']
rng = np.random.default_rng(0); fold = rng.integers(0, 2, len(Y))
for tau in (0.25, 0.5, 0.75):
    q = np.quantile(Y, tau); a = (Y <= q).astype(float); g = (f <= q).astype(float)
    m = np.empty_like(a)
    for k in (0, 1):
        tr, te = fold != k, fold == k
        m[te] = IsotonicRegression(increasing='auto', out_of_bounds='clip').fit(f[tr], a[tr]).predict(f[te])
    EV, Vm = np.mean((a - m) ** 2), np.var(m)
    va, vg, c = np.var(a), np.var(g), np.cov(a, g, ddof=0)[0, 1]
    out = []
    for n, N in ((100, 100), (100, 1000)):
        rho = N / (n + N)
        Vp = va / n - rho * c ** 2 / (vg * n)
        Ve = EV / n + Vm / (n + N)
        out.append(f"(n={n},N={N}) {np.sqrt(Ve / Vp):.3f}")
    print(f"tau={tau}: " + "  ".join(out))
