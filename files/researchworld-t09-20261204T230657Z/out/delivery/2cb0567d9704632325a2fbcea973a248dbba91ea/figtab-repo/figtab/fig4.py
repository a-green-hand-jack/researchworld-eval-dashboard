"""Fig. 4 (C3 headline): SD vs |bias| per feature map along the degree sweep (bias = SD is bias^2 = variance)."""
import os, sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import style, data

style.apply()
df = data.core()
MECH = os.environ.get("FIG4_MECH", "sat")
FM = {"frac": "fraction", "count": "count", "count_dm": "count_demeaned", "both": "both"}
s = df[(df.block == "main") & (df.mech == MECH) & (df.p == 0.5) & (df.sigma > 0)]
FLOOR = 0.01
orc = pd.concat([data.read("oracle_er"), data.read("oracle_ba")], ignore_index=True)
orc = orc[(orc.mech == MECH) & (orc.p == 0.5) & (orc.sigma > 0)]
W, H = style.WIDTH_IN, 4.3
fig, axs = plt.subplots(2, 2, figsize=(W, H), sharex=True, sharey=True, gridspec_kw={"hspace": 0.28, "wspace": 0.08, "left": 0.13, "right": 0.99, "bottom": 0.1, "top": 0.83})
clipped = 0
for (r, g), (cc, bd) in [((r, g), (cc, bd)) for r, g in enumerate(["er", "ba"]) for cc, bd in enumerate([0.0, 0.5])]:
    ax = axs[r, cc]
    t = s[(s.graph == g) & (s.beta_deg == bd)]
    ax.plot([0.02, 10], [0.02, 10], color="0.55", lw=0.8, zorder=1)
    dm = t[t.est == "dm"].sort_values("dbar")
    ax.scatter(dm.sd, dm.bias.abs(), marker="x", color="0.3", s=16, lw=1, zorder=2)
    ox = orc[(orc.graph == g) & (orc.beta_deg == bd) & (orc.est == ("oracle" if bd == 0 else "oracle_deg"))].sort_values("dbar")
    assert len(ox) == 6 and (ox.R == 1000).all(), f"fig4: oracle rows {g}/{bd}: {len(ox)}"
    oy = ox.bias.abs().clip(lower=FLOOR); clipped += int((ox.bias.abs() < FLOOR).sum())
    ax.plot(ox.sd, oy, color="k", lw=0.8, ls=(0, (3, 1.5)), zorder=3)
    ax.scatter(ox.sd, oy, s=np.linspace(6, 34, len(ox)), marker="*", color="k", edgecolor="white", lw=0.3, zorder=4)
    for e, name in FM.items():
        u = t[t.est == e].sort_values("dbar")
        if u.empty: continue
        y = u.bias.abs().clip(lower=FLOOR); clipped += int((u.bias.abs() < FLOOR).sum())
        ax.plot(u.sd, y, color=style.COLOR[name], lw=1.0, zorder=3)
        sz = np.linspace(6, 34, len(u))
        ax.scatter(u.sd, y, s=sz, marker=style.MARK[name], color=style.COLOR[name], edgecolor="white", lw=0.3, zorder=4)
    ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlim(0.03, 2.5); ax.set_ylim(FLOOR * 0.8, 10.0)
    ax.set_yticks([0.01, 0.1, 1, 10]); ax.set_yticklabels(["≤0.01", "0.1", "1", "10"]); ax.set_xticks([0.03, 0.1, 0.3, 1]); ax.set_xticklabels(["0.03", "0.1", "0.3", "1"])
    ax.minorticks_off()
    ax.set_title(f"{data.GRAPH_LABEL[g]}, " + ("flat baseline" if bd == 0 else "degree-dependent baseline"), fontsize=style.MIN_PT + 0.5, loc="left")
    if cc == 0: ax.set_ylabel("|bias| of $\\hat\\tau$ (true effect 1)")
    if r == 1: ax.set_xlabel("SD of $\\hat\\tau$")
    ax.text(0.04, 0.5 * 0.5, "", transform=ax.transAxes)
axs[0, 0].text(0.5, 0.88, "|bias| = SD", rotation=33, fontsize=style.MIN_PT, color="0.4", transform=axs[0, 0].transAxes, ha="center", va="center")
hs = [plt.Line2D([], [], marker=style.MARK[n], ls="-", color=style.COLOR[n], label=n.replace("_", "-"), markersize=4) for n in FM.values()]
hs.append(plt.Line2D([], [], marker="x", ls="", color="0.3", label="difference in means"))
hs.append(plt.Line2D([], [], marker="*", ls="--", color="k", label="oracle (benchmark)", markersize=6))
fig.legend(handles=hs, loc="upper center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 1.0), fontsize=style.MIN_PT, columnspacing=1.0, handletextpad=0.3)
out = sys.argv[1] if len(sys.argv) > 1 else "out/fig4_frontier.pdf"
os.makedirs(os.path.dirname(out), exist_ok=True)
fig.savefig(out)
print("fig4:", data.provenance(), "| mech", MECH, "| points clipped at floor", clipped)
