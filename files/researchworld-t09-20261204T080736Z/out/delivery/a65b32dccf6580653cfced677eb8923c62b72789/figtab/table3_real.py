"""Table 3 (E3, appendix): real topologies with synthetic outcomes: does the variance law and the exact bias limit carry over.

Inputs: experiment-repo results/summary/e7_real_law_exact.csv (law rows: outcomes lin0 and cnt0 = verification, lin1 =
heterogeneous baseline; `holds` = |r - 1| < 0.10 and <= 3 SE with r = SD / law SD at the realised degrees) and
results/summary/c2_exact_e7_real.csv (bias against the exact pseudo-true limit on the realised graph; `pass` = |emp - exact| <=
max(3 SE, 0.1 |exact|), per estimator). Graphs: Stanford3 (n = 11,586) and ego-Facebook (n = 4,039), one graph instance each
(variation = assignment and noise only); BFS-ball and uniform node subsamples of Stanford3 with n = 1000..8000 (four instances each,
counts pool the instances). Rows are never pooled across graphs: the failures of ego-Facebook stay in their own row.
Counts are cells (graph instance x p x outcome) with 300 replications (281-300 for ego-Facebook; the minimum is in the sidecar).
Writes tables/table3_real.tex, table3_cells.csv, table3_real.json.
Usage: python table3_real.py LAW_EXACT_CSV C2_EXACT_E7_CSV OUTDIR
"""
import json
import os
import subprocess
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pool

LAW_NEED = ["graph", "n", "gseed", "p", "outcome", "estimator", "mean_deg", "max_deg", "is_law_row", "r_rmse", "holds"]
C2_NEED = ["graph", "n", "gseed", "p", "outcome", "estimator", "R", "z", "pass", "decidable"]
ORDER = [("Stanford3", "Stanford3"), ("egoFB", "ego-Facebook")] + \
        [(f"Stanford3-subbfs{n}", f"BFS ball, {n}") for n in (1000, 2000, 4000, 8000)] + \
        [(f"Stanford3-subnode{n}", f"node sample, {n}") for n in (1000, 2000, 4000, 8000)]
EST = [("reg_frac", "fraction"), ("reg_poly2", "quadratic"), ("reg_count", "count"), ("oracle_form", "oracle")]


def frac(a, b):
    return f"{a}/{b}"


def rows(law, c2):
    out = []
    for g, lab in ORDER:
        l = law[(law.graph == g) & law.is_law_row]
        c = c2[c2.graph == g]
        ver, one = l[l.outcome.isin(["lin0", "cnt0"])], l[l.outcome == "lin1"]
        r = dict(graph=g, label=lab, n=int(c.n.iloc[0]), instances=int(c.gseed.nunique()), mean_deg=float(law[law.graph == g].mean_deg.mean()),
                 ver_hold=int(ver.holds.sum()), ver_n=len(ver), lin1_hold=int(one.holds.sum()), lin1_n=len(one),
                 r_lo=float(l.r_rmse.min()), r_hi=float(l.r_rmse.max()), R_min=int(c.R.min()))
        for e, _ in EST:
            x = c[c.estimator == e]
            r[e + "_pass"], r[e + "_n"], r[e + "_decidable"] = int(x["pass"].sum()), len(x), int(x.decidable.sum())
        f = c[(c.estimator == "reg_frac") & ~c["pass"]]
        r["frac_fail_p"] = sorted(f.p.unique().tolist())
        r["frac_fail_absz"] = [round(float(f.z.abs().min()), 1), round(float(f.z.abs().max()), 1)] if len(f) else None
        out.append(r)
    return pd.DataFrame(out)


