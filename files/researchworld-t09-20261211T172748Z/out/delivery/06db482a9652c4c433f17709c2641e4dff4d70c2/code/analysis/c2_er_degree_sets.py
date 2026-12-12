"""Is the original ER graph set unusual in its degrees? (study brief rev. 26, request N follow-up)
    python analysis/c2_er_degree_sets.py DEGREE_CV.csv REP_DEGREE_CV.csv OUT.csv
The ER runs fam_ER_n3000_d{5,20,80}_p* of the frozen grid share their ten graph draws across p (same seed), so each d has one original graph set; the five replicate runs (grid.py runE) have
a set each. One row per (d, set): mean over the set's ten draws of the realised mean degree and of the degree CV (and the range of the CV over the ten draws, and the share of units of degree <= 2),
and for the original set its distance from the five replicate sets in SDs of the replicate-set means and its rank among the six set means (1 = lowest)."""
import sys

import numpy as np
import pandas as pd


def main(orig, rep, out):
    o = pd.read_csv(orig)
    o = o[o.run_id.str.match(r"fam_ER_n3000_d\d+_p0\.5$")].assign(set="original")
    r = pd.read_csv(rep).assign(set=lambda x: x.run_id.str.slice(0, 4))
    a = pd.concat([o, r])
    a["d_target"] = a.run_id.str.extract(r"_d(\d+)_")[0].astype(int)
    t = a.groupby(["d_target", "set"]).agg(draws=("graph_draw", "size"), mean_degree=("mean_degree", "mean"), degree_cv=("degree_cv", "mean"), degree_cv_min=("degree_cv", "min"),
                                          degree_cv_max=("degree_cv", "max"), share_deg_le2=("share_deg_le2", "mean")).reset_index()
    for col in ("mean_degree", "degree_cv"):
        z, rk = {}, {}
        for d, k in t.groupby("d_target"):
            rp = k[k.set != "original"][col]
            ov = float(k[k.set == "original"][col].iloc[0])
            z[d] = (ov - rp.mean()) / rp.std(ddof=1)
            rk[d] = int((k[col] < ov).sum() + 1)
        t[f"{col}_original_z_vs_replicate_sets"] = [z[d] if s == "original" else np.nan for d, s in zip(t.d_target, t.set)]
        t[f"{col}_original_rank_of_6"] = [rk[d] if s == "original" else np.nan for d, s in zip(t.d_target, t.set)]
    t.to_csv(out, index=False)
    print(t.round(4).to_string())


if __name__ == "__main__":
    main(*sys.argv[1:4])
