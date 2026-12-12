"""Summaries of the synthetic cells: marginal coverage vs the Beta/Beta-binomial law, per-slice conditional gaps with CIs across
replicates, worst-slice gap net of its permutation null, and comparison with the pre-registered P2 predictions.
usage: python code/analysis/synth_summary.py [cell ...]  -> results/summary_{cov,slice,gap}.csv"""
import sys, os, json, glob
import numpy as np, pandas as pd
from scipy.stats import betabinom, t as tdist
P2 = {"split-L2": "L2", "split-TV": "TV", "split-Hel": "Hel", "split-KL": "KL", "split-Ait": "Ait"}
def ci(x):
    x = np.asarray(x, float); n = len(x); m = x.mean(); se = x.std(ddof=1) / np.sqrt(n) if n > 1 else np.nan
    h = tdist.ppf(0.975, n - 1) * se if n > 1 else np.nan
    return m, se, m - h, m + h
def guarantee_law(method, n_cal, n_fit, alpha, m, ngroups=3, B=200000, seed=7):
    """Expected coverage and 95% band of C/m under the exchangeability guarantee of this method.
    plain split: V ~ Beta(k, n+1-k) with n the number of calibration scores (n_cal; n_cal+n_fit for the '+fit' control);
    Mondrian with ngroups groups of probability 1/ngroups each: group sizes n_g ~ Multinomial(n, 1/ngroups), per-group V_g ~ Beta(k_g, n_g+1-k_g)
    (k_g > n_g => threshold inf => V_g = 1), coverage = mean_g V_g, then C | V ~ Binomial(m, V)."""
    rng = np.random.default_rng(seed)
    if method.startswith("mond-"):
        ng = rng.multinomial(n_cal, [1 / ngroups] * ngroups, size=B); V = np.zeros(B)
        for g in range(ngroups):
            n = ng[:, g]; k = np.ceil((n + 1) * (1 - alpha)).astype(int); ok = k <= n
            Vg = np.where(ok, rng.beta(np.where(ok, k, 1), np.where(ok, n + 1 - k, 1)), 1.0); V += Vg / ngroups
        C = rng.binomial(m, np.clip(V, 0, 1)) / m
        return float(V.mean()), float(np.quantile(C, 0.025)), float(np.quantile(C, 0.975))
    n = n_cal + (n_fit if method.endswith("+fit") else 0); k = int(np.ceil((n + 1) * (1 - alpha)))
    return k / (n + 1), betabinom.ppf(0.025, m, k, n + 1 - k) / m, betabinom.ppf(0.975, m, k, n + 1 - k) / m

def mondrian_G_reference(n_cal, alpha, m, ngroups=3, B=20000, seed=11):
    """Mean of the worst-group |gap| (group coverage minus overall coverage of the same test set) of a Mondrian method that is exactly valid within each group:
    group sizes n_g ~ Multinomial(n_cal, 1/ngroups), group coverage V_g ~ Beta(k_g, n_g+1-k_g) (1 if k_g > n_g), test points per group m/ngroups, C_g | V_g ~ Binomial(m/ngroups, V_g).
    This is the reference for the worst-slice gap of a Mondrian method on its own groups: the permutation null contains only test-sampling noise, not the calibration noise of each group's threshold."""
    rng = np.random.default_rng(seed); mg = m // ngroups
    ng = rng.multinomial(n_cal, [1 / ngroups] * ngroups, size=B); k = np.ceil((ng + 1) * (1 - alpha)).astype(int); ok = k <= ng
    V = np.where(ok, rng.beta(np.where(ok, k, 1), np.where(ok, ng + 1 - k, 1)), 1.0)
    cg = rng.binomial(mg, np.clip(V, 0, 1)) / mg
    return float(np.abs(cg - cg.mean(1, keepdims=True)).max(1).mean())