def tabular(t):
    L = [r"\begin{tabular}{lrrrrrrrrrl}", r"\toprule",
         r" & & & \multicolumn{3}{c}{Variance law holds} & \multicolumn{4}{c}{Bias passes the exact limit} & \\",
         r"\cmidrule(lr){4-6} \cmidrule(lr){7-10}",
         r"Graph & $n$ & mean $d$ & verif. & lin1 & $r$ range & fraction & quad. & count & oracle & fraction fails: $p$ ($|z|$) \\", r"\midrule"]
    for _, r in t.iterrows():
        if r.graph == "Stanford3-subbfs1000":
            L.append(r"\midrule")
        fails = "none" if not r.frac_fail_p else ", ".join(f"{p:g}" for p in r.frac_fail_p) + f" ({r.frac_fail_absz[0]:g}--{r.frac_fail_absz[1]:g})"
        L.append(" & ".join([r.label, f"{r.n:,}".replace(",", "{,}").join(["$", "$"]), f"{r.mean_deg:.0f}",
                             frac(r.ver_hold, r.ver_n), frac(r.lin1_hold, r.lin1_n), f"{r.r_lo:.2f}--{r.r_hi:.2f}"]
                            + [frac(r[e + "_pass"], r[e + "_n"]) for e, _ in EST] + [fails]) + r" \\")
    L += [r"\bottomrule", r"\end{tabular}"]
    return "\n".join(L) + "\n"


def main():
    lsrc, csrc, outdir = sys.argv[1:4]
    law, c2 = pd.read_csv(lsrc), pd.read_csv(csrc)
    pool.need(law, LAW_NEED, lsrc)
    pool.need(c2, C2_NEED, csrc)
    pool.complete(law[law.is_law_row], ["r_rmse", "holds"], lsrc)
    pool.complete(c2, ["z", "pass", "decidable", "R"], csrc)
    key = ["graph", "gseed", "p", "outcome", "estimator"]
    if law.duplicated(key + ["sweep"]).any() or c2.duplicated(key + ["sweep", "par"]).any():
        raise SystemExit("duplicate cells in the inputs")
    c2 = c2.assign(**{"pass": c2["pass"].astype(bool), "decidable": c2.decidable.astype(bool)})
    law = law.assign(is_law_row=law.is_law_row.astype(bool), holds=law.holds.astype(bool))
    t = rows(law, c2)
    os.makedirs(outdir, exist_ok=True)
    open(os.path.join(outdir, "table3_real.tex"), "w").write(tabular(t))
    t.to_csv(os.path.join(outdir, "table3_cells.csv"), index=False)
    rev = subprocess.check_output(["git", "-C", os.path.dirname(os.path.abspath(lsrc)), "rev-parse", "--short=12", "HEAD"], text=True).strip()
    full = t[t.graph.isin(["Stanford3", "egoFB"])]
    sub = t[~t.graph.isin(["Stanford3", "egoFB"])]
    tot = lambda d, c: int(d[c].sum())
    meta = {"inputs": [os.path.basename(lsrc), os.path.basename(csrc)], "input_commit": f"experiment-repo main {rev}",
            "script": "figtab/table3_real.py", "rows": t.to_dict("records"),
            "law_rows_all": tot(t, "ver_n") + tot(t, "lin1_n"), "law_rows_hold": tot(t, "ver_hold") + tot(t, "lin1_hold"),
            "law_r_range": [round(float(t.r_lo.min()), 3), round(float(t.r_hi.max()), 3)],
            "bias_cells_per_estimator": int(t.reg_frac_n.sum()), "bias_pass": {e: tot(t, e + "_pass") for e, _ in EST},
            "bias_decidable": {e: tot(t, e + "_decidable") for e, _ in EST},
            "fraction_fails_on_egoFB": int(t[t.graph == "egoFB"].reg_frac_n.iloc[0] - t[t.graph == "egoFB"].reg_frac_pass.iloc[0]),
            "min_replications": int(t.R_min.min()),
            "note": "real topology, synthetic outcomes; full graphs are one instance each, subsample rows pool four instances; "
                    "the exact limit is for the realised graph; pass rule |emp - exact| <= max(3 SE, 0.1 |exact|); law holds = |r - 1| < 0.10 and <= 3 SE; "
                    "verif. = lin0 and cnt0 with the matching feature, lin1 = heterogeneous baseline (reg_frac)"}
    json.dump(meta, open(os.path.join(outdir, "table3_real.json"), "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print("wrote table3_real.tex")


if __name__ == "__main__":
    main()
