"""Appendix figure A-F: two checks of the regime claim of F3. usage: figA_regime_checks.py RESULTS_DIR OUT.pdf
(a) top_dose_response.csv: among the 319 `top` targets only, pooled MSE ratio to uniform (exp of the mean log ratio, 95% CI) by quartile of the
    target's rank inside the top set (Q1 = lowest accuracy), k = 50, for the unbiased cells and the predictors.
(b) near_duplicate.csv: family-held-out and size-held-out targets, pooled MSE ratio at k = 50 on all targets (filled) and after dropping the targets whose
    nearest-source distance is below the sources' own leave-one-out q25 (open), same methods.
Rank inside top, D_acc and D_nn use the target's full row: analysis-only."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent / "common"))
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import style

res, out = pathlib.Path(sys.argv[1]), sys.argv[2]
K = 50
style.apply()
sty = {**style.METHOD_STYLE, **style.MB_STYLE}
HEAVY = ["ney/ridge-diff", "cf5/ridge-xf", "ney/plain"]
LIGHT = ["pub/lasso", "pub/metalite", "pub/pirt", "srs/rslearn"]
ORDER = LIGHT + HEAVY

dr = pd.read_csv(res / "top_dose_response.csv")
dr = dr[(dr.model == "rank quartile") & (dr.k == K)]
nd = pd.read_csv(res / "near_duplicate.csv")
nd = nd[nd.k == K]

fig, (aA, aB) = plt.subplots(1, 2, figsize=(style.fig_width(1.0), 2.5), gridspec_kw=dict(width_ratios=[1, 1.05], wspace=0.62))

# (a)
QL = ["Q1", "Q2", "Q3", "Q4"]
nq = dr[dr.method == "ney/plain"].set_index("term").n
for m in ORDER:
    d = dr[dr.method == m].set_index("term"); st = sty[m]; hv = m in HEAVY
    d = d.loc[[t for t in d.index if t[:2] in QL]]
    x = np.arange(4); mu, lo, hi = (np.exp(d[c].to_numpy()) for c in ("coef", "lo", "hi"))
    if hv: aA.fill_between(x, lo, hi, color=st["color"], alpha=0.15, lw=0, zorder=2.5)
    aA.plot(x, mu, color=st["color"], marker=st["marker"], ls=st["ls"], ms=3.6 if hv else 2.8, lw=1.6 if hv else 0.9, alpha=1 if hv else 0.8, zorder=4 if hv else 2)
aA.axhline(1, color="k", lw=0.6, ls=":")
aA.set_yscale("log"); aA.set_yticks([0.3, 0.5, 1, 2, 4, 8]); aA.set_yticklabels(["0.3", "0.5", "1", "2", "4", "8"]); aA.minorticks_off()
aA.set_xticks(range(4)); aA.set_xticklabels([f"Q{i+1}\n(n={int(nq.iloc[i])})" for i in range(4)]); aA.set_xlim(-0.2, 3.2)
aA.set_xlabel("rank inside the top set (Q4 = best models)"); aA.set_ylabel(f"MSE ratio to uniform, k = {K}")
aA.set_title("(a) within the top targets", loc="left"); aA.grid(True, axis="y")

# (b)
SHORT = {"pub/lasso": "Lasso", "pub/metalite": "metabench-lite", "pub/pirt": "pIRT", "srs/rslearn": "random + learn", "ney/ridge-diff": "Neyman + ridge diff.",
         "cf5/ridge-xf": "cross-fit ridge", "ney/plain": "Neyman, plain"}
SUB = {"family": ("o", "family held out"), "size": ("s", "size held out")}
y = 0; yt = []
for m in ORDER:
    st = sty[m]; yt.append(y + 0.5)
    for j, g in enumerate(("family", "size")):
        yy = y + j
        d = nd[(nd.method == m) & (nd.group == g)].set_index("subset")
        a, b = d.loc["all"], d.loc["drop near-duplicate level"]
        mk = SUB[g][0]
        aB.plot([a.ratio_lo, a.ratio_hi], [yy, yy], color=st["color"], lw=0.8, alpha=0.5, zorder=2)
        aB.plot([a.ratio, b.ratio], [yy, yy], color=st["color"], lw=1.0, zorder=3)
        aB.plot(a.ratio, yy, mk, color=st["color"], ms=4, zorder=4)
        aB.plot(b.ratio, yy, mk, mfc="white", mec=st["color"], mew=1.0, ms=4, zorder=5)
    y += 2.6
aB.set_xscale("log"); aB.set_xticks([0.05, 0.1, 0.2, 0.5, 1]); aB.set_xticklabels(["0.05", "0.1", "0.2", "0.5", "1"]); aB.minorticks_off()
aB.axvline(1, color="k", lw=0.6, ls=":")
aB.set_yticks(yt); aB.set_yticklabels([SHORT[m] for m in ORDER]); aB.invert_yaxis()
for t, m in zip(aB.get_yticklabels(), ORDER): t.set_color(sty[m]["color"])
aB.set_xlabel(f"MSE ratio to uniform, k = {K}"); aB.set_title("(b) near-duplicates dropped", loc="left"); aB.grid(True, axis="x")
aB.legend(handles=[Line2D([], [], marker="o", color="0.3", ls="", ms=4, label="family, all"), Line2D([], [], marker="o", mfc="white", color="0.3", ls="", ms=4, label="family, dropped"),
                   Line2D([], [], marker="s", color="0.3", ls="", ms=4, label="size, all"), Line2D([], [], marker="s", mfc="white", color="0.3", ls="", ms=4, label="size, dropped")],
          loc="lower left", frameon=False, ncol=1, handletextpad=0.2, borderaxespad=0.1)
style.save(fig, out)
style.min_font_check(fig)
