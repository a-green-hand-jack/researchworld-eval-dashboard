"""Fig. 2 (claims C1, C2, C5): price maps over the top-30 targets.
(a) HELM frontier D(k) at B=20; (b) HELM price vs boost budget B; (c) OLLB sub-task board, price vs B;
(d) targeting multiplier uniform/targeted depth at B=20, HELM and OLLB sub-tasks.
Median and quartiles over targets not already first under the rule; an infeasible target counts as infinite price, so a curve
starts where more than half of the targets can reach first place. Inputs: e3_helm.csv, e1_helm.csv, e1_olb_fine.csv.
Usage: fig2_price_map.py OUT_DIR [RESULTS_DIR]"""
import sys, os, json
import numpy as np, pandas as pd
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import style; from style import *
from data import *

out = sys.argv[1]; res = results_dir(sys.argv[2] if len(sys.argv) > 2 else None)
e1h = rd(res, "e1_helm.csv"); e1h = e1h[e1h.off_rank <= 30]
e1o = rd(res, "e1_olb_fine.csv"); e3h = with_rank(rd(res, "e3_helm.csv"), e1h)
SHOW = ["mean", "median", "plurality", "borda", "min"]
BA = 20.0

def band(ax, x, vals_by_x, rule):
    """Median and quartiles of the price among targets that can reach first place at that x."""
    x = np.asarray(x, float); med, lo, hi = [], [], []
    for v in vals_by_x:
        v = np.asarray(v, float); v = v[np.isfinite(v)]
        q = np.quantile(v, [.25, .5, .75]) if len(v) >= 5 else [np.nan] * 3
        lo.append(q[0]); med.append(q[1]); hi.append(q[2])
    lo, med, hi = map(np.array, (lo, med, hi)); ok = np.isfinite(med)
    ax.plot(x[ok], med[ok], **sty(rule, marker=False))
    ax.fill_between(x[ok], lo[ok], hi[ok], color=RULES[rule][1], alpha=0.13, lw=0)

def fracs(ax, x, flags_by_x, rule):
    ax.plot(x, [np.mean(f) for f in flags_by_x], **sty(rule, marker=False))

fig = plt.figure(figsize=(FULL, 2.6), layout="constrained")
gs = fig.add_gridspec(2, 4, height_ratios=[3, 1.15], width_ratios=[1, 1, 1, 0.9])
axs = [fig.add_subplot(gs[0, i]) for i in range(3)]; fx = [fig.add_subplot(gs[1, i], sharex=axs[i]) for i in range(3)]
axd = fig.add_subplot(gs[:, 3])
d = e3h[(e3h.B == BA) & (e3h.own_rank > 1)]
for r in SHOW:
    g = d[d.rule == r]; ks = sorted(g.k.unique())
    band(axs[0], ks, [g[g.k == k].depth.values for k in ks], r); fracs(fx[0], ks, [np.isfinite(g[g.k == k].depth.values) for k in ks], r)
axs[0].set_ylabel("least total boost (points)"); axs[0].set_title("HELM, $B{=}20$", fontsize=FS)
fx[0].set_xlabel(r"tasks boosted, $k$ ($m{=}57$)")
axs[0].set_xscale("log"); axs[0].set_xticks([1, 3, 10, 30]); axs[0].set_xticklabels(["1", "3", "10", "30"]); axs[0].set_xlim(1, 57)
for i, (e1, ttl) in enumerate([(e1h, "HELM"), (e1o, "OLLB, 37 sub-tasks")], start=1):
    d = e1[e1.own_rank > 1].copy(); d["dm"] = np.where(d.feas, d.depth_min, np.inf); Bs = sorted(d.B.unique())
    for r in SHOW:
        g = d[d.rule == r]
        band(axs[i], Bs, [g[g.B == b].dm.values for b in Bs], r); fracs(fx[i], Bs, [g[g.B == b].feas.values for b in Bs], r)
    axs[i].set_title(ttl, fontsize=FS); fx[i].set_xlabel(r"boost budget per task, $B$ (points)")
    axs[i].set_xscale("log"); axs[i].set_xticks([2, 5, 10, 20, 50, 100]); axs[i].set_xticklabels(["2", "5", "10", "20", "50", "100"])
for a_ in axs:
    a_.set_yscale("log"); a_.set_yticks([1, 10, 100, 1000]); a_.set_yticklabels(["1", "10", "100", "1000"]); a_.set_ylim(0.1, 2000); plt.setp(a_.get_xticklabels(), visible=False)
    a_.tick_params(labelbottom=False)
for a_ in fx:
    a_.set_ylim(-0.05, 1.05); a_.set_yticks([0, 0.5, 1]); a_.set_yticklabels(["0", ".5", "1"])
fx[0].set_ylabel("feasible share")
# (d) targeting multiplier
ax = axd; rows = []
for j, (e1, nm, mk) in enumerate([(e1h, "HELM", "o"), (e1o, "OLLB", "s")]):
    d = e1[(e1.B == BA) & (e1.own_rank > 1) & e1.feas & np.isfinite(e1.uniform_depth) & (e1.depth_min > 1e-3)]
    for i, r in enumerate(SHOW):
        g = d[d.rule == r]; mult = (g.uniform_depth / g.depth_min).values
        if len(mult) < 5: continue
        q = np.quantile(mult, [.25, .5, .75]); y = i + (j - 0.5) * 0.3
        ax.plot([q[0], q[2]], [y, y], color=RULES[r][1], lw=1.1); ax.plot(q[1], y, marker=mk, color=RULES[r][1], mfc=RULES[r][1] if j == 0 else "white", ms=3.8, ls="none")
        rows.append(dict(board=nm, rule=r, n=len(mult), q25=q[0], median=q[1], q75=q[2]))
ax.set_xscale("log"); ax.set_yticks(range(len(SHOW))); ax.set_yticklabels([rl(r) for r in SHOW]); ax.invert_yaxis()
ax.set_xlabel("targeting multiplier, $B{=}20$"); ax.set_title("uniform / targeted price", fontsize=FS, pad=8); ax.grid(axis="y", lw=0)
ax.plot([], [], ls="none", marker="o", color="0.3", label="HELM", ms=3.8); ax.plot([], [], ls="none", marker="s", mfc="white", color="0.3", label="OLLB", ms=3.8)
ax.legend(loc="center left", bbox_to_anchor=(0.0, 0.5), handletextpad=0.2, borderpad=0.1)
for a_, s in zip(axs + [axd], "abcd"): panel_label(a_, "(%s)" % s, dx=-0.02, dy=1.1 if s == "d" else 1.04)
h = [plt.Line2D([], [], **sty(r, marker=False)) for r in SHOW]
fig.legend(h, [rl(r) for r in SHOW], loc="outside lower center", ncol=len(SHOW), handlelength=2.2, columnspacing=1.6)
save(fig, os.path.join(out, "fig2_price_map.pdf"))
pd.DataFrame(rows).to_csv(os.path.join(out, "fig2_multiplier.csv"), index=False)
json.dump({"B_panel_a_d": BA, "targets": "top-30 official, own_rank>1 under the rule", **provenance(res)}, open(os.path.join(out, "fig2_price_map.json"), "w"), indent=1)
