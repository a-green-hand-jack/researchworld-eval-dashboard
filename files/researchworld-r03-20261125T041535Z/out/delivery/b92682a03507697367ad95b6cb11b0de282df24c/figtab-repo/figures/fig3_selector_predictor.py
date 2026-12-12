"""F3: selector vs predictor.  Run: python3 fig3_selector_predictor.py <results_dir> <outdir> [source] [cond]

(a) E(k) of four predictors under the greedy A-opt. selector (curves.csv);
(b,c) x axis: paired difference E(selector) - E(greedy A-opt.) at k=KS[0], KS[1] for two predictors
(selector_diffs.csv: positive = greedy A-opt. better; 95 % CI from the organisation bootstrap with
shared weights; marginal, no multiplicity correction).
"""
import sys
import matplotlib.pyplot as plt
import numpy as np
import style, common

resdir, outdir = sys.argv[1], sys.argv[2]
src = sys.argv[3] if len(sys.argv) > 3 else "mteb"
cond = sys.argv[4] if len(sys.argv) > 4 else "lofo"
KS = (2, 16)
style.apply()
cur, p1 = common.load(resdir, "curves.csv")
dif, p2 = common.load(resdir, "selector_diffs.csv")
dif = common.norm_source(dif)
PRED = [("factor", "factor", style.COLORS["blue"], "o", "-"),
        ("softimpute", "soft-impute", style.COLORS["orange"], "s", "--"),
        ("knn", "kNN", style.COLORS["aqua"], "^", "-."),
        ("ridge", "ridge", style.COLORS["yellow"], "D", ":")]
SELNAME = {"random": "random", "stratified": "stratified random", "maxvar": "max-variance",
           "qr": "pivoted QR", "greedyMI": "greedy log-det", "wrapper": "wrapper-CV greedy"}
fig = plt.figure(figsize=(style.FULL, 2.2))
W = style.FULL
def box(x0, w):   # inches -> figure fractions
    return [x0 / W, 0.36, w / W, 0.52]
ax = fig.add_axes(box(0.55, 1.5))
d = cur[(cur.source == src) & (cur.cond == cond) & (cur.selector == "greedyA")]
for pr, lab, col, mk, ls in PRED:
    s = d[d.predictor == pr].sort_values("k")
    s = s[s.ridge_fallback_share.fillna(0) == 0]   # ridge falls back to the zero predictor where history rows are too few
    ax.plot(s.k, s.E, color=col, marker=mk, ls=ls, ms=3, label=lab)
ax.set_xscale("log"); ax.set_xlabel("$k$"); ax.set_ylabel("std. RMSE")
ax.set_ylim(0.15, None)
tk = [t_ for t_ in (1, 2, 5, 10, 20, 50, 100) if t_ <= d.k.max() * 1.3]
ax.set_xticks(tk); ax.set_xticklabels([str(t_) for t_ in tk]); ax.minorticks_off()
ax.set_xlim(0.8, None)
ax.set_title("(a) predictors", fontsize=style.MIN_PT + 1)
ah, al = ax.get_legend_handles_labels()
fig.legend(ah, al, loc="lower left", ncol=2, frameon=False, bbox_to_anchor=(0.0, -0.02), fontsize=style.MIN_PT, handlelength=1.6, columnspacing=1.0)
sels = list(SELNAME)
ypos = np.arange(len(sels))[::-1]
axes = []
for i, k in enumerate(KS):
    a = fig.add_axes(box([3.1, 4.35][i], 1.05)); axes.append(a)
    for j, (pr, lab, col, mk, ls) in enumerate(PRED[:2]):
        x = []; lo = []; hi = []
        for sel in sels:
            r = dif[(dif.source == src) & (dif.cond == cond) & (dif.predictor == pr) & (dif.k == k)
                    & (dif.contrast == f"{sel} - greedyA")].iloc[0]
            x.append(r["diff"]); lo.append(r.lo); hi.append(r.hi)
        y = ypos + (0.14 if j == 0 else -0.14)
        a.errorbar(x, y, xerr=[np.array(x) - lo, np.array(hi) - x], fmt=mk, color=col, ms=3.5, lw=1.0,
                   capsize=1.5, label=lab)
    a.axvline(0, color=style.INK, lw=0.8)
    a.set_yticks(ypos); a.set_yticklabels(sels if i == 0 else [])
    if i == 0:
        a.set_yticklabels([SELNAME[s] for s in sels])
    a.set_xlabel(r"$\Delta$ std. RMSE", fontsize=style.MIN_PT)
    a.set_title(f"({'bc'[i]}) $k$={k}", fontsize=style.MIN_PT)
    a.grid(axis="y", visible=False)
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, [f"{x} predictor" for x in l], loc="lower center", ncol=2, frameon=False, bbox_to_anchor=(0.7, -0.02))
fig.text(0.7, 0.12, r"$\Delta$ = E(selector) $-$ E(greedy A-opt.); $>0$: greedy A-opt. better", ha="center", fontsize=style.MIN_PT, color=style.INK2)
fig.savefig(f"{outdir}/F3_selector_predictor_{src}.pdf"); fig.savefig(f"{outdir}/F3_selector_predictor_{src}.png")
common.write_prov(outdir, f"F3_selector_predictor_{src}", "fig3_selector_predictor.py", [p1, p2])
