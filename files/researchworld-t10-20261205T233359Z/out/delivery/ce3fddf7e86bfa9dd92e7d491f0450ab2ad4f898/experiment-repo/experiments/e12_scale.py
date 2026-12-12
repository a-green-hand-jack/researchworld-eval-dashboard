"""E12 (exploratory, semi-synthetic; requested in experiment-repo#11 (c)): does 'PPI++ is at the floor' depend on the scale of the score?
Pool functionals only (no repetitions). Each score f of the nine supplied sets (mean) and of the four continuous sets (quantiles at 0.25/0.5/0.75) is replaced by a fixed
monotone transform T(f) chosen without looking at Y:  identity; cube  = z^3, z = (f - mean f)/sd f;  logistic = 1/(1 + exp(-z));  cube_s, logistic_s = the same rescaled to the mean and sd of f (the score stays on its own scale; used for quantiles, where the threshold t is on the scale of Y); logit = log(p/(1-p)) with p = f
clipped to [1e-3, 1-1e-3] (only for scores in [0,1] with more than two values).  The score's rank is unchanged, so the isotonic (floor) control and CalPPI's h(f) are
unchanged; PPI++'s control (f for the mean, 1{T(f) <= t} for a CDF value at the Y-scale threshold t) is not.
Per row: r2 (squared correlation of psi with PPI++'s control), eta2 (correlation ratio of psi on f; invariant, recomputed), predicted width ratio floor/PPI++ at
kappa = 2000/2200 = 10000/11000 (n = 200, N = 2000 and n = 1000, N = 10000) and ppipp_over_classical = sqrt(1 - kappa r2).  -> results/e12_scale.csv
usage: e12_scale.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from calppi.paths import RESULTS
from calppi.data import pool, PPI_SETS
from calppi.pools import get_source
from sklearn.isotonic import IsotonicRegression

KAP = 2000 / 2200
TRANS = {
    "identity": lambda f: f,
    "cube": lambda f: ((f - f.mean()) / f.std()) ** 3,
    "logistic": lambda f: 1 / (1 + np.exp(-(f - f.mean()) / f.std())),
    "cube_s": lambda f: f.mean() + f.std() * (lambda z: (z - z.mean()) / z.std())(((f - f.mean()) / f.std()) ** 3),  # cube, rescaled to the mean and sd of f (score stays on its own scale)
    "logistic_s": lambda f: f.mean() + f.std() * (lambda z: (z - z.mean()) / z.std())(1 / (1 + np.exp(-(f - f.mean()) / f.std()))),
    "logit": lambda f: np.log(np.clip(f, 1e-3, 1 - 1e-3) / (1 - np.clip(f, 1e-3, 1 - 1e-3))),
}


def cf_eta2(f, psi, rng, K, dec):
    n = len(psi); fold = rng.permutation(n) % K; pred = np.empty(n)
    e = np.unique(np.quantile(f, np.linspace(0, 1, 51)[1:-1])); b = np.searchsorted(e, f, side="right"); nb = b.max() + 1; pb = np.empty(n)
    for k in range(K):
        tr, te = fold != k, fold == k
        pred[te] = IsotonicRegression(increasing=not dec, out_of_bounds="clip").fit(f[tr], psi[tr]).predict(f[te])
        s = np.bincount(b[tr], psi[tr], nb); c = np.bincount(b[tr], minlength=nb)
        pb[te] = np.where(c > 0, s / np.maximum(c, 1), psi[tr].mean())[b[te]]
    v = psi.var()
    return max(1 - np.mean((psi - pred) ** 2) / v, 1 - np.mean((psi - pb) ** 2) / v)


rows = []
for si, name in enumerate(list(PPI_SETS) + ["acs_income", "california_housing"]):
    if name in PPI_SETS:
        Y, f = pool(name)
    else:
        Y, f = get_source(name).Y, get_source(name).f
    ok_logit = f.min() >= 0 and f.max() <= 1 and len(np.unique(f)) > 2
    kb = 20 if len(Y) < 3000 else 10 if len(Y) < 100000 else 5
    eta2_f = cf_eta2(f, Y, np.random.default_rng(si), kb, dec=np.corrcoef(Y, f)[0, 1] < 0)  # invariant to monotone transforms of f
    for tn, T in TRANS.items():
        if (tn == "logit" and not ok_logit) or tn.endswith("_s"):  # affine rescaling does not change the mean control
            continue
        g = T(f)
        if g.std() == 0:
            continue
        r2 = np.corrcoef(Y, g)[0, 1] ** 2
        eta2 = max(eta2_f, r2)
        rows.append(dict(dataset=name, estimand="mean", q=np.nan, transform=tn, kappa=KAP, r2=r2, eta2=eta2, nonlinearity_index=(eta2 - r2) / (1 - r2),
                         floor_over_ppipp=np.sqrt((1 - KAP * eta2) / (1 - KAP * r2)), ppipp_over_classical=np.sqrt(1 - KAP * r2)))
    print(name, flush=True)
for name in ["gene_expression", "census_income", "acs_income", "california_housing"]:
    src = get_source(name); Y, f = src.Y, src.f
    ok_logit = f.min() >= 0 and f.max() <= 1 and len(np.unique(f)) > 2
    for q in (0.25, 0.5, 0.75):
        if not src.q_valid(np.array([q]))[0]:
            continue
        t = src.truth_q(np.array([q]))[0]; psi = (Y <= t).astype(float)
        inc = np.corrcoef(Y, f)[0, 1] >= 0
        eta2_0 = cf_eta2(f, psi, np.random.default_rng(1), 5, dec=inc)  # P(Y<=t | f) decreases in f when corr > 0
        for tn, T in TRANS.items():
            if tn == "logit" and not ok_logit:
                continue
            g = T(f)
            b = (g <= t).astype(float)
            r2 = 0.0 if b.std() == 0 else np.corrcoef(psi, b)[0, 1] ** 2
            eta2 = max(eta2_0, r2)
            rows.append(dict(dataset=name, estimand="quantile", q=q, transform=tn, kappa=KAP, r2=r2, eta2=eta2, nonlinearity_index=(eta2 - r2) / (1 - r2),
                             floor_over_ppipp=np.sqrt((1 - KAP * eta2) / (1 - KAP * r2)), ppipp_over_classical=np.sqrt(1 - KAP * r2)))
    print(name, flush=True)
df = pd.DataFrame(rows)
df.to_csv(f"{RESULTS}/e12_scale.csv", index=False)
print(len(df), "rows")
print(df.pivot_table(index=["estimand", "dataset", "q"], columns="transform", values="floor_over_ppipp", dropna=False).round(3).to_string())
