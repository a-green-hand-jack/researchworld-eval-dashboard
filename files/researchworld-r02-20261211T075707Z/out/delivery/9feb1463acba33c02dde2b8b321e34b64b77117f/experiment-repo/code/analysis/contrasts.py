"""H2/H3 (C2, C3): paired contrasts of log-efficiency between scores, per regime, with three-way verdicts, the
interaction slope of A on boundary mass, and measure reversals (DESIGN.md section 1).

Contrasts (paired within replication; same data, predictor, calibration set):
  A  = eff(lam=0) - eff(lam=1),  B = eff(lam=1/2) - eff(lam=1)        for scale in {raw, learned_scale, oracle_scale}
  S  = eff(learned_scale, lam=1/2) - eff(raw, lam=1/2)   (equal n_cal)  and  S2 with raw_equal_total_n
eff = log_eff_massmatched (primary); the same on log_volume ('logvol') and log_eff_nominal as secondary.
Margin: delta_dim = 0.025 on log-volume/(K-1)  (= 0.05 at K=3); sensitivity delta_dim in {0.01, 0.04}.
Verdict: 'equivalent' if the 90% CI lies in (-delta, delta); else 'different' if the 95% CI excludes 0; else 'inconclusive'.
usage: python3 analysis/contrasts.py results/tidy/volume.parquet results/"""
import sys, os
import numpy as np, pandas as pd
from scipy import stats

DELTA_DIM = 0.025
FAM = {0.0: "alpha_power_lam0", 0.25: "alpha_power_lam0.25", 0.5: "alpha_power_lam0.5", 0.75: "alpha_power_lam0.75",
       1.0: "alpha_power_lam1", "hell": "hellinger_sphere"}
MEAS = ["aitchison_lam0", "lam_half", "euclid_lam1"]
VALUE = {"eff": "log_eff_massmatched", "eff_nom": "log_eff_nominal", "logvol": "log_volume"}


def verdict(d, delta, level=0.95):
    d = np.asarray(d, float); d = d[np.isfinite(d)]
    n = len(d)
    if n < 5:
        return dict(n=n, mean=np.nan, lo=np.nan, hi=np.nan, verdict="undefined")
    m, se = d.mean(), d.std(ddof=1) / np.sqrt(n)
    t95, t90 = stats.t.ppf(0.975, n - 1), stats.t.ppf(0.95, n - 1)
    lo, hi = m - t95 * se, m + t95 * se
    if m - t90 * se > -delta and m + t90 * se < delta: v = "equivalent"
    elif lo > 0 or hi < 0: v = "different"
    else: v = "inconclusive"
    return dict(n=n, mean=m, lo=lo, hi=hi, halfwidth=t95 * se, verdict=v, beyond_delta=bool(lo > delta or hi < -delta))


def wide(vol, value):
    """one row per (regime, rep, measure) with one column per score key."""
    v = vol.copy()
    v["key"] = v.score_family + "|" + v.score_scale + "|" + v.calibration
    w = v.pivot_table(index=["generator", "regime", "K", "n_cal", "b_target", "rep", "b_real", "reference_measure"],
                      columns="key", values=value, aggfunc="first")
    return w


def contrast_defs():
    D = {}
    for sc in ("raw", "learned_scale", "oracle_scale"):
        k = lambda lam: f"{FAM[lam]}|{sc}|split"
        D[f"A[{sc}]"] = (k(0.0), k(1.0))
        D[f"B[{sc}]"] = (k(0.5), k(1.0))
        D[f"A_half[{sc}]"] = (k(0.0), k(0.5))
    D["S[lam0.5]"] = (f"{FAM[0.5]}|learned_scale|split", f"{FAM[0.5]}|raw|split")
    D["S2[lam0.5; equal total n]"] = (f"{FAM[0.5]}|learned_scale|split", f"{FAM[0.5]}|raw_equal_total_n|split")
    D["S[lam1]"] = (f"{FAM[1.0]}|learned_scale|split", f"{FAM[1.0]}|raw|split")
    D["Mond-raw[lam1]"] = (f"{FAM[1.0]}|raw|mondrian_entropy_terciles", f"{FAM[1.0]}|raw|split")
    return D


