"""C5b (DESIGN.md addendum C): sensitivity of contrast A (lambda = 0 vs lambda = 1, raw, m_{1/2}) to the zero floor delta_z of the lambda = 0 score.
usage: python3 code/analysis/c5_deltaz.py results/tidy_c5 results/tidy results/
Inputs: tidy files of run_c5.py (delta_z in {1e-6, 1e-4, 1e-2}, replications 0-99 of 8 main cells, plus delta_z = 1e-3 for replications 0-9 as a code validation)
and the main run (delta_z = 1e-3, same seeds). Validation (must hold before anything is reported): the delta_z = 1e-3 rerun equals the main run in
every score and metric, and for delta_z != 1e-3 every score with lambda != 0 equals the main run.
Output: results/c5_deltaz.csv (one row per cell x delta_z x contrast)."""
import sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from contrasts import verdict, FAM

DELTA = 0.05
KEY = ["generator", "b_target", "n_cal", "rep", "score_family", "score_scale", "calibration", "reference_measure"]


def main(tc5, tmain, out):
    v5 = pd.read_parquet(os.path.join(tc5, "volume.parquet")); c5 = pd.read_parquet(os.path.join(tc5, "cases.parquet"))
    vm = pd.read_parquet(os.path.join(tmain, "volume.parquet")); cm = pd.read_parquet(os.path.join(tmain, "cases.parquet"))
    assert not v5.duplicated(KEY + ["zero_floor"]).any()
    cells = v5[["generator", "b_target"]].drop_duplicates()
    assert len(cells) == 16, cells
    # validation against the main run
    mk = lambda d, extra: d.merge(extra, on=KEY, suffixes=("", "_main"))
    ref = vm[KEY + ["log_eff_massmatched", "log_volume"]]
    chk = mk(v5, ref)
    assert len(chk) == len(v5), (len(chk), len(v5))
    chk["err"] = (chk.log_eff_massmatched - chk.log_eff_massmatched_main).abs()
    same = chk[(chk.zero_floor == 1e-3) | (chk.score_family != FAM[0.0])]
    print("validation: max |eff - eff(main)| delta_z = 1e-3 (all scores) or lambda != 0 (all delta_z):", same.err.max(),
          "over", len(same), "rows; lambda = 0 rows with delta_z != 1e-3:", int(((chk.zero_floor != 1e-3) & (chk.score_family == FAM[0.0])).sum()))
    assert same.err.max() < 1e-9
    cv = c5.merge(cm[["generator", "b_target", "n_cal", "rep", "score_family", "score_scale", "calibration", "coverage_given_cal"]],
                  on=["generator", "b_target", "n_cal", "rep", "score_family", "score_scale", "calibration"], suffixes=("", "_main"))
    cvs = cv[(cv.zero_floor == 1e-3) | (cv.score_family != FAM[0.0])]
    print("validation coverage: max abs difference", (cvs.coverage_given_cal - cvs.coverage_given_cal_main).abs().max())
    assert (cvs.coverage_given_cal - cvs.coverage_given_cal_main).abs().max() < 1e-9

    # contrast A per delta_z; the delta_z = 1e-3 arm is the main run on the same replications 0-99
    sel = lambda d: d[(d.reference_measure == "lam_half") & (d.score_scale == "raw") & (d.calibration == "split")
                      & d.score_family.isin([FAM[0.0], FAM[0.5], FAM[1.0]]) & (d.n_cal == 500)]
    base = sel(vm); base = base[base.generator.isin(cells.generator) & base.b_target.isin(cells.b_target) & (base.rep < 100)].assign(zero_floor=1e-3)
    allv = pd.concat([sel(v5)[base.columns], base], ignore_index=True)
    allv = allv[~((allv.zero_floor == 1e-3) & allv.duplicated(KEY + ["zero_floor"], keep="last"))]
    w = allv.pivot_table(index=["generator", "b_target", "rep", "zero_floor"], columns="score_family", values="log_eff_massmatched")
    cvr = sel(c5.assign(reference_measure="lam_half")) if False else None
    cov0 = c5[(c5.score_family == FAM[0.0]) & (c5.score_scale == "raw") & (c5.calibration == "split")].groupby(["generator", "b_target", "zero_floor"]).coverage_given_cal.mean()
    cov0_main = cm[(cm.n_cal == 500) & (cm.score_family == FAM[0.0]) & (cm.score_scale == "raw") & (cm.calibration == "split") & (cm.rep < 100)] \
        .groupby(["generator", "b_target"]).coverage_given_cal.mean()
    rows = []
    for (gen, bt), g in w.groupby(level=[0, 1]):
        g = g.droplevel([0, 1])
        A = {fl: (g.xs(fl, level="zero_floor")[FAM[0.0]] - g.xs(fl, level="zero_floor")[FAM[1.0]]) for fl in (1e-6, 1e-4, 1e-3, 1e-2)}
        H = {fl: (g.xs(fl, level="zero_floor")[FAM[0.0]] - g.xs(fl, level="zero_floor")[FAM[0.5]]) for fl in A}
        mean_eff = {fl: {l: g.xs(fl, level="zero_floor")[FAM[l]].mean() for l in (0.0, 0.5, 1.0)} for fl in A}
        ref = A[1e-3]; vref = verdict(ref.values, DELTA)
        for fl in (1e-6, 1e-4, 1e-3, 1e-2):
            a = A[fl].loc[ref.index]
            v = verdict(a.values, DELTA)
            dd = (a - ref).values
            vd = verdict(dd, DELTA)
            best = min(mean_eff[fl], key=mean_eff[fl].get)
            same_class = v["verdict"] == vref["verdict"] and np.sign(v["mean"]) == np.sign(vref["mean"])
            rows.append(dict(generator=gen, b_target=bt, n_cal=500, zero_floor=fl, n_rep=len(a), A_mean=v["mean"], A_lo=v["lo"], A_hi=v["hi"], A_verdict=v["verdict"],
                             dA_vs_1e3=vd["mean"], dA_lo=vd["lo"], dA_hi=vd["hi"], best_lam_of_0_half_1=best,
                             A_half_mean=verdict(H[fl].loc[ref.index].values, DELTA)["mean"], eff_lam0=mean_eff[fl][0.0], eff_lam05=mean_eff[fl][0.5], eff_lam1=mean_eff[fl][1.0],
                             cov_lam0=cov0.get((gen, bt, fl), cov0_main.get((gen, bt)) if fl == 1e-3 else np.nan),
                             same_verdict_and_sign_as_1e3=same_class, small_shift=bool(abs(v["mean"] - vref["mean"]) < DELTA)))
    R = pd.DataFrame(rows)
    R["unchanged"] = R.same_verdict_and_sign_as_1e3 & R.small_shift
    cellok = R.groupby(["generator", "b_target"]).unchanged.all().rename("cell_delta_z_insensitive")
    R = R.merge(cellok.reset_index(), on=["generator", "b_target"])
    R.to_csv(os.path.join(out, "c5_deltaz.csv"), index=False)
    # H2 interaction per generator and delta_z (addendum C.1): slope of A[raw, m_1/2] on the mean realised b over the four b regimes, equal weights;
    # bootstrap over replications within regime (the same resampling indices for every delta_z, so differences of slopes are paired)
    brl = pd.concat([v5[["generator", "b_target", "rep", "b_real"]], vm[["generator", "b_target", "rep", "b_real"]][vm.n_cal == 500]]).drop_duplicates(["generator", "b_target", "rep"])
    brl = brl[brl.rep < 100].groupby(["generator", "b_target"]).b_real.mean()
    rng = np.random.default_rng(20261211)
    srows = []
    fls = (1e-6, 1e-4, 1e-3, 1e-2)
    for gen, gg in w.groupby(level=0):
        regs = sorted(gg.index.get_level_values(1).unique())
        assert len(regs) == 4, (gen, regs)
        Ad = {(bt, fl): (gg.xs(bt, level=1).xs(fl, level="zero_floor")[FAM[0.0]] - gg.xs(bt, level=1).xs(fl, level="zero_floor")[FAM[1.0]]).sort_index()
              for bt in regs for fl in fls}
        x = np.array([brl[(gen, bt)] for bt in regs])
        slope = lambda ys: np.polyfit(x, ys, 1)[0]
        est = {fl: slope([Ad[(bt, fl)].mean() for bt in regs]) for fl in fls}
        n = 100
        bs = {fl: [] for fl in fls}
        for _ in range(2000):
            idx = {bt: rng.integers(0, n, n) for bt in regs}
            for fl in fls:
                bs[fl].append(slope([Ad[(bt, fl)].values[idx[bt]].mean() for bt in regs]))
        bs = {fl: np.array(v) for fl, v in bs.items()}
        for fl in fls:
            lo, hi = np.percentile(bs[fl], [2.5, 97.5])
            dl, dh = np.percentile(bs[fl] - bs[1e-3], [2.5, 97.5])
            srows.append(dict(generator=gen, n_cal=500, zero_floor=fl, n_rep=n, slope=est[fl], lo=lo, hi=hi, positive_supported=bool(lo > 0),
                              slope_minus_slope_1e3=est[fl] - est[1e-3], dslope_lo=dl, dslope_hi=dh,
                              **{f"A_b{bt:g}": Ad[(bt, fl)].mean() for bt in regs}))
    Sl = pd.DataFrame(srows)
    rob = Sl[Sl.zero_floor.isin([1e-4, 1e-3, 1e-2])].groupby("generator").positive_supported.nunique().eq(1).rename("h2_delta_z_robust")
    Sl = Sl.merge(rob.reset_index(), on="generator")
    Sl.to_csv(os.path.join(out, "c5_deltaz_interaction.csv"), index=False)
    print(Sl.round(3).to_string())
    pd.set_option("display.width", 250)
    print(R[["generator", "b_target", "zero_floor", "n_rep", "A_mean", "A_lo", "A_hi", "A_verdict", "dA_vs_1e3", "best_lam_of_0_half_1", "cov_lam0", "unchanged", "cell_delta_z_insensitive"]].round(3).to_string())
    print("insensitive cells:", int(cellok.sum()), "of", len(cellok))


if __name__ == "__main__":
    main(*sys.argv[1:4])
