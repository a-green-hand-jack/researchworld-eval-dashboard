"""F5: calibration and decisions.  Run: python3 fig5_calibration.py <results_dir> <outdir> [source] [selector] [k_panel_a]

(a) coverage of the factor predictor's central intervals against nominal level at k=k_panel_a (calibration.csv);
(b) ordering accuracy against k and (c) share of pairs decided against k (decision.csv: all ordered pairs of test
models of one outer fold from different organisations, per target; ordering = sign of the predicted gap;
decided = p >= .9 or <= .1 with p from the predictive sd under the independent-error approximation).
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
dec, p2 = common.load(resdir, "decision.csv")
C = [("iid", "i.i.d. folds (optimistic)", style.COLORS["blue"], "o", "-"),
     ("lofo", "org.-held-out", style.COLORS["orange"], "s", "--"),
     ("temporal_q0.6", "later models (after 60 %)", style.COLORS["aqua"], "^", "-."),
     ("topq", "top 20 % models", style.COLORS["yellow"], "D", ":")]
W = style.FULL
fig = plt.figure(figsize=(W, 2.1))
def box(x0, w):
    return [x0 / W, 0.36, w / W, 0.53]
a = fig.add_axes(box(0.55, 1.3)); b = fig.add_axes(box(2.55, 1.2)); c = fig.add_axes(box(4.3, 1.15))
d = cal[(cal.source == src) & (cal.selector == sel)]
dd = dec[dec.source == src]
missing = [c[0] for c in C if not len(dd[(dd.cond == c[0]) & (dd.selector == sel)])]
if missing:   # decision.csv holds a condition only when all its outer folds exist; never draw a partial panel
    sys.exit(f"F5 {src}: decision.csv has no rows for {missing}; not drawn")
for cond, lab, col, mk, ls in C:
    s = d[(d.cond == cond) & (d.k == kb) & (d.level != "mean_z2")].copy()
    s["lv"] = s.level.astype(float); s = s.sort_values("lv")
    a.errorbar(s.lv, s.coverage, yerr=[s.coverage - s.lo, s.hi - s.coverage], color=col, marker=mk, ls=ls,
               ms=3, lw=1.0, capsize=1.5, label=lab)
    for ax, stat in ((b, "ordering_acc"), (c, "decided_share")):
        s = dd[(dd.cond == cond) & (dd.selector == sel) & (dd.statistic == stat)].sort_values("k")
        if not len(s):
            continue
        ax.fill_between(s.k, s.lo, s.hi, color=col, alpha=0.15, lw=0)
        ax.plot(s.k, s.value, color=col, marker=mk, ls=ls, ms=3)
a.plot([0.4, 1], [0.4, 1], color=style.INK, lw=0.8)
a.set_xlabel("nominal level"); a.set_ylabel("empirical coverage"); a.set_xlim(0.45, 1); a.set_ylim(0.1, 1.0)
a.set_title(f"(a) coverage, $k$={kb}", fontsize=style.MIN_PT)
for ax, yl, t in ((b, "pair-ordering accuracy", "(b) ordering"), (c, "share decided", "(c) decided pairs")):
    ax.set_xscale("log"); ax.set_xlabel("$k$ benchmarks run")
    ax.set_ylabel(yl); ax.set_title(t, fontsize=style.MIN_PT)
    ks = sorted(set(dd[dd.selector == sel].k))
    tk = [t_ for t_ in (1, 2, 5, 10, 20, 50, 100) if t_ <= max(ks)]
    ax.set_xticks(tk); ax.set_xticklabels([str(t_) for t_ in tk]); ax.minorticks_off()
b.set_ylim(0.5, 1.0); c.set_ylim(0, 1.0)
h, l = a.get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=2, frameon=False)
fig.savefig(f"{outdir}/F5_calibration_{src}.pdf"); fig.savefig(f"{outdir}/F5_calibration_{src}.png")
common.write_prov(outdir, f"F5_calibration_{src}", "fig5_calibration.py", [p1, p2])