def main(volpath, outdir):
    vol = pd.read_parquet(volpath)
    rows = []
    wf = wide(vol, "vol_fail_fraction")   # share of the 50 x per replication whose volume failed ESS >= 100 / rel. SE <= 0.05
    for vname, col in VALUE.items():
        w = wide(vol, col)
        for cname, (a, b) in contrast_defs().items():
            if a not in w or b not in w: continue
            dd = pd.concat([(w[a] - w[b]).rename("d"), np.minimum(1.0, wf[a] + wf[b]).rename("ff")], axis=1).reset_index()
            for keys, g in dd.groupby(["generator", "regime", "K", "n_cal", "reference_measure"]):
                K = keys[2]
                ff = float(g.ff.mean())   # upper bound on the share of x where either volume of the contrast failed
                for dm in (0.01, 0.025, 0.04):
                    r = verdict(g.d.values, dm * (K - 1))
                    r["verdict_raw"] = r["verdict"]
                    if ff > 0.30 and r["verdict"] != "undefined":
                        r["verdict"] = "not tested"   # DESIGN.md section 0: more than 30% of the volumes of the cell failed the ESS / SE rule
                    rows.append(dict(value=vname, contrast=cname, generator=keys[0], regime=keys[1], K=K, n_cal=keys[3],
                                     reference_measure=keys[4], b_real_mean=g.b_real.mean(), vol_fail_frac_upper=ff,
                                     delta_dim=dm, delta=dm * (K - 1), **r))
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(outdir, "contrasts_regime.csv"), index=False)
    # reversals across measures (primary value, delta_dim = 0.025)
    p = out[(out.value == "eff") & (out.delta_dim == 0.025)]
    rev = []
    for k, g in p.groupby(["contrast", "regime", "n_cal"]):
        s = {r.reference_measure: (np.sign(r["mean"]) if r.verdict == "different" else 0) for _, r in g.iterrows() if r.verdict not in ("undefined", "not tested")}
        defined = len(s) >= 2
        rev.append(dict(contrast=k[0], regime=k[1], n_cal=k[2], n_measures=len(s), signs=str(s),
                        reversal=bool(defined and (1 in s.values()) and (-1 in s.values()))))
    pd.DataFrame(rev).to_csv(os.path.join(outdir, "reversals.csv"), index=False)
    return out


def slopes(volpath, outdir, nboot=2000, seed=0):
    """interaction: slope of contrast A (and B) on the regime-mean realised boundary mass, weights equal across the 4 regimes of a
    generator, bootstrap over replications within regime."""
    vol = pd.read_parquet(volpath)
    rng = np.random.default_rng(seed)
    rows = []
    w = wide(vol, VALUE["eff"]).reset_index()
    for cname, (a, b) in contrast_defs().items():
        if not cname.startswith(("A[", "B[")) or a not in w or b not in w: continue
        w["d"] = w[a] - w[b]
        for (gen, n_cal, meas), g in w.groupby(["generator", "n_cal", "reference_measure"]):
            regs = [x for _, x in g.groupby("b_target")]
            if len(regs) < 3: continue
            def slope(sample):
                x = np.array([r.b_real.mean() for r in sample]); y = np.array([np.nanmean(r.d) for r in sample])
                return np.polyfit(x, y, 1)[0]
            est = slope(regs)
            bs = [slope([r.iloc[rng.integers(0, len(r), len(r))] for r in regs]) for _ in range(nboot)]
            lo, hi = np.quantile(bs, [0.025, 0.975])
            ext = [np.nanmean(regs[-1].d) - np.nanmean(regs[0].d)]
            rows.append(dict(contrast=cname, generator=gen, n_cal=n_cal, reference_measure=meas, slope=est, lo=lo, hi=hi,
                             excludes_0=bool(lo > 0 or hi < 0), extreme_regime_difference=ext[0], n_regimes=len(regs)))
    pd.DataFrame(rows).to_csv(os.path.join(outdir, "interaction_h2.csv"), index=False)


if __name__ == "__main__":
    os.makedirs(sys.argv[2], exist_ok=True)
    o = main(sys.argv[1], sys.argv[2])
    slopes(sys.argv[1], sys.argv[2])
    print(o[(o.value == "eff") & (o.delta_dim == 0.025)].groupby(["contrast", "reference_measure"]).verdict.value_counts().unstack().fillna(0).astype(int).to_string())
