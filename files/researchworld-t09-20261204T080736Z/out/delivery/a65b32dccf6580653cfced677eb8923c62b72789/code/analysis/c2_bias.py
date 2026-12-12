"""C2: signed bias of reg_frac (and others) vs the exact pooled-OLS limit on the realised graph and vs the closed form
b(1-2p)(1-m2/m1). Input: results/summary/e2_bias_cells.csv (+ specs). Output: results/summary/c2_exact.csv (one row per cell x outcome,
reg_frac / reg_frac_cov / reg_poly2 / reg_count / oracle_form where the exact limit is defined) and printed verdicts.
Pass rule (design.md amendment 2, the Outline's): |emp - exact| <= max(3 MC SE, 0.10 |exact|); `decidable` = |exact| > 3 MC SE.
emp = mean(est - GATE); exact = limit - GATE (limit on the realised graph). Bounded-in-d and floor-in-n tests: see `bounded_in_d`, `floor_in_n`."""
import os, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "experiments"))
import numpy as np, pandas as pd
import common as C
from gatelib import theory, outcomes

SUM = os.path.join(C.RES, "summary")
def main(grid="e2_bias", ests=("reg_frac", "reg_poly2", "reg_count", "oracle_form", "reg_frac_cov")):
    cells = pd.read_csv(os.path.join(SUM, f"{grid}_cells.csv"), keep_default_na=False, na_values=[""])
    specs = json.load(open(os.path.join(C.RES, grid, "specs.json")))
    cells = cells[cells.estimator.isin(ests) & (cells.design == "bern")].copy()
    insts = {}; rows = []
    for (cell, ocname), g in cells.groupby(["cell", "outcome"]):
        s = specs[int(cell[5:10])]; ik = (s["graph"], s["n"], s["deg"], s["gseed"], s.get("K0"), s.get("h"), s.get("sub"))
        if ik not in insts: insts[ik] = C.build_instance(s)
        inst = insts[ik]
        spec = next(o for o in s["outcomes"] if (o.get("name") or outcomes.Outcome(**o).label) == ocname)
        oc = outcomes.Outcome(**spec)
        for _, r in g.iterrows():
            try:
                lim, gate = theory.exact_limit_bern(inst, oc, r.estimator, r.p)
            except Exception as e:
                continue
            rec = dict(r[["cell", "graph", "n", "mean_deg", "harm_deg", "iso_frac", "gseed", "p", "sweep", "outcome", "estimator", "form", "par", "R", "n_nan", "bias", "bias_se", "sd", "rmse", "rmse_se"]])
            rec.update(exact_bias=lim - gate, gate=gate, sd_se=r.sd / np.sqrt(2 * (r.R - 1)))
            if r.form == "quad" and r.estimator == "reg_frac":
                rec["closed_bias"] = -theory.bias_quad_closed(inst.deg, r.p, r.par)   # est - GATE = -(GATE - est)
            rows.append(rec)
    out = pd.DataFrame(rows)
    out["diff"] = out.bias - out.exact_bias
    out["z"] = out["diff"] / out.bias_se
    out["pass"] = out["diff"].abs() <= np.maximum(3 * out.bias_se, 0.10 * out.exact_bias.abs())
    out["decidable"] = out.exact_bias.abs() > 3 * out.bias_se
    if "closed_bias" in out:
        out["pass_closed"] = (out.bias - out.closed_bias).abs() <= np.maximum(3 * out.bias_se, 0.10 * out.closed_bias.abs())
    out.to_csv(os.path.join(SUM, f"c2_exact_{grid}.csv"), index=False, float_format="%.6g")
    print(out.groupby(["estimator", "form"]).agg(passed=("pass", "mean"), decidable=("decidable", "mean"), cells=("pass", "size"),
                                                 max_abs_z=("z", lambda v: v.abs().max())).round(3).to_string())
    return out

def pool(df, keys):
    """pool the instances of a setting: mean of per-instance bias and exact bias; SE = sqrt(sum se^2)/k (independent instances)."""
    g = df.groupby(keys)
    o = g.agg(k=("bias", "size"), R=("R", "sum"), bias=("bias", "mean"), exact=("exact_bias", "mean"), sd=("sd", "mean"),
              se2=("bias_se", lambda v: float((v ** 2).sum())), gate=("gate", "mean")).reset_index()
    o["bias_se"] = np.sqrt(o.se2) / o.k; return o.drop(columns="se2")