def main(cells):
    cov_rows, sl_rows, gap_rows = [], [], []
    for c in cells:
        cfg = json.load(open(f"results/synth/{c}_cfg.json"))["cfg"]
        cov = pd.read_parquet(f"results/synth/{c}_cov.parquet"); sl = pd.read_parquet(f"results/synth/{c}_slice.parquet"); gp = pd.read_parquet(f"results/synth/{c}_gap.parquet")
        n, a, m = cfg["n_cal"], cfg["alpha"], cfg["n_test"]; k = int(np.ceil((n + 1) * (1 - a)))
        lo, hi = betabinom.ppf(0.025, m, k, n + 1 - k) / m, betabinom.ppf(0.975, m, k, n + 1 - k) / m
        sl = sl.merge(cov[["rep", "method", "cov"]], on=["rep", "method"]); sl["gap"] = sl.cov_s - sl["cov"]
        nrep = sl.rep.nunique(); sl = sl[sl.n_s > 0]   # empty slices (rare argmax classes at D=20) carry no coverage; the per-replicate files store cov_s=0 for them
        for meth, d in cov.groupby("method"):
            mu, se, l, h = ci(d["cov"]); k_, lo, hi = guarantee_law(meth, n, cfg["n_fit"], a, m)
            cov_rows.append(dict(cell=c, method=meth, reps=len(d), cov_mean=mu, cov_se=se, cov_lo=l, cov_hi=h, cov_sd=d["cov"].std(ddof=1),
                                 expected_guarantee=k_, nominal=1 - a, bb_band_lo=lo, bb_band_hi=hi,
                                 frac_outside_bb_band=float(((d["cov"] < lo) | (d["cov"] > hi)).mean()), conformal=bool(d.conformal.iloc[0])))
        pred = None
        pf = f"code/theory/p2_predictions/{c}.csv"
        if os.path.exists(pf): pred = pd.read_csv(pf)
        for (meth, sch, j), d in sl.groupby(["method", "scheme", "slice"]):
            mu, se, l, h = ci(d["gap"]); row = dict(cell=c, method=meth, scheme=sch, slice=j, gap_mean=mu, gap_se=se, gap_lo=l, gap_hi=h,
                                                    cov_s_mean=d.cov_s.mean(), n_s=d.n_s.mean(), reps_nonempty=len(d), reps=nrep, min_mean=d.min_mean.mean(), ent_mean=d.ent_mean.mean())
            if pred is not None and meth in P2:
                q = pred[(pred.score == P2[meth]) & (pred.scheme == sch) & (pred.slice == j)]
                if len(q): row["gap_pred"] = float(q.gap_pred.iloc[0]); row["cov_pred"] = float(q.cov_pred.iloc[0])
            sl_rows.append(row)
        gp["net"] = gp.G - gp.G_null_mean; gp["above_q95"] = gp.G > gp.G_null_q95
        for (meth, sch), d in gp.groupby(["method", "scheme"]):
            mu, se, l, h = ci(d["net"])
            r = dict(cell=c, method=meth, scheme=sch, G_mean=d.G.mean(), null_mean=d.G_null_mean.mean(), net_mean=mu, net_se=se, net_lo=l, net_hi=h, frac_above_null_q95=d.above_q95.mean())
            if meth.startswith("mond-") and meth.split("-")[1] == sch and sch in ("S1", "S2"):   # own groups: add the exactly-valid-Mondrian reference
                r["G_valid_mondrian_ref"] = mondrian_G_reference(n, a, m); r["net_vs_valid_ref"] = d.G.mean() - r["G_valid_mondrian_ref"]
            gap_rows.append(r)
    pd.DataFrame(cov_rows).to_csv("results/summary_cov.csv", index=False); pd.DataFrame(sl_rows).to_csv("results/summary_slice.csv", index=False)
    pd.DataFrame(gap_rows).to_csv("results/summary_gap.csv", index=False)
if __name__ == "__main__":
    cells = sys.argv[1:] or sorted({os.path.basename(f)[:-len("_cfg.json")] for f in glob.glob("results/synth/*_cfg.json")})
    main(cells)
