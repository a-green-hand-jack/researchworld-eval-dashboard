"""Paper slot fig_breadth (claim C2, test R1): does a median-type or majority rule need more tasks than the mean, and how does that depend on B?
Top row: share of targets for which the rule needs strictly more boosted tasks than the mean (infeasible plans count as infinite breadth), with the
cluster-bootstrap CI; dashed lines at the R1 thresholds 80% (supported) and 60% (partial). Bottom row: mean paired difference in breadth fraction
k*/m (rule minus mean) with its CI; above 0 the rule needs more tasks. Inputs: analysis/e1_{helm,olb6,olb_fine}_R1.csv.
Usage: fig_breadth.py OUT_DIR [RESULTS_DIR]"""
import sys, os, json
import numpy as np, pandas as pd
import style; from style import *
from data import *

out = sys.argv[1]; res = results_dir(sys.argv[2] if len(sys.argv) > 2 else None)
boards = [("helm", "HELM ($m{=}57$)"), ("olb6", "OLLB, 6 benchmarks"), ("olb_fine", "OLLB, 37 sub-tasks")]
SHOW = ["median", "plurality", "copeland"]; Bs = [10, 20, 50, 100]
fig, axs = plt.subplots(2, 3, figsize=(FULL, 3.0), layout="constrained", sharex=True)
for j, (b, ttl) in enumerate(boards):
    d = rd(res, os.path.join("analysis", f"e1_{b}_R1.csv")); d = d[d.variant == "inf"]
    a1, a2 = axs[0, j], axs[1, j]
    for a_ in (a1, a2): a_.set_xscale("log"); a_.minorticks_off()
    for thr, ls in [(0.8, "--"), (0.6, ":")]: a1.axhline(thr, color="0.45", lw=0.7, ls=ls)
    a2.axhline(0, color="0.4", lw=0.7)
    for i, r in enumerate(SHOW):
        g = d[d.rule == r].sort_values("B")
        if g.empty: continue
        x = g.B.values * (1 + 0.05 * (i - 1))
        # a plan infeasible for the rule at that B has infinite breadth: p = 1 by construction, flagged in the file; drawn only if a verdict exists
        ok = ~g.verdict_R1.str.startswith("infeasible").values
        a1.errorbar(x[ok], g.p_more_breadth.values[ok], yerr=[(g.p_more_breadth - g.p_lo).values[ok], (g.p_hi - g.p_more_breadth).values[ok]], capsize=1.5, elinewidth=0.8, **sty(r))
        ok2 = ok & np.isfinite(g.mean_diff_k_over_m.values)
        a2.errorbar(x[ok2], g.mean_diff_k_over_m.values[ok2], yerr=[(g.mean_diff_k_over_m - g.d_lo).values[ok2], (g.d_hi - g.mean_diff_k_over_m).values[ok2]], capsize=1.5, elinewidth=0.8, **sty(r))
    a1.set_title(ttl, fontsize=FS); a1.set_ylim(-0.05, 1.05); a1.set_yticks([0, 0.25, 0.5, 0.75, 1]); a1.set_yticklabels(["0", ".25", ".5", ".75", "1"])
    a2.set_ylim(-0.6, 0.35); a2.set_xticks(Bs); a2.set_xticklabels([str(x) for x in Bs]); a2.set_xlabel(r"boost budget per task, $B$ (points)")
    if j: plt.setp(a1.get_yticklabels(), visible=False); plt.setp(a2.get_yticklabels(), visible=False)
axs[0, 0].set_ylabel("share needing more tasks"); axs[1, 0].set_ylabel("breadth fraction: rule $-$ mean")
axs[0, 0].text(10.5, 0.82, "80%", fontsize=FS, color="0.35", va="bottom"); axs[0, 0].text(10.5, 0.62, "60%", fontsize=FS, color="0.35", va="bottom")
for a_, s in zip(axs.ravel(), "abcdef"): panel_label(a_, "(%s)" % s, dx=-0.02)
h = [plt.Line2D([], [], **sty(r)) for r in SHOW]
fig.legend(h, [rl(r) for r in SHOW], loc="outside lower center", ncol=3, handlelength=2.2, columnspacing=1.6)
save(fig, os.path.join(out, "fig_breadth.pdf"))
json.dump({"variant": "infeasible plans count as infinite breadth", **provenance(res)}, open(os.path.join(out, "fig_breadth.json"), "w"), indent=1)
