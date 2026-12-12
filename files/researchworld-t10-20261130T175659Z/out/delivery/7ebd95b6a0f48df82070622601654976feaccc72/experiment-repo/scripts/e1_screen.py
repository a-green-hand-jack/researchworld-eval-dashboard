"""E1: headroom screen (label-side only; no coverage or width experiment is used).

For each dataset (pool = population) and information set S in {f, (f,X)}:
  MSE_lin  = E (Y - a* - lam* f)^2           (best linear in f, = what PPI++ can reach)
  MSE_cal  = E (Y - m_hat(S))^2  (K-fold out-of-fold), m_hat isotonic (f) / boosted trees (f,X)
  EVar     ~= MSE_cal ,  D = MSE_lin - MSE_cal  (= E(m - l*)^2 up to estimation noise; lower bound)
Predicted asymptotic variances at (n,N):
  V_PPI++ = EVar/n + Var(m)/(n+N) + D*N/(n(n+N))     V_eff = EVar/n + Var(m)/(n+N)   V_cls = Var(Y)/n
Reports sqrt(V_eff/V_PPI++) (width ratio ceiling), at several (n,N), and N->inf.
CI: bootstrap over pool rows of the paired out-of-fold losses (OOF predictions held fixed).
Writes results/e1_screen.csv
"""
import os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.isotonic import IsotonicRegression
from pwci.data import DATASETS, load

K = 10
B = 300
SEED = 20261201
GRID = [(100, 100), (100, 1000), (1000, 1000), (1000, 10000)]


def oof(fit_predict, n, rng):
    fold = rng.permutation(n) % K
    out = np.empty(n)
    for k in range(K):
        tr, te = fold != k, fold == k
        out[te] = fit_predict(tr, te)
    return out


def lin_fit(f, Y):
    A = np.column_stack([np.ones_like(f), f])
    beta = np.linalg.lstsq(A, Y, rcond=None)[0]
    return A @ beta


def run(name, rng):
    Y, f, X = load(name)
    M = len(Y)
    out = []
    sets = [("f", None), ("f:gbm", None)] if len(np.unique(f)) > 2 else [("f", None)]
    if X is not None:
        sets.append(("f+X", X))
    lin = lin_fit(f, Y)  # in-pool 2-parameter fit: optimism negligible except forest (M=1596): use OOF too
    lin_oof = oof(lambda tr, te: np.polyval(np.polyfit(f[tr], Y[tr], 1), f[te]), M, rng)
    for sname, Xs in sets:
        if sname == "f":
            if len(np.unique(f)) == 2:
                # binary score: E[Y|f] is affine in f, linear is exact
                mhat = None
                cal_oof = lin_oof.copy()
                cal_name = "affine(binary f)"
            else:
                def fp(tr, te):
                    return IsotonicRegression(out_of_bounds="clip").fit(f[tr], Y[tr]).predict(f[te])
                cal_oof = oof(fp, M, rng)
                cal_name = "isotonic"
        elif sname == "f:gbm":
            Z = f[:, None]
            def fp(tr, te):
                return HistGradientBoostingRegressor(max_iter=200, learning_rate=0.1, max_leaf_nodes=31, random_state=0).fit(Z[tr], Y[tr]).predict(Z[te])
            cal_oof = oof(fp, M, rng)
            cal_name = "GBM(f), unconstrained"
        else:
            Z = np.column_stack([f, Xs])
            def fp(tr, te):
                return HistGradientBoostingRegressor(max_iter=200, learning_rate=0.1, max_leaf_nodes=31, random_state=0).fit(Z[tr], Y[tr]).predict(Z[te])
            cal_oof = oof(fp, M, rng)
            cal_name = "GBM(f,X)"
        l_lin = (Y - lin_oof) ** 2
        l_cal = (Y - cal_oof) ** 2
        diff = l_lin - l_cal
        def stats_from(ix):
            ll, lc, y = (l_lin[ix], l_cal[ix], Y[ix]) if ix is not None else (l_lin, l_cal, Y)
            return ll.mean(), lc.mean(), y.var()
        # bootstrap via sampling indices in blocks to bound memory
        boots = []
        for b in range(B):
            ix = rng.integers(0, M, size=M)
            boots.append(stats_from(ix))
        boots = np.array(boots)
        def ratio(mse_lin, mse_cal, vary, n, N):
            ev = mse_cal
            D = max(mse_lin - mse_cal, 0.0)
            vm = max(vary - ev, 0.0)
            if N is None:
                return np.sqrt(ev / (ev + D))
            vp = ev / n + vm / (n + N) + D * N / (n * (n + N))
            ve = ev / n + vm / (n + N)
            return np.sqrt(ve / vp)
        base = stats_from(None)
        row = dict(dataset=name, info=sname, calibrator=cal_name, M=M, var_Y=base[2], mse_lin=base[0], mse_cal=base[1],
                   D=base[0] - base[1], D_rel=(base[0] - base[1]) / base[1],
                   D_rel_lo=np.quantile((boots[:, 0] - boots[:, 1]) / boots[:, 1], 0.025),
                   D_rel_hi=np.quantile((boots[:, 0] - boots[:, 1]) / boots[:, 1], 0.975),
                   frac_var_explained_lin=1 - base[0] / base[2], frac_var_explained_cal=1 - base[1] / base[2])
        for (n, N) in GRID + [(None, None)]:
            key = "ratio_inf" if n is None else f"ratio_n{n}_N{N}"
            val = ratio(*base[:3], n, N if n else None) if n else ratio(*base[:3], 1, None)
            bs = np.array([ratio(*bb, n or 1, N if n else None) for bb in boots])
            row[key] = val
            row[key + "_lo"] = np.quantile(bs, 0.025)
            row[key + "_hi"] = np.quantile(bs, 0.975)
        out.append(row)
    return out


rows = []
rng = np.random.default_rng(SEED)
for name in DATASETS:
    rows += run(name, rng)
    print(name, "done", flush=True)
df = pd.DataFrame(rows)
df.to_csv("results/e1_screen.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
print(df[["dataset", "info", "calibrator", "frac_var_explained_lin", "frac_var_explained_cal", "D_rel", "D_rel_lo", "D_rel_hi", "ratio_n100_N1000", "ratio_n1000_N10000", "ratio_inf"]].round(4).to_string())
