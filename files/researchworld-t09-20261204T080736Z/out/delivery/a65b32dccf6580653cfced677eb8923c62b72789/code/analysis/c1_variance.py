"""C1: empirical n*Var(estimate) against the fixed laws, per cell and instance, then by graph family. Law ratios use the *realised*
degrees of each instance (m1 over non-isolates). Chin-literal law from his Thm 2 (e1b_chin). Output: results/summary/c1_*.csv"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "experiments"))
import numpy as np, pandas as pd
import common as C
from gatelib import graphs, theory

def degrees_for(row, cache={}):
    key = (row.graph, int(row.n), row.mean_deg, int(row.gseed))
    return key

def main():
    cells = pd.concat([pd.read_csv(os.path.join(C.RES, "summary", f)) for f in ("e1_variance_cells.csv", "e1b_chin_cells.csv")
                       if os.path.exists(os.path.join(C.RES, "summary", f))], ignore_index=True)
    cells = cells[cells.estimator.isin(["reg_frac", "reg_count", "chin_frac", "chin_count"])].copy()
    cells = cells[((cells.outcome.isin(["lin0", "lin1"])) & cells.estimator.isin(["reg_frac", "chin_frac"])) |
                  ((cells.outcome == "cnt0") & cells.estimator.isin(["reg_count", "chin_count"]))]
    # formulas need realised degree sequences: rebuild the instance from (graph, n, nominal degree, seed) via the spec
    specs = {}
    for g in ("e1_variance", "e1b_chin"):
        p = os.path.join(C.RES, g, "specs.json")
        if os.path.exists(p):
            import json
            for i, s in enumerate(json.load(open(p))): specs[(g, "cell_%05d.parquet" % i)] = s
    rows = []
    insts = {}
    for _, r in cells.iterrows():
        grid = "e1b_chin" if r.estimator.startswith("chin") else "e1_variance"
        s = specs[(grid, r.cell)]
        k = (s["graph"], s["n"], s["deg"], s["gseed"])
        if k not in insts:
            insts[k] = graphs.make(s["graph"], s["n"], s["deg"], s["gseed"], **({"K": 10, "homophily": .8} if s["graph"] == "SBM" else {}))
        d = insts[k].deg; p = r.p
        sig2 = r.sigma ** 2 + (r.alpha_sd ** 2) * 0.8 ** 2   # only the covariate part of the baseline varies across units on graphs without blocks (see design.md, amendment 1)
        if r.estimator == "reg_frac": L = theory.L_frac(d, p)
        elif r.estimator == "reg_count": L = theory.L_count(d, p)
        elif r.estimator == "chin_frac":
            m1 = theory.m_k(d, 1); L = (1 + (p ** 3 + (1 - p) ** 3) / (p * (1 - p) * m1)) / (p * (1 - p))
        else:
            # Chin thm 2 with the count feature: omega_w - mu = (w d - p d) => use realised moments of c over non-isolates
            dd = d[d >= 1]; mu = p * dd.mean(); var = p * (1 - p) * dd.mean() + p ** 2 * dd.var()
            w1 = (dd.mean() - mu) ** 2 / var; w0 = mu ** 2 / var
            L = 1 / (p * (1 - p)) + w0 / (1 - p) + w1 / p
        n = r.n; emp = n * r.sd ** 2
        rows.append(dict(sweep=r.sweep, graph=r.graph, n=n, mean_deg=r.mean_deg, harm_deg=r.harm_deg, p=p, gseed=r.gseed, estimator=r.estimator,
                         outcome=r.outcome, R=r.R, emp_nVar=emp, law_nVar=sig2 * L, ratio=emp / (sig2 * L), ratio_mc_se=np.sqrt(2 / (r.R - 1)) * emp / (sig2 * L),
                         L_realised=r.L_mean, L_law=L, bias=r.bias, bias_se=r.bias_se))
    out = pd.DataFrame(rows)
    # amended rule (design.md amendment 2, the Outline's): on the RMSE scale r = sqrt(ratio), holds iff |r-1| < 0.10 and |r-1| <= 3 MC SE(r), MC SE(r) = r / sqrt(2(R-1))
    out["r_rmse"] = np.sqrt(out.ratio); out["r_rmse_se"] = out.r_rmse / np.sqrt(2 * (out.R - 1))
    out["holds"] = ((out.r_rmse - 1).abs() < 0.10) & ((out.r_rmse - 1).abs() <= 3 * out.r_rmse_se)
    # pooled over the independent graph instances of a setting: mean r, SE = sqrt(sum se^2)/k
    keys = ["sweep", "graph", "n", "mean_deg", "p", "estimator", "outcome"]
    out["nom_deg"] = out.mean_deg.round(0)
    pk = ["sweep", "graph", "n", "nom_deg", "p", "estimator", "outcome"]
    pooled = out.groupby(pk).agg(k=("r_rmse", "size"), R=("R", "sum"), mean_deg=("mean_deg", "mean"), harm_deg=("harm_deg", "mean"), r_rmse=("r_rmse", "mean"),
                                 se2=("r_rmse_se", lambda v: float((v ** 2).sum())), L_law=("L_law", "mean"), L_realised=("L_realised", "mean"),
                                 emp_rmse_sqrtn=("emp_nVar", lambda v: float(np.sqrt(v).mean())), law_rmse_sqrtn=("law_nVar", lambda v: float(np.sqrt(v).mean()))).reset_index()
    pooled["r_rmse_se"] = np.sqrt(pooled.se2) / pooled.k; pooled = pooled.drop(columns="se2")
    pooled["holds"] = ((pooled.r_rmse - 1).abs() < 0.10) & ((pooled.r_rmse - 1).abs() <= 3 * pooled.r_rmse_se)
    pooled.to_csv(os.path.join(C.RES, "summary", "c1_pooled.csv"), index=False, float_format="%.6g")
    print("share of cells holding under the amended rule, by outcome/graph (instance-level cells):")
    print(out.groupby(["estimator", "outcome", "graph"]).holds.agg(["mean", "size"]).round(3).to_string())
    out.to_csv(os.path.join(C.RES, "summary", "c1_cells.csv"), index=False, float_format="%.6g")
    # by family / sweep: mean ratio over instances and cells, with the across-instance SE
    g = out.groupby(["estimator", "outcome", "sweep", "graph"]).ratio
    fam = g.agg(["mean", "std", "count", "min", "max"]).reset_index()
    fam["se"] = fam["std"] / np.sqrt(fam["count"])
    fam.to_csv(os.path.join(C.RES, "summary", "c1_by_family.csv"), index=False, float_format="%.4g")
    print(fam.round(3).to_string())
    print("law-vs-realised leverage (should be ~1):", (out.L_realised / out.L_law).describe().round(3).to_dict())
    print("share of cells with variance ratio within [0.9,1.1] (old band, not used for verdicts):", ((out.ratio > .9) & (out.ratio < 1.1)).mean().round(3))
if __name__ == "__main__": main()
