"""Population (pool / large-synthetic-sample) quantities that enter the theory: for each setting the R^2 of Y on
span(phi) for each basis, i.e. rho^2 (K=1) and eta^2_K.  Not outcomes of interval experiments.
Usage: python -I code/population_quantities.py results/population.json"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import ppilib as P, samplers as S, run_grid as G
from sklearn.isotonic import IsotonicRegression
from sklearn.ensemble import HistGradientBoostingRegressor

def r2_ols(Y, B):
    A = np.column_stack([np.ones(len(Y)), B])
    coef, *_ = np.linalg.lstsq(A, Y, rcond=None)
    return 1 - np.mean((Y - A @ coef) ** 2) / Y.var()

def quantities(sampler, rng):
    if hasattr(sampler, "Y") and hasattr(sampler, "Z"):      # pool sampler
        Y, Z = sampler.Y, sampler.Z
    elif sampler.__class__.__name__ == "PlanktonSampler":
        Y, Z = sampler.YL, sampler.fL[:, None]
    else:                                                    # synthetic: large i.i.d. sample
        Y, ZL, ZU = sampler(rng, 400000, 10)
        Z = ZL
    out = {"var_Y": float(Y.var()), "M": int(len(Y))}
    f = Z[:, :1]
    out["rho2"] = float(r2_ols(Y, f))
    for df in (3, 5, 8):
        B, _ = P.spline_features(Z, Z[:10], df)
        out[f"sp{df}"] = float(r2_ols(Y, B))
    B, _ = P.bin_features(Z, Z[:10], 10); out["bin10"] = float(r2_ols(Y, B))
    h = len(Y) // 2; perm = rng.permutation(len(Y)); a, b = perm[:h], perm[h:]
    inc = bool(np.cov(Z[a, 0], Y[a])[0, 1] >= 0)
    iso = IsotonicRegression(increasing=inc, out_of_bounds="clip").fit(Z[a, 0], Y[a])
    out["iso_heldout"] = float(1 - np.mean((Y[b] - iso.predict(Z[b, 0])) ** 2) / Y[b].var())
    if Z.shape[1] > 1:
        out["linX"] = float(r2_ols(Y, Z))
        B, _ = P.spline_features(Z, Z[:10], 3, with_X=True); out["sp3X"] = float(r2_ols(Y, B))
        m = HistGradientBoostingRegressor(max_iter=200, random_state=0).fit(Z[a], Y[a])
        out["gbmX_heldout"] = float(1 - np.mean((Y[b] - m.predict(Z[b])) ** 2) / Y[b].var())
    return out

if __name__ == "__main__":
    res = {}
    rng = np.random.default_rng(0)
    seen = set()
    for g in ("real", "synth"):
        for setting, n, N in G.grids(g):
            key = "-".join(map(str, setting))
            if key in seen: continue
            seen.add(key)
            res[key] = quantities(S.make(setting), rng)
            print(key, {k: round(v, 4) for k, v in res[key].items() if k not in ("M", "var_Y")}, flush=True)
    os.makedirs(os.path.dirname(sys.argv[1]), exist_ok=True)
    json.dump(res, open(sys.argv[1], "w"), indent=1)
