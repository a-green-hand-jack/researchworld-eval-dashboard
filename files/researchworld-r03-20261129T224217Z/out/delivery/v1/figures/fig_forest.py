"""fig_forest (claims C1, C5): the 24 pre-declared primary paired comparisons, RMSE difference with 95% bootstrap CI
over test models; filled = Holm-adjusted p < 0.05 over the 24. Reads paired.csv (family == primary)."""
import os, sys
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style, common

W, H = style.apply("full", aspect=0.62)
p = common.read("paired.csv"); p = p[p.family == "primary"].copy()
SET = {"A dense": "A", "B sparse": "B", "group-transfer (A)": "A groups"}
def lab(x):
    if x.id == "selection": return f"{SET[x.setting]}, $k$={x.k}"
    if x.id == "cost": return f"cost {x.contrast.split('budget ')[1].split(' x')[0]}$\\times$"
    return f"{SET[x.setting]}, $k$={x.k}, {x.comparator}"
p["lab"] = p.apply(lab, axis=1)
fig, (a, b) = plt.subplots(1, 2, figsize=(W, H), gridspec_kw=dict(wspace=0.85))
def draw(ax, d, col, title):
    d = d.reset_index(drop=True); y = -np.arange(len(d))
    for yi, x in zip(y, d.itertuples()):
        ax.plot([x.ci_lo, x.ci_hi], [yi, yi], color=col, lw=1.0)
        ax.plot(x.diff_rmse, yi, "o", ms=3.5, color=col, mfc=col if x.p_holm < 0.05 else "white")
    ax.axvline(0, color="k", lw=0.6); ax.set_yticks(y); ax.set_yticklabels(d.lab)
    ax.set_title(title, loc="left", fontsize=8); ax.set_ylim(y.min() - 0.7, 0.7)
sel = p[p.id.isin(["selection", "cost"])].copy()
draw(a, sel, "#0072B2", "(a) greedy $-$ random;\ncost-aware $-$ greedy")
a.set_xlabel("RMSE difference")
inf = p[p.id == "inference"].copy()
inf["comparator"] = inf.comparator.astype(str)
draw(b, inf, "#009E73", "(b) FA $-$ other inference\n(greedy set)")
b.set_xlabel("RMSE difference")
style.save(fig, os.path.join(os.path.dirname(os.path.abspath(__file__)), "fig_forest.pdf"))
print(sel[["lab", "diff_rmse", "p_holm"]].head(3).to_string(), "|", inf.lab.iloc[0])
