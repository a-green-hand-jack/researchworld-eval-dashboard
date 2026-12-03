"""C2 re-test with the budget grid's quantisation handled (review must 6).
For each (dataset, model, mseed, instance, k) of one estimator, B*(x) is interval-censored: it lies in (B_{j-1}, B_j] where B_j is the first grid budget from
which the instance-level r_k >= 0.9 at every larger grid budget (left-censored when that is the smallest budget, right-censored beyond the largest).
Tobit regression  log B* = a + b * x + e,  e ~ N(0, s^2), interval likelihood; the 1/gap^2 law is b = 1.
  x1 = log(1 / gap_rel^2)                 (gap relative to max|phi*|; no variance information)
  x2 = log(B0 / z0^2), z0 = oracle z at the reference budget B0 (smallest grid budget >= 100 rows; z0^2 = B0 gap^2 / sigma^2 absorbs the instance's own
       sigma), so b = 1 is the law B* = c sigma^2 / gap^2 with the instance-specific sigma (oracle) rather than only the gap.
95 % CI: cluster bootstrap over (mseed, instance), 200 resamples.  python src/c2_censored.py -> results/tables/c2_tobit.csv
Also the root assumption: exponent a in sd_eff(B) = gap / z_true(B) ~ B^a per instance (law needs a = -1/2) -> results/tables/c2_sd_exponent.csv"""
import os, sys
import numpy as np, pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm
T = os.path.join(os.path.dirname(__file__), "..", "results", "tables")
THR = 0.9

def nll(p, x, lo, hi):
    a, b, ls = p; s = np.exp(ls); mu = a + b * x
    cdf_hi = np.where(np.isfinite(hi), norm.cdf((hi - mu) / s), 1.0); cdf_lo = np.where(np.isfinite(lo), norm.cdf((lo - mu) / s), 0.0)
    return -np.log(np.maximum(cdf_hi - cdf_lo, 1e-300)).sum()

def tobit(x, lo, hi):
    x = np.asarray(x, float); m = np.isfinite(x)
    x, lo, hi = x[m], lo[m], hi[m]
    mid = np.where(np.isfinite(lo) & np.isfinite(hi), (lo + hi) / 2, np.where(np.isfinite(lo), lo + 1, hi - 1))
    b0 = np.polyfit(x, mid, 1) if x.std() > 0 else [0.0, mid.mean()]
    best = None
    for st in ([b0[1], b0[0], 0.0], [b0[1], 0.0, 0.5]):
        r = minimize(nll, st, args=(x, lo, hi), method="Nelder-Mead", options=dict(maxiter=4000, xatol=1e-6, fatol=1e-9))
        if best is None or r.fun < best.fun: best = r
    return best.x

def main():
    m = pd.read_csv(f"{T}/instance_metrics.csv"); m = m[(m.ref_method != "unbiased_ref") & m.tag.isin(["v1", "main", "v1p"]) & m.explainer.isin(["kernel", "permutation"])]
    rows, sdrows = [], []
    for (ds, mo, ex, k), g in m.groupby(["dataset", "model", "explainer", "k"]):
        bud = np.sort(g.budget.unique())
        if len(bud) < 4: continue                      # d-curve cells have 2 budgets: no information on B*
        B0 = bud[bud >= 100][0]
        recs = []
        for (ms, inst), h in g.groupby(["mseed", "inst"]):
            h = h.sort_values("budget")
            if len(h) != len(bud): continue
            ok = (h.r_k.values >= THR); j = None
            for q in range(len(bud)):
                if ok[q:].all(): j = q; break
            if j is None: lo, hi = np.log(bud[-1]), np.inf
            else: lo = -np.inf if j == 0 else np.log(bud[j - 1]); hi = np.log(bud[j])
            z0 = h[h.budget == B0].z_true.values[0]; gr = h.gap_rel.values[0]
            recs.append(dict(cl=ms * 100000 + inst, lo=lo, hi=hi, x1=np.log(1 / gr ** 2) if gr > 0 else np.nan,
                             x2=np.log(B0 / z0 ** 2) if np.isfinite(z0) and z0 > 0 else np.nan))
            zt = h.z_true.values; gp = h.gap.values[0]
            if (zt > 0).all() and np.isfinite(zt).all() and gp > 0:           # sd_eff(B) = gap / z
                sd = gp / zt; sl = np.polyfit(np.log(h.budget.values), np.log(sd), 1)[0]; sdrows.append(dict(dataset=ds, model=mo, explainer=ex, k=k, cl=ms * 100000 + inst, slope=sl))
        R = pd.DataFrame(recs)
        if len(R) < 30: continue
        rng = np.random.RandomState(0); cls = R.cl.unique(); idx = {c: np.where(R.cl.values == c)[0] for c in cls}
        for xn in ("x1", "x2"):
            ok = np.isfinite(R[xn].values)
            if ok.sum() < 30 or R[xn][ok].std() == 0: continue
            lo, hi, x = R.lo.values[ok], R.hi.values[ok], R[xn].values[ok]
            if not np.isfinite(lo[0:0]).all(): pass
            a, b, ls = tobit(x, lo, hi)
            bs = []
            for _ in range(200):
                ii = np.concatenate([idx[c] for c in rng.choice(cls, len(cls))]); ii = ii[ok[ii]]
                try: bs.append(tobit(R[xn].values[ii], R.lo.values[ii], R.hi.values[ii])[1])
                except Exception: pass
            rows.append(dict(dataset=ds, model=mo, explainer=ex, k=k, x=xn, n=int(ok.sum()), n_grid=len(bud), frac_left_cens=float((R.lo[ok] == -np.inf).mean()),
                             frac_right_cens=float((R.hi[ok] == np.inf).mean()), slope=b, lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5), sigma_logB=np.exp(ls)))
    out = pd.DataFrame(rows); out.to_csv(f"{T}/c2_tobit.csv", index=False)
    S = pd.DataFrame(sdrows); sd = S.groupby(["dataset", "model", "explainer", "k"]).slope.agg(["mean", "median", "count"]).reset_index(); sd.to_csv(f"{T}/c2_sd_exponent.csv", index=False)
    pd.set_option("display.width", 220); pd.set_option("display.max_rows", 300)
    print(out.round(3).to_string()); print(sd.round(3).to_string())

if __name__ == "__main__":
    main()
