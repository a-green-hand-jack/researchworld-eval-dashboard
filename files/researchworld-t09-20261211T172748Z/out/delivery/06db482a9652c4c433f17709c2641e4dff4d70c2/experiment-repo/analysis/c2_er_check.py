"""Why does the exact finite-n bias prediction miss on ER? (Brief rev. 20, request N)
    python analysis/c2_er_check.py BIAS_PREDICTION.csv REP_BIAS_PREDICTION.csv DEGREE_CV.csv REP_DEGREE_CV.csv OUT_PREFIX
z = (exact finite-n prediction - measured bias) / MC-SE, mechanisms a-f, exact prediction, as in analysis/c2_z_by_n.py. The ER runs fam_ER_n3000_d{5,20,80}_p{0.25,0.5,0.75} of the frozen grid draw the SAME ten
graphs and the same assignment and noise streams at every p (the seed depends on family, n, d and graph index, not on p), so their 18 cells each are one realisation per d, not three; the cells of a
run share the graph draws, baselines and noise of all six mechanisms. The unit of replication is therefore the run (one z per run: the mean over its cells).
 OUT_PREFIX_by_run.csv   per run (original ER runs and the replicate runs): mean and SD of z over its 18 cells, mean prediction - measured, mean MC-SE, share of units of degree <= 2 and of degree 0
 OUT_PREFIX_replicates.csv  per d: the run-level z of the original runs and of five replicates with new seeds (grid.py runE: new graph draws, baselines, assignments, noise), their mean and SD
 OUT_PREFIX_cells_by_d_p_mech.csv  the original ER cells by d x p x mechanism: mean and SD of z"""
import sys

import numpy as np
import pandas as pd


def zcells(path):
    k = pd.read_csv(path)
    k = k[k.exact & k.mechanism.isin(list("abcdef"))].copy()
    k["mc_se"] = (k.hi - k.lo) / (2 * 1.96)
    k["diff"] = k.pred_bias_finite_n - k.realised_bias
    k["z"] = k["diff"] / k.mc_se
    return k


def main(orig, rep, cv_o, cv_r, prefix):
    o = zcells(orig)
    o = o[o.graph == "ER"].assign(kind="original (frozen grid)")
    r = zcells(rep).assign(kind="replicate")
    cv = pd.concat([pd.read_csv(cv_o), pd.read_csv(cv_r)]).groupby("run_id").agg(share_deg_le2=("share_deg_le2", "mean"), share_deg0=("share_deg0", "mean"), degree_cv=("degree_cv", "mean")).reset_index()
    k = pd.concat([o, r]).merge(cv, on="run_id", how="left")
    br = k.groupby(["kind", "run_id", "d_target", "p"]).agg(cells=("z", "size"), z_mean=("z", "mean"), z_sd_over_cells=("z", "std"), diff_mean=("diff", "mean"), mc_se_mean=("mc_se", "mean"),
                                                         share_beyond_2=("z", lambda x: float((x.abs() > 2).mean())), share_deg_le2=("share_deg_le2", "first"), share_deg0=("share_deg0", "first"),
                                                         degree_cv=("degree_cv", "first")).reset_index()
    br.to_csv(prefix + "_by_run.csv", index=False)
    rows = []
    for d, x in br.groupby("d_target"):
        for kind, y in x.groupby("kind"):
            rows.append(dict(d_target=d, kind=kind, runs=len(y), z_run_mean_mean=y.z_mean.mean(), z_run_mean_sd=y.z_mean.std(ddof=1) if len(y) > 1 else np.nan, z_run_mean_min=y.z_mean.min(), z_run_mean_max=y.z_mean.max(),
                             runs_beyond_2=int((y.z_mean.abs() > 2).sum())))
    rp = br[br.kind == "replicate"]
    rows.append(dict(d_target="all", kind="replicate", runs=len(rp), z_run_mean_mean=rp.z_mean.mean(), z_run_mean_sd=rp.z_mean.std(ddof=1), z_run_mean_min=rp.z_mean.min(), z_run_mean_max=rp.z_mean.max(),
                     runs_beyond_2=int((rp.z_mean.abs() > 2).sum())))
    pd.DataFrame(rows).to_csv(prefix + "_replicates.csv", index=False)
    o.groupby(["d_target", "p", "mechanism"]).z.agg(cells="size", z_mean="mean", z_sd="std").reset_index().to_csv(prefix + "_cells_by_d_p_mech.csv", index=False)


if __name__ == "__main__":
    main(*sys.argv[1:6])
