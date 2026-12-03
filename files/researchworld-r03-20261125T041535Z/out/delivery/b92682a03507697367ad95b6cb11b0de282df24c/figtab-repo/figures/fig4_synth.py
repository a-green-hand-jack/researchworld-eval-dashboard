"""F4: synthetic checks.  Run: python3 fig4_synth.py <results_dir> <outdir>

(a) T1 check: mean predicted vs mean empirical test MSE for known (B, D) (synth_t1.csv; bars = Monte-Carlo s.e.),
(b) fitted exponents of the needed k (k*_0.9, right-censored at 32; Tobit estimator, headline) on the synthetic grid
(synth_exponents.csv; CI = bootstrap over replicates). Terms: log r, log nu, coherence, gamma (spectrum decay), log M.
Shown for random and greedy A-opt. selection, with known and estimated parameters; log M exists for estimated only.
"""
import sys
import matplotlib.pyplot as plt
import numpy as np
import style, common

resdir, outdir = sys.argv[1], sys.argv[2]
style.apply()
t1, p1 = common.load(resdir, "synth_t1.csv")
ex, p2 = common.load(resdir, "synth_exponents.csv")
W = style.FULL
fig = plt.figure(figsize=(W, 2.5))
a = fig.add_axes([0.55 / W, 0.36, 1.9 / W, 0.52]); b = fig.add_axes([3.55 / W, 0.36, 1.85 / W, 0.52])
SEL = [("random", "random", style.COLORS["orange"], "s"), ("greedyA", "greedy A-opt.", style.COLORS["blue"], "o")]
for sel, lab, col, mk in SEL:
    d = t1[t1.selector == sel]
    a.errorbar(d.mean_pred, d.mean_emp, yerr=d.mc_se, fmt=mk, color=col, ms=3, lw=0.8, label=lab, alpha=0.9)
lim = [min(t1.mean_pred.min(), t1.mean_emp.min()) * 0.8, max(t1.mean_pred.max(), t1.mean_emp.max()) * 1.2]
a.plot(lim, lim, color=style.INK, lw=0.8); a.set_xscale("log"); a.set_yscale("log"); a.set_xlim(lim); a.set_ylim(lim)
a.set_xticks([1, 10]); a.set_xticklabels(["1", "10"]); a.set_yticks([1, 10]); a.set_yticklabels(["1", "10"]); a.minorticks_off()
a.set_xlabel("predicted MSE (formula)"); a.set_ylabel("empirical MSE")
a.set_title("(a) known $(B,D)$", fontsize=style.MIN_PT + 1)
a.legend(frameon=False, loc="upper left", fontsize=style.MIN_PT)
TERMS = [("log r", r"$\log r$"), ("log nu", r"$\log \nu$"), ("coh", "coherence"), ("gamma", r"$\gamma$"), ("log M", r"$\log M$")]
ypos = np.arange(len(TERMS))[::-1]
offs = {("random", "estimated"): 0.27, ("random", "known params"): 0.09, ("greedyA", "estimated"): -0.09, ("greedyA", "known params"): -0.27}
for sel, lab, col, mk in SEL:
    for hist, hl in (("estimated", "est."), ("known params", "known")):
        for i, (t, _) in enumerate(TERMS):
            r_ = ex[(ex.selector == sel) & (ex.history == hist) & (ex.estimator == "tobit") & (ex.term == t)]
            if not len(r_):
                continue
            r_ = r_.iloc[0]
            b.errorbar([r_.coef], [ypos[i] + offs[(sel, hist)]], xerr=[[r_.coef - r_.lo], [r_.hi - r_.coef]], fmt=mk, color=col,
                       mfc=col if hist == "estimated" else "white", ms=3.2, lw=1.0, capsize=1.2)
b.axvline(0, color=style.INK, lw=0.8); b.set_ylim(-0.6, len(TERMS) - 0.4)
b.set_yticks(ypos); b.set_yticklabels([x[1] for x in TERMS]); b.grid(axis="y", visible=False)
b.set_xlabel("exponent of needed $k$ on the term")
b.set_title("(b) scaling of needed $k$", fontsize=style.MIN_PT + 1)
from matplotlib.lines import Line2D
h = [Line2D([], [], marker="s", color=style.COLORS["orange"], ls="none", ms=3.2),
     Line2D([], [], marker="o", color=style.COLORS["blue"], ls="none", ms=3.2),
     Line2D([], [], marker="o", color=style.INK, mfc=style.INK, ls="none", ms=3.2),
     Line2D([], [], marker="o", color=style.INK, mfc="white", ls="none", ms=3.2)]
fig.legend(h, ["random", "greedy A-opt.", "estimated $(B,D)$", "known $(B,D)$"], loc="lower center", ncol=4, frameon=False,
           bbox_to_anchor=(0.5, -0.01), columnspacing=1.0, handletextpad=0.3)
fig.savefig(f"{outdir}/F4_synth.pdf"); fig.savefig(f"{outdir}/F4_synth.png")
common.write_prov(outdir, "F4_synth", "fig4_synth.py", [p1, p2])
