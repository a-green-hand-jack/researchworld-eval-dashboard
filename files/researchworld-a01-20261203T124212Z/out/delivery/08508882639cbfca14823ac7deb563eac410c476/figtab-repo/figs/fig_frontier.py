"""Figure 1 (E2): cost-to-first frontier.  Usage: python3 fig_frontier.py EXP_DIR OUTDIR [RULES_SET main|all] [CAP]
Targets: the common set of 30 models at positions 2..31 of the mean ranking, the same for every rule (a model that is
already first under a rule has cost 0).  Top row: median over those 30 targets of the minimum total points that make the
target first using at most k tasks (log axis; no point where the median target cannot reach first place with k tasks).
Bottom row: share of the 30 targets that can reach first place with at most k tasks."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import matplotlib.ticker
exp, out = sys.argv[1:3]
which = sys.argv[3] if len(sys.argv) > 3 else "main"
cap = sys.argv[4] if len(sys.argv) > 4 else "100"
rules = RULES if which == "main" else RULES_ALL
style()
GRID = {"helm": [1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 57], "olb": [1, 2, 3, 4, 6]}
fig, ax = plt.subplots(2, 2, figsize=(TEXTWIDTH, 3.9), sharex="col", gridspec_kw=dict(height_ratios=[2.2, 1], hspace=0.12, wspace=0.28))
meta = {"cap": cap, "target_set": "positions 2..31 of the mean ranking (30 models)", "panels": {}}
files = []
for c, ds in enumerate(["helm", "olb"]):
    G = GRID[ds]
    F, cost, br = frontier_per_target(exp, ds, cap, G)
    files += [f"main_{ds}_{cap}.csv", f"frontier_{ds}_{cap}.csv"]
    nan = {r: int(np.isnan(F[r]).sum()) for r in rules if r in F}
    assert sum(nan.values()) == 0, nan
    a, b = ax[0, c], ax[1, c]
    meta["panels"][ds] = {"n_targets": len(cost), "grid_k": G, "rules": {}}
    for r in rules:
        if r not in F: continue
        med = np.median(F[r], axis=0); share = np.isfinite(F[r]).mean(0)
        ok = np.isfinite(med) & (med > 0)
        a.plot(np.array(G)[ok], med[ok], color=COLOR[r], marker=MARK[r], ms=3.5, lw=1.2, label=NAME[r])
        b.plot(G, share, color=COLOR[r], marker=MARK[r], ms=3, lw=1.0, alpha=0.95)
        meta["panels"][ds]["rules"][r] = {"median_cost": med.tolist(), "share_reachable": share.tolist(),
                                          "n_already_first": int((cost[r] == 0).sum())}
    a.set_yscale("log"); a.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
    a.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter()); a.set_yticks([30, 100, 300] if ds == "helm" else [3, 10, 30]); a.set_title(f"{DSNAME[ds]} ($m{{=}}{G[-1] if ds=='helm' else 6}$, 30 targets)", loc="left")
    b.set_xscale("log" if ds == "helm" else "linear")
    b.set_xticks(G if ds == "olb" else [1, 2, 4, 8, 16, 32, 57]); b.set_xticklabels([str(g) for g in (G if ds == "olb" else [1, 2, 4, 8, 16, 32, 57])])
    b.minorticks_off(); b.set_ylim(-0.04, 1.04); b.set_yticks([0, 0.5, 1])
    b.set_xlabel("tasks allowed to be raised, $k$")
    if c == 0:
        a.set_ylabel("median points added to be first"); b.set_ylabel("share of targets\nthat can reach first")
    a.tick_params(labelbottom=False)
h, l = ax[0, 0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, -0.07 - 0.06 * (-(-len(l) // 4) - 2)), handlelength=1.8, columnspacing=1.2)
save(fig, out, f"fig_frontier_{which}_{cap}" if (which, cap) != ("main", "100") else "fig_frontier", {**meta, **provenance(exp, files)})
