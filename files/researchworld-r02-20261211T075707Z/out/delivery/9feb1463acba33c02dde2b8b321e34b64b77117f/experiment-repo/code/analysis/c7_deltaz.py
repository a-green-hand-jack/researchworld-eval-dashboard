"""C7 control (sound-analysis section 4): the leave-one-generator-out validation of the decision rule recomputed on the 16 cells
(4 generators x 4 b, n_cal = 500, replications 0-99) for each zero floor delta_z of the lambda = 0 score (run_c5.py outputs; delta_z = 1e-3 is the main run
restricted to the same cells and replications). Same rule class, regret, comparators and bootstrap as c7_rule.py (B = 2000, over replications
within cell, rule and NF refitted in every resample). The statistic of C7 is therefore evaluated on 16 cells and 100 replications, not on the 48 cells.
usage: python3 code/analysis/c7_deltaz.py results/tidy_c5 results/tidy results/c7_deltaz.csv"""
import sys, os, zlib
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import c7_rule as C

KEYC = ["generator", "b_target", "n_cal"]


def cells_array(v):
    v = v[(v.reference_measure == "lam_half") & (v.score_scale == "raw") & (v.calibration == "split") & v.score_family.isin(C.FAM.values())].copy()
    v["lam"] = v.score_family.str.replace("alpha_power_lam", "").astype(float)
    E = v.pivot_table(index=KEYC + ["rep"], columns="lam", values="log_eff_massmatched")
    keys = list(E.index.droplevel("rep").unique())
    A = np.stack([E.loc[k].values for k in keys])
    b = v.groupby(KEYC).b_real.mean().loc[keys].values
    return keys, A, b


def main(tc5, tmain, out, B=2000):
    v5 = pd.read_parquet(os.path.join(tc5, "volume.parquet")); vm = pd.read_parquet(os.path.join(tmain, "volume.parquet"))
    vm = vm[(vm.n_cal == 500) & (vm.rep < 100)]
    rows = []
    for fl in (1e-6, 1e-4, 1e-3, 1e-2):
        v = vm if fl == 1e-3 else v5[v5.zero_floor == fl]
        keys, A, b = cells_array(v)
        assert A.shape[:2] == (16, 100), A.shape
        # b levels of this subset are the four nominal levels; reuse the generic folds
        folds = C.make_folds(keys, "logo", b)
        idxs = list(range(5))
        rng = np.random.default_rng(zlib.crc32(b"c7|deltaz"))
        Ebar = A.mean(1)
        res, pick, fits = C.evaluate(Ebar, b, folds, idxs)
        boot = {k: [] for k in res}
        for _ in range(B):
            idx = rng.integers(0, 100, size=(16, 100))
            Eb = np.take_along_axis(A, idx[:, :, None], axis=1).mean(1)
            o, _, _ = C.evaluate(Eb, b, folds, idxs)
            for k in o: boot[k].append(o[k].mean())
        boot = {k: np.array(x) for k, x in boot.items()}
        for k in res:
            r = dict(zero_floor=fl, method=k, mean_regret=res[k].mean(), lo=np.percentile(boot[k], 2.5), hi=np.percentile(boot[k], 97.5), n_cells=16, n_rep=100)
            if k != "rule":
                d = boot["rule"] - boot[k]
                r.update(rule_minus_this=res["rule"].mean() - res[k].mean(), diff_lo=np.percentile(d, 2.5), diff_hi=np.percentile(d, 97.5))
            rows.append(r)
        best = {k: C.LAMS[int(np.argmin(Ebar[i]))] for i, k in enumerate(keys)}
        for f in fits:
            rows.append(dict(zero_floor=fl, method="fold_" + str(f["fold"]), mean_regret=np.nan, tau=f["tau"], lam_lo=f["lam_lo"], lam_hi=f["lam_hi"], lam_fixed=f["lam_fixed"]))
    R = pd.DataFrame(rows); R.to_csv(out, index=False)
    pd.set_option("display.width", 250)
    print(R[~R.method.str.startswith("fold")].round(4).to_string())
    for fl, g in R[~R.method.str.startswith("fold")].groupby("zero_floor"):
        g = g.set_index("method")
        print(fl, "rule beats N0, N1, NF with CI < 0:", all(g.loc[m, "diff_hi"] < 0 for m in ("N0", "N1", "NF")))


if __name__ == "__main__":
    main(*sys.argv[1:4])
