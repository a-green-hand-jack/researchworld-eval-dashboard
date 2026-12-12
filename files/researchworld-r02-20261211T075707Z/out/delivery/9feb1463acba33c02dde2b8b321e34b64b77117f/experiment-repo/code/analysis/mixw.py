"""Addendum D1: slope of A[raw] = eff(lambda = 0) - eff(lambda = 1) (m_{1/2}, mass-matched) on the regime-mean realised boundary mass for
MIX with constant weight 0 / 0.5 / 1 and the main-run LN-hom, DIR, MIX (n_cal = 500), the blends of the component slopes and the pre-stated differences.
usage: python3 code/analysis/mixw.py results/mixw_cases.parquet results/   (the table is made by consolidate_d.py from the raw task files)
Estimator = analysis/contrasts.slopes (equal weights over the four b regimes, slope of the regime-mean A on the regime-mean b_real, percentile bootstrap
over replications within regime, 2000 draws). Blends use independent bootstraps of the components."""
import sys, os
import numpy as np, pandas as pd

NB = 2000
def wide(df):
    w = df.pivot_table(index=["origin", "source", "b_target", "seed"], columns="geom", values=["logeff_m0.5", "vol_fail_m0.5", "cov", "b_real"], aggfunc="first")
    w.columns = [f"{a}|{b}" for a, b in w.columns]
    w = w.reset_index()
    w["A"] = w["logeff_m0.5|0.0"] - w["logeff_m0.5|1.0"]
    w["ff"] = np.minimum(1.0, w["vol_fail_m0.5|0.0"] + w["vol_fail_m0.5|1.0"])
    w["b_real"] = w["b_real|0.0"]
    return w


def boot_slopes(regs, rng):
    """regs: list of (x_mean, d array); returns point estimate and NB bootstrap slopes."""
    x = np.array([r[0] for r in regs])
    slope = lambda ys: np.polyfit(x, ys, 1)[0]
    est = slope([np.nanmean(r[1]) for r in regs])
    bs = np.array([slope([np.nanmean(r[1][rng.integers(0, len(r[1]), len(r[1]))]) for r in regs]) for _ in range(NB)])
    return est, bs


def main(cases, out):
    W = wide(pd.read_parquet(cases))
    W["source"] = np.where(W.origin == "main", "main " + W.source, W.source)
    W.loc[W.source == "main MIX", "source"] = "main MIX (covariate-dependent w)"
    rng = np.random.default_rng(20261211)
    est, bs, rows, cells = {}, {}, [], []
    for src, g in W.groupby("source"):
        regs = []
        for bt, r in sorted(g.groupby("b_target")):
            ff = float(r.ff.mean())
            cells.append(dict(source=src, b_target=bt, n_rep=len(r), b_real_mean=r.b_real.mean(), A_mean=r.A.mean(), A_sd=r.A.std(),
                              A_se=r.A.std() / np.sqrt(len(r)), vol_fail_share_upper=ff, not_tested=bool(ff > 0.30),
                              cov_lam0=r["cov|0.0"].mean(), cov_lam1=r["cov|1.0"].mean(), cov_lam0_se=r["cov|0.0"].std() / np.sqrt(len(r)),
                              cov_lam1_se=r["cov|1.0"].std() / np.sqrt(len(r))))
            regs.append((r.b_real.mean(), r.A.values))
        assert len(regs) == 4, (src, len(regs))
        est[src], bs[src] = boot_slopes(regs, rng)
        lo, hi = np.percentile(bs[src], [2.5, 97.5])
        rows.append(dict(source=src, slope=est[src], lo=lo, hi=hi, n_regimes=4, n_rep_per_regime=len(regs[0][1])))
    S = pd.DataFrame(rows)
    S.to_csv(os.path.join(out, "mixw_slopes.csv"), index=False)
    C = pd.DataFrame(cells)
    C.to_csv(os.path.join(out, "mixw_cells.csv"), index=False)
    def blend(a, b):
        return 0.5 * (est[a] + est[b]), 0.5 * (bs[a] + bs[b])
    w0, w5, w1, mx = "MIX-w0", "MIX-w0.5", "MIX-w1", "main MIX (covariate-dependent w)"
    Ba = blend(w0, w1)
    Bb = blend("main LN-hom", "main DIR")
    items = []

    def diff(name, a, B, ref):
        pe = est[a] - B[0]
        db = bs[a] - B[1]
        lo, hi = np.percentile(db, [2.5, 97.5])
        bl, bh = np.percentile(B[1], [2.5, 97.5])
        a_lo, a_hi = np.percentile(bs[a], [2.5, 97.5])
        reading = "contains 0: slope is what the components give" if lo <= 0 <= hi else ("above 0: more than the components give" if lo > 0 else "below 0: less than the components give")
        items.append(dict(comparison=name, stat=a, reference=ref, slope=est[a], slope_lo=a_lo, slope_hi=a_hi, blend=B[0], blend_lo=bl, blend_hi=bh,
                          diff=pe, diff_lo=lo, diff_hi=hi, slope_inside_blend_interval=bool(bl <= est[a] <= bh), reading=reading))
    diff("d1 (primary)", w5, Ba, "B_a = 1/2 s(MIX-w0) + 1/2 s(MIX-w1)")
    diff("d1 (secondary reference)", w5, Bb, "B_b = 1/2 s(main LN-hom) + 1/2 s(main DIR)")
    diff("d2", mx, Ba, "B_a")
    diff("d2 (secondary reference)", mx, Bb, "B_b")
    pe = est[mx] - est[w5]; db = bs[mx] - bs[w5]; lo, hi = np.percentile(db, [2.5, 97.5])
    items.append(dict(comparison="d2' (covariate-dependent vs constant weight 1/2)", stat=mx, reference=w5, slope=est[mx], diff=pe, diff_lo=lo, diff_hi=hi,
                      reading="contains 0" if lo <= 0 <= hi else ("above 0" if lo > 0 else "below 0")))
    for name, a, b in (("validation: MIX-w1 vs main DIR", w1, "main DIR"), ("validation: MIX-w0 vs main LN-hom (not the same law: different seed structure; descriptive)", w0, "main LN-hom")):
        pe = est[a] - est[b]; db = bs[a] - bs[b]; lo, hi = np.percentile(db, [2.5, 97.5])
        items.append(dict(comparison=name, stat=a, reference=b, slope=est[a], diff=pe, diff_lo=lo, diff_hi=hi, reading="contains 0" if lo <= 0 <= hi else "excludes 0"))
    D = pd.DataFrame(items)
    D.to_csv(os.path.join(out, "mixw_blend.csv"), index=False)
    pd.set_option("display.width", 250, "display.max_columns", 30)
    print(S.round(3).to_string())
    print(C.round(3).to_string())
    print(D.round(3).to_string())


if __name__ == "__main__":
    main(*sys.argv[1:3])
