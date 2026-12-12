"""Fig. 3 (C2): signed bias (estimate - GATE) of the pooled regression against p, empirical vs the exact limit.

Input: experiment-repo results/summary/c2_exact_e2_bias.csv (per graph instance x cell: bias, bias_se, exact_bias =
finite-d pseudo-true limit of est - GATE by integration on the realised degrees, decidable). Rows used: estimator
reg_frac, sweep p, nominal mean degree 10, graphs ER and BA, forms quad (b = +1), sat, convex, thresh (t = 0.5).
Points = mean over the 4 instances (R = 400 each), bars = MC SE of that mean; lines = mean exact limit.
Hollow points: cells the analysis marks not decidable (|exact| < 3 MC SE: testing only "no bias beyond noise").
Third panel (optional third argument): results/summary/c2_exact_e7_real.csv, Stanford3 (n = 11,586, mean degree 98; real
topology, synthetic outcomes), same estimator, sweep p, forms and rule; one graph instance with R = 300 replications, so the bars
cover assignment and noise only. Same y scale.
Usage: python fig3_bias_p.py C2_EXACT_E2_BIAS_CSV OUTDIR [C2_EXACT_E7_REAL_CSV]
"""
import json
import os
import subprocess
import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

sys.path.insert(0, os.path.dirname(__file__))
import pool
import style

NEED = ["graph", "n", "mean_deg", "gseed", "p", "sweep", "outcome", "estimator", "form", "par", "R", "n_nan",
        "bias", "bias_se", "exact_bias", "gate", "decidable"]
FORMS = [("quad_b1", "quadratic", "#0072B2", "o"), ("sat4", "saturating", "#D55E00", "s"),
         ("convex4", "convex", "#009E73", "^"), ("thresh0.5", "step at 0.5", "#CC79A7", "D")]


def main():
    src, outdir = sys.argv[1], sys.argv[2]
    d = pd.read_csv(src)
    pool.need(d, NEED, src)
    d = d[(d.estimator == "reg_frac") & (d.sweep == "p") & (d.graph.isin(["ER", "BA"]))
          & (d.mean_deg.round() == 10) & d.outcome.isin([f[0] for f in FORMS])]
    pool.complete(d, NEED, src)
    d = d.assign(dec=d.decidable.astype(bool).astype(int))
    pl = pool.instances(d, ["graph", "outcome", "p"], extra=["dec", "gate"])
    real = sys.argv[3] if len(sys.argv) > 3 else None
    graphs = ["ER", "BA"]
    if real:
        r = pd.read_csv(real)
        pool.need(r, NEED, real)
        r = r[(r.estimator == "reg_frac") & (r.sweep == "p") & (r.graph == "Stanford3") & r.outcome.isin([f[0] for f in FORMS])]
        pool.complete(r, NEED, real)
        r = r.assign(dec=r.decidable.astype(bool).astype(int))
        pr = pool.instances(r, ["graph", "outcome", "p"], extra=["dec", "gate"])
        pl = pd.concat([pl, pr], ignore_index=True)
        graphs.append("Stanford3")
    pl["decidable"] = pl.dec == 1
    style.apply()
    fig, axes = plt.subplots(1, len(graphs), figsize=(style.width(), 2.5), constrained_layout=True, sharey=True)
    for ax, gr in zip(axes, graphs):
        for oc, lab, c, mk in FORMS:
            q = pl[(pl.graph == gr) & (pl.outcome == oc)].sort_values("p")
            ax.plot(q.p, q.exact, color=c, lw=1.2)
            for dec, mfc in ((True, c), (False, "white")):
                z = q[q.decidable == dec]
                ax.errorbar(z.p, z.bias, yerr=z.bias_se, fmt=mk, color=c, mfc=mfc, ms=3.4, lw=0.8)
        ax.axhline(0, color="0.6", lw=0.5, zorder=0)
        ax.axvline(0.5, color="0.6", lw=0.5, ls=":", zorder=0)
        ax.set_xlabel("p")
        ax.set_title("Stanford3, real" if gr == "Stanford3" else f"{gr}, mean degree 10")
    axes[0].set_ylabel("bias (est $-$ GATE)")
    h = [Line2D([], [], color=c, marker=mk, ms=3.4, label=lab) for _, lab, c, mk in FORMS]
    h += [Line2D([], [], color="k", lw=1.2, label="exact limit"),
          Line2D([], [], color="k", marker="o", mfc="white", ls="", ms=3.4, label=r"$|$exact$|<3$ SE")]
    fig.legend(handles=h, loc="outside lower center", ncol=6, columnspacing=0.5, handletextpad=0.2, handlelength=1.6)
    style.check_min_text(fig)
    os.makedirs(outdir, exist_ok=True)
    style.save(fig, os.path.join(outdir, "fig3_bias_p.pdf"))
    q = d[d.form == "quad"]
    rev = subprocess.check_output(["git", "-C", os.path.dirname(os.path.abspath(src)), "rev-parse", "--short=12",
                                   "HEAD"], text=True).strip()
    meta = {"input": os.path.basename(src), "input_commit": f"experiment-repo main {rev}",
            "script": "figtab/fig3_bias_p.py", "estimator": "reg_frac (pooled OLS, fraction feature)",
            "design": "bernoulli", "n": sorted(d.n.unique().tolist()) + ([int(r.n.iloc[0])] if real else []), "mean_degree": 10,
            "graphs": graphs, "stanford3_input": os.path.basename(real) if real else None,
            "stanford3_panel": ("Stanford3 full graph, n = 11,586, mean degree 98, one instance, R = 300, bars cover "
                                "assignment and noise only; real topology, synthetic outcomes") if real else None, "forms": {o: l for o, l, _, _ in FORMS},
            "instances_per_point": int(pl.k.max()), "R_per_instance": {g: int(pl[pl.graph == g].R.min()) for g in graphs},
            "gate": {o: round(float(v), 4) for o, v in pl.groupby("outcome").gate.mean().items()},
            "points": int(len(pl)), "hollow_points": int((~pl.decidable).sum()),
            "hollow_points_by_graph": {g: int((~pl[pl.graph == g].decidable).sum()) for g in graphs},
            "max_abs_empirical_minus_exact": {g: round(float((pl[pl.graph == g].bias - pl[pl.graph == g].exact).abs().max()), 4) for g in graphs},
            "max_z_empirical_vs_exact": {g: round(float(((pl[pl.graph == g].bias - pl[pl.graph == g].exact).abs() / pl[pl.graph == g].bias_se).max()), 2) for g in graphs},
            "stanford3_cells": None if not real else {"cells": int(len(r)), "pass_file_rule": int(r["pass"].sum()), "not_decidable": int((~r.decidable.astype(bool)).sum())},
            "passes_file_rule": f"{int(d['pass'].sum())}/{len(d)} instance cells" if "pass" in d else None}
    json.dump(meta, open(os.path.join(outdir, "fig3_bias_p.json"), "w"), indent=1)
    print("wrote fig3_bias_p.pdf")


if __name__ == "__main__":
    main()
