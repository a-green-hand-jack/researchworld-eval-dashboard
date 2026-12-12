"""E3 (real topologies, Table 3): per cell of e7_real, the variance law and the exact bias in one file.
Law (C1 rule, design.md amendment 2): r = sqrt(n Var / (sigma_eff^2 L_law)), L_law the Bernoulli-form law on the realised degrees (L_frac for reg_frac, L_count for reg_count),
sigma_eff^2 = sigma^2 + 0.64 alpha_sd^2 (no blocks in the baseline: the block effect is the intercept's; here alpha_sd = 0 for lin0/cnt0 and 1 for lin1), holds iff |r-1| < .10 and |r-1| <= 3 r/sqrt(2(R-1)).
Bias (C2 rule): exact = pseudo-true OLS limit on the realised graph minus GATE (c2_exact_e7_real.csv, written by `c2_bias.py e7_real`), pass iff |emp - exact| <= max(3 MC SE, .1 |exact|).
The full graphs (sweep p) are ONE instance; the subsamples (sweep sub_*) have 4 instances (gseed) per n, mode and p, pooled here as independent graphs.
Output: results/summary/e7_real_law_exact.csv (one row per cell x outcome x estimator, the law rows) and e7_real_by_setting.csv (pooled over instances)."""
import os, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "experiments"))
import numpy as np, pandas as pd
import common as C
from gatelib import theory
SUM = os.path.join(C.RES, "summary")

def main():
    s = pd.read_csv(os.path.join(SUM, "e7_real_cells.csv"), keep_default_na=False, na_values=[""])
    ex = pd.read_csv(os.path.join(SUM, "c2_exact_e7_real.csv"), keep_default_na=False, na_values=[""])[["cell", "outcome", "estimator", "exact_bias", "z", "pass", "decidable"]].rename(
        columns={"z": "z_exact", "pass": "pass_exact", "decidable": "decidable_exact"})
    specs = json.load(open(os.path.join(C.RES, "e7_real", "specs.json"))); insts = {}; rows = []
    s = s[((s.outcome.isin(["lin0", "lin1"])) & (s.estimator == "reg_frac")) | ((s.outcome == "cnt0") & (s.estimator == "reg_count"))
          | ((s.estimator == "reg_frac") & s.outcome.isin(["quad_b1", "quad_bm1", "sat4", "convex4", "thresh0.5", "hetdeg", "countlin"]))]
    for r in s.itertuples():
        sp = specs[int(r.cell[5:10])]; k = (sp["graph"], sp["n"], sp["gseed"], sp.get("sub"))
        if k not in insts: insts[k] = C.build_instance(sp)
        d = insts[k].deg; L = theory.L_frac(d, r.p) if r.estimator == "reg_frac" else theory.L_count(d, r.p)
        sig2 = r.sigma ** 2 + 0.64 * r.alpha_sd ** 2; emp = r.n * r.sd ** 2
        rows.append(dict(cell=r.cell, graph=r.graph, sweep=r.sweep, n=r.n, gseed=r.gseed, p=r.p, mean_deg=r.mean_deg, harm_deg=r.harm_deg, max_deg=int(d.max()), iso_frac=r.iso_frac,
                         outcome=r.outcome, form=r.form, estimator=r.estimator, R=r.R, n_nan=r.n_nan, L_law=L, L_realised=r.L_mean, emp_nVar=emp, law_nVar=sig2 * L,
                         bias=r.bias, bias_se=r.bias_se, sd=r.sd, rmse=r.rmse, gate=r.gate))
    o = pd.DataFrame(rows).merge(ex, on=["cell", "outcome", "estimator"], how="left")
    o["is_law_row"] = o.outcome.isin(["lin0", "cnt0", "lin1"])
    o["r_rmse"] = np.sqrt(o.emp_nVar / o.law_nVar); o["r_rmse_se"] = o.r_rmse / np.sqrt(2 * (o.R - 1))
    o["holds"] = ((o.r_rmse - 1).abs() < 0.10) & ((o.r_rmse - 1).abs() <= 3 * o.r_rmse_se)
    o["holds"] = o.holds.astype(float).where(o.is_law_row); o.loc[~o.is_law_row, ["r_rmse", "r_rmse_se"]] = np.nan
    assert o[["L_law", "L_realised", "emp_nVar"]].notna().all().all()
    o.to_csv(os.path.join(SUM, "e7_real_law_exact.csv"), index=False, float_format="%.5g")
    k = ["graph", "sweep", "n", "p", "outcome", "estimator", "form"]
    b = o.groupby(k, dropna=False).agg(instances=("cell", "size"), R=("R", "sum"), mean_deg=("mean_deg", "mean"), max_deg=("max_deg", "mean"), L_law=("L_law", "mean"), L_realised=("L_realised", "mean"),
                                        r_rmse=("r_rmse", "mean"), r_rmse_se=("r_rmse_se", lambda v: float(np.sqrt((v ** 2).sum()) / len(v))), bias=("bias", "mean"), exact_bias=("exact_bias", "mean"),
                                        bias_se=("bias_se", lambda v: float(np.sqrt((v ** 2).sum()) / len(v))), pass_exact=("pass_exact", "mean"), decidable=("decidable_exact", "mean")).reset_index()
    b.to_csv(os.path.join(SUM, "e7_real_by_setting.csv"), index=False, float_format="%.5g")
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
    l = o[o.is_law_row]; print(l.groupby(["graph", "sweep", "outcome"]).agg(cells=("holds", "size"), holds=("holds", "mean"), r_min=("r_rmse", "min"), r_max=("r_rmse", "max")).round(3).to_string())
if __name__ == "__main__": main()