def bounded_in_d(out, grid="e2_bias"):
    """design.md amendment 2: (a) per-cell C2 rule at every d; (b) sup_d |emp| <= sup_d |exact| + 3 SE for Lipschitz forms;
    step at p=t: reported as the curve (growth d_hi vs d_lo, empirical vs exact). One row per (graph, sweep, p, outcome, estimator)."""
    d = out[out.sweep.isin(["deg", "step"]) & out.estimator.isin(["reg_frac", "reg_poly2", "reg_count"])].copy()
    d["dnom"] = d.mean_deg.round(-0).astype(int)
    d.loc[d.mean_deg > 100, "dnom"] = 128
    pooled = pool(d, ["graph", "sweep", "p", "outcome", "estimator", "form", "par", "dnom"])
    pooled["pass"] = (pooled.bias - pooled.exact).abs() <= np.maximum(3 * pooled.bias_se, 0.10 * pooled.exact.abs())
    keys = ["graph", "sweep", "p", "outcome", "estimator", "form", "par"]
    rows = []
    for k, g in pooled.groupby(keys):
        g = g.sort_values("dnom"); i = g.bias.abs().idxmax()
        lo, hi = g.iloc[0], g.iloc[-1]
        rows.append(dict(zip(keys, k), d_lo=lo.dnom, d_hi=hi.dnom, emp_lo=lo.bias, emp_hi=hi.bias, exact_lo=lo.exact, exact_hi=hi.exact,
                         se_hi=hi.bias_se, sup_emp=g.bias.abs().max(), sup_exact=g.exact.abs().max(),
                         sup_ok=bool(g.bias.abs().max() <= g.exact.abs().max() + 3 * g.loc[i, "bias_se"]),
                         all_d_pass=bool(g["pass"].all()), n_d=len(g),
                         growth_emp=hi.bias / lo.bias if abs(lo.bias) > 3 * lo.bias_se else np.nan,
                         growth_exact=hi.exact / lo.exact if abs(lo.exact) > 1e-9 else np.nan))
    r = pd.DataFrame(rows); r.to_csv(os.path.join(SUM, f"c2_bounded_in_d_{grid}.csv"), index=False, float_format="%.5g")
    pooled.to_csv(os.path.join(SUM, f"c2_vs_d_pooled_{grid}.csv"), index=False, float_format="%.5g")
    return r

def floor_in_n(out, grid="e2_bias"):
    """|bias(n_max) - bias(n_min)| <= 3 sqrt(se1^2+se2^2) and SD falls >= 2x; fixed-degree sweep; decidability = |bias| / bias_se at n=10^4."""
    d = out[(out.sweep == "n_fixed_deg") & (out.estimator == "reg_frac")]
    pooled = pool(d, ["graph", "p", "outcome", "form", "par", "n"])
    rows = []
    for k, g in pooled.groupby(["graph", "p", "outcome", "form", "par"]):
        g = g.sort_values("n"); lo, hi = g.iloc[0], g.iloc[-1]; mid = g.iloc[(g.n - 10000).abs().argmin()]
        diff = hi.bias - lo.bias; se = np.sqrt(hi.bias_se ** 2 + lo.bias_se ** 2)
        rows.append(dict(zip(["graph", "p", "outcome", "form", "par"], k), n_lo=lo.n, n_hi=hi.n, bias_lo=lo.bias, bias_hi=hi.bias, bias_se_lo=lo.bias_se, bias_se_hi=hi.bias_se,
                         exact=hi.exact, diff=diff, diff_se=se, floor_ok=bool(abs(diff) <= 3 * se), sd_lo=lo.sd, sd_hi=hi.sd, sd_ratio=lo.sd / hi.sd,
                         decidable_bias_over_se=abs(mid.bias) / mid.bias_se))
    r = pd.DataFrame(rows); r.to_csv(os.path.join(SUM, f"c2_floor_in_n_{grid}.csv"), index=False, float_format="%.5g"); return r

if __name__ == "__main__":
    grid = sys.argv[1] if len(sys.argv) > 1 else "e2_bias"
    out = main(grid)
    if grid == "e7_real": sys.exit(0)   # real topologies: per-cell exact limit only (no degree sweep)
    b = bounded_in_d(out, grid)
    print(b[b.estimator == "reg_frac"][["graph", "sweep", "p", "outcome", "d_lo", "d_hi", "emp_lo", "emp_hi", "exact_lo", "exact_hi", "sup_emp", "sup_exact", "sup_ok", "all_d_pass"]].round(3).to_string())
    if grid == "e2_bias":
        f = floor_in_n(out, grid)
        print(f[["graph", "p", "outcome", "bias_lo", "bias_hi", "exact", "diff", "diff_se", "floor_ok", "sd_ratio", "decidable_bias_over_se"]].round(3).to_string())
