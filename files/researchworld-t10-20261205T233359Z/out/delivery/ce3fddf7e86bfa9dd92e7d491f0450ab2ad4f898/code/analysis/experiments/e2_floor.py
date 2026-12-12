"""E2: PPI++ vs the semiparametric floor for the mean on the 9 supplied sets (pool functionals, no repeated sampling).
Per set: r2 = corr(Y,f)^2; eta2 = correlation ratio of Y on f = max of cross-fitted isotonic (monotone, sign by corr) and cross-fitted
50-equal-count-bin regression on the whole pool (floor control g*(f)=E[Y|f]); both are lower-biased estimates of the true eta2.
Bootstrap over the pool (joint resample of r2, eta2) gives the CI of the pool functional.
Width ratios use kappa = N/(n+N):  floor/PPI++ = sqrt((1-kappa*eta2)/(1-kappa*r2)),  PPI++/classical = sqrt(1-kappa*r2),
PPI(lambda=1)/PPI++ from Var(Y-f)/n + Var(f)/N.     -> results/e2_floor.csv (wide, one row per set), results/floor_mean_pool.csv (long: set x kappa)"""
import os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from calppi.paths import RESULTS
from calppi.data import pool, PPI_SETS
from sklearn.isotonic import IsotonicRegression

KAPPAS = {"1": 1.0, "n=200,N=2000": 2000 / 2200, "n=1000,N=10000": 10000 / 11000, "n=1000,N=1000": 0.5, "n=1000,N=250": 0.2}


def cf_eta2(f, Y, K, rng, grp=None):
    """returns (eta2_iso, eta2_bin) from the same folds; grp = original row index of each (bootstrapped) row so that duplicates share a fold"""
    n = len(Y); M0 = n if grp is None else grp.max() + 1
    fold = (rng.permutation(M0) % K)[np.arange(n) if grp is None else grp]
    inc = np.corrcoef(f, Y)[0, 1] >= 0
    p_iso = np.empty(n); p_bin = np.empty(n)
    e = np.unique(np.quantile(f, np.linspace(0, 1, 51)[1:-1])); b = np.searchsorted(e, f, side="right"); nb = b.max() + 1
    for k in range(K):
        tr, te = fold != k, fold == k
        p_iso[te] = IsotonicRegression(increasing=inc, out_of_bounds="clip").fit(f[tr], Y[tr]).predict(f[te])
        s = np.bincount(b[tr], Y[tr], nb); c = np.bincount(b[tr], minlength=nb)
        m = np.where(c > 0, s / np.maximum(c, 1), Y[tr].mean()); p_bin[te] = m[b[te]]
    v = Y.var()
    return 1 - np.mean((Y - p_iso) ** 2) / v, 1 - np.mean((Y - p_bin) ** 2) / v


def stats_of(f, Y, kb, rng, grp=None):
    r2 = np.corrcoef(Y, f)[0, 1] ** 2
    ei, eb = cf_eta2(f, Y, kb, rng, grp)
    return r2, ei, eb, max(ei, eb, r2)


def var_ppi_rel(f, Y, kappa):
    """Var of PPI(lambda=1) relative to classical Var(Y)/n, with N/n = kappa/(1-kappa)"""
    nN = (1 - kappa) / kappa
    return (np.var(Y - f) + nN * np.var(f)) / np.var(Y)


import pickle, os
rows, long = [], []
os.makedirs(os.path.join(RESULTS, "e2_parts"), exist_ok=True)
sets = sys.argv[1:] or PPI_SETS   # one process per set may be started in parallel; with no argument all sets are run and merged
for nm in sets:
    rng = np.random.default_rng(PPI_SETS.index(nm))
    Y, f = pool(nm)
    M = len(Y)
    kb = 20 if M < 3000 else 10 if M < 100000 else 5
    pt = stats_of(f, Y, kb, rng)
    nboot = 200 if M < 100000 else 40
    bs = []
    for b in range(nboot):
        i = rng.integers(0, M, M)
        bs.append(stats_of(f[i], Y[i], kb, rng, i))
    bs = np.array(bs)
    r2, ei, eb, eta = pt
    rows.append(dict(dataset=nm, pool=M, n_unique_Y=len(np.unique(Y)), r2=r2, r2_lo=np.quantile(bs[:, 0], .025), r2_hi=np.quantile(bs[:, 0], .975),
                     eta2_iso=ei, eta2_iso_lo=np.quantile(bs[:, 1], .025), eta2_iso_hi=np.quantile(bs[:, 1], .975),
                     eta2_bin=eb, eta2_bin_lo=np.quantile(bs[:, 2], .025), eta2_bin_hi=np.quantile(bs[:, 2], .975), eta2_best=eta))
    for kn, kap in KAPPAS.items():
        rat = lambda r2_, e_: np.sqrt((1 - kap * max(e_, r2_)) / (1 - kap * r2_))
        pr = rat(r2, eta); pb = np.array([rat(x[0], x[3]) for x in bs])
        pc = np.sqrt(1 - kap * r2)
        long.append(dict(dataset=nm, real_or_synthetic="real", estimand="mean", q_or_t=np.nan, setting=kn, kappa=kap, pool=M,
                         r2=r2, eta2=eta, nonlinearity_index=(eta - r2) / (1 - r2),
                         ratio_total=pr, ratio_lo=np.quantile(pb, .025), ratio_hi=np.quantile(pb, .975),
                         ppipp_over_classical=pc, var_ppi_rel=var_ppi_rel(f, Y, kap), var_ppipp_rel=1 - kap * r2, var_floor_rel=1 - kap * eta,
                         calib_part=1 - kap * r2 - (1 - kap * eta)))
    print(rows[-1]["dataset"], round(r2, 4), round(eta, 4), flush=True)
    pickle.dump((rows[-1], [l for l in long if l["dataset"] == nm]), open(os.path.join(RESULTS, f"e2_parts/{nm}.pkl"), "wb"))
if sys.argv[1:]:
    sys.exit()
rows, long = [], []
for nm in PPI_SETS:
    r_, l_ = pickle.load(open(os.path.join(RESULTS, f"e2_parts/{nm}.pkl"), "rb")); rows.append(r_); long += l_
df = pd.DataFrame(rows)
for kn, kap in [("inf", 1.0), ("n1000_N10000", 10000 / 11000), ("n1000_N1000", .5), ("n5000_N1000", 1000 / 6000), ("n100_N10000", 10000 / 10100)]:
    df[f"ratio_floor_ppi_{kn}"] = np.sqrt((1 - kap * df.eta2_best) / (1 - kap * df.r2))
    df[f"ratio_ppi_classical_{kn}"] = np.sqrt(1 - kap * df.r2)
df.to_csv(os.path.join(RESULTS, "e2_floor.csv"), index=False)
pd.DataFrame(long).to_csv(os.path.join(RESULTS, "floor_mean_pool.csv"), index=False)
print(df.filter(regex="dataset|^r2$|eta2_best|ratio_floor").round(4).to_string())
