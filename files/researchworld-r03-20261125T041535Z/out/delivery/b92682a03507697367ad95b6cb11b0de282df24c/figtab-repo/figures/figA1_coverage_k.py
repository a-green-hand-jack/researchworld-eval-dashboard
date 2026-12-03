"""A1 (appendix): coverage vs k of the factor predictor's central predictive intervals.
Run: python3 figA1_coverage_k.py <results_dir> <outdir> [source] [selector] [k_panel_b]

(a) empirical coverage of the nominal-90 % interval vs k; (b) mean squared standardised error (z^2) vs k.
Coverage = mean over targets and test models; band = 95 % CI over test organisations
(calibration.csv, factor predictor only). Decision metric (ordering accuracy) is not in the
result files yet and is not drawn.
"""
import sys
import matplotlib.pyplot as plt
import numpy as np
import style, common

resdir, outdir = sys.argv[1], sys.argv[2]
src = sys.argv[3] if len(sys.argv) > 3 else "mteb"
sel = sys.argv[4] if len(sys.argv) > 4 else "greedyA"
kb = int(sys.argv[5]) if len(sys.argv) > 5 else 8
style.apply()
cal, p1 = common.load(resdir, "calibration.csv")
cal = common.norm_source(cal)
cal["level"] = cal["level"].astype(str)
C = [("iid", "i.i.d. folds (optimistic)", style.COLORS["blue"], "o", "-"),
     ("lofo", "org.-held-out", style.COLORS["orange"], "s", "--"),
     ("temporal_q0.6", "later models (after 60 %)", style.COLORS["aqua"], "^", "-."),
     ("topq", "top 20 % models", style.COLORS["yellow"], "D", ":")]
fig, (a, b) = plt.subplots(1, 2, figsize=(style.FULL, 2.4))
d = cal[(cal.source == src) & (cal.selector == sel)]
for cond, lab, col, mk, ls in C:
    s = d[(d.cond == cond) & (d.level == "0.9") & (d.k < 1000)].sort_values("k")
    a.fill_between(s.k, s.lo, s.hi, color=col, alpha=0.15, lw=0)
    a.plot(s.k, s.coverage, color=col, marker=mk, ls=ls, ms=3, label=lab)
    s = d[(d.cond == cond) & (d.level == "mean_z2") & (d.k < 1000)].sort_values("k")
    b.fill_between(s.k, s.lo, s.hi, color=col, alpha=0.15, lw=0)
    b.plot(s.k, s.coverage, color=col, marker=mk, ls=ls, ms=3)
a.axhline(0.9, color=style.INK, lw=0.8); a.set_xscale("log")
tk = [t for t in (1, 2, 5, 10, 20, 50, 100) if t <= d[d.k < 1000].k.max()]
a.set_xticks(tk); a.set_xticklabels([str(t) for t in tk]); a.minorticks_off()
a.set_xlabel("$k$ benchmarks run"); a.set_ylabel("coverage at 90 % level"); a.set_ylim(0.3, 1.0)
a.set_title("(a) coverage vs $k$", fontsize=style.MIN_PT + 1)
b.axhline(1.0, color=style.INK, lw=0.8); b.set_xscale("log"); b.set_xticks(tk); b.set_xticklabels([str(t) for t in tk]); b.minorticks_off()
b.set_xlabel("$k$ benchmarks run"); b.set_ylabel("mean squared std. error"); b.set_title("(b) mean $z^2$ (1 = calibrated)", fontsize=style.MIN_PT + 1)
h, l = a.get_legend_handles_labels()
fig.tight_layout(rect=(0, 0.16, 1, 1))
fig.legend(h, l, loc="lower center", ncol=2, frameon=False)
fig.savefig(f"{outdir}/A1_coverage_vs_k_{src}.pdf"); fig.savefig(f"{outdir}/A1_coverage_vs_k_{src}.png")
common.write_prov(outdir, f"A1_coverage_vs_k_{src}", "figA1_coverage_k.py", [p1])
