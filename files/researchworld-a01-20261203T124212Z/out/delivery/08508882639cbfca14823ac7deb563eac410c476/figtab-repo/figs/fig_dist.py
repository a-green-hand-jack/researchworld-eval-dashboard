"""Figure 2 (E3): per-target minimum breadth and minimum depth under each rule.
Usage: python3 fig_dist.py EXP_DIR OUTDIR [main|all] [CAP]
Targets: the common set of 30 models at positions 2..31 of the mean ranking, identical for every rule (a model already
first under a rule counts with breadth 0 / depth 0).  Breadth = fewest tasks that must be raised for first place to be
reachable; depth = least total points added (linear cost, no limit on tasks).  Dot = median over targets, thick bar =
interquartile range, whiskers = bootstrap 95% CI of the median (2000 resamples over targets, seed 0).
Rows: HELM-MMLU at ceiling 100 and at the best observed score per task, Open LLM Leaderboard at ceiling 100 (CAP argument
is the ceiling of the first and third row)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import matplotlib.ticker
exp, out = sys.argv[1:3]
which = sys.argv[3] if len(sys.argv) > 3 else "main"
cap = sys.argv[4] if len(sys.argv) > 4 else "100"
rules = RULES if which == "main" else RULES_ALL
style()
PANELS = [("helm", cap), ("helm", "best"), ("olb", cap)]
CAPNAME = {"100": "ceiling 100", "best": "ceiling = best observed score"}
fig, ax = plt.subplots(3, 2, figsize=(TEXTWIDTH, 5.4), sharey="row", gridspec_kw=dict(hspace=0.6, wspace=0.08, width_ratios=[1, 1]))
meta = {"cap": cap, "target_set": "positions 2..31 of the mean ranking (30 models)", "panels": {}}
files = []
for r_, (ds, cp) in enumerate(PANELS):
    cost, br, m = per_target(exp, ds, cp)
    files.append(f"main_{ds}_{cp}.csv")
    R = [r for r in rules if r in cost.columns]
    mm = 57 if ds == "helm" else 6
    key = f"{ds}_{cp}"
    meta["panels"][key] = {"n_targets": len(cost), "m": mm, "rules": {}}
    for col, (tab, lab) in enumerate([(br, "min. breadth (tasks raised)"), (cost, "min. depth (points added)")]):
        a = ax[r_, col]
        for i, r in enumerate(R):
            x = tab[r].values.astype(float)
            assert np.isfinite(x).all(), (ds, r)
            q1, med, q3 = np.percentile(x, [25, 50, 75]); lo, hi = boot_median_ci(x)
            a.plot([q1, q3], [i, i], color=COLOR[r], lw=5, alpha=0.45, solid_capstyle="butt")
            a.errorbar([med], [i], xerr=[[med - lo], [hi - med]], color=INK, lw=0.8, capsize=2, zorder=3)
            a.plot([med], [i], marker=MARK[r], color=COLOR[r], mec=INK, mew=0.5, ms=5, zorder=4, ls="none")
            meta["panels"][key]["rules"].setdefault(r, {})["breadth" if col == 0 else "depth"] = dict(
                median=med, q25=q1, q75=q3, ci95=[lo, hi], n_zero=int((x == 0).sum()))
        a.set_ylim(len(R) - 0.5, -0.5); a.grid(axis="y", visible=False)
        a.set_yticks(range(len(R))); a.set_yticklabels([NAME[r] for r in R])
        if col == 1: a.tick_params(labelleft=False, left=False)
        if col == 0:
            a.axvline(mm // 2 + 1, color=INK2, ls=(0, (4, 3)), lw=0.8)
            a.set_xlim(-0.5 if ds == "olb" else -2, mm + (0.5 if ds == "olb" else 2))
            a.set_title(f"{DSNAME[ds]} ($m{{=}}{mm}$), {CAPNAME[cp]}", loc="left", x=-0.45)
            if ds == "olb": a.set_xticks(range(0, 7))
            a.text(mm // 2 + 1 + (0.06 if ds == "olb" else 0.6), len(R) - 0.95, "$\\lfloor m/2\\rfloor{+}1$", fontsize=MIN_PT, color=INK2, va="bottom", ha="left")
        else:
            a.set_xscale("log"); a.set_xticks([1, 3, 10, 30, 100, 300] if ds == "helm" else [1, 3, 10, 30])
            a.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
            a.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
        a.set_xlabel(lab)
save(fig, out, "fig_dist" if (which, cap) == ("main", "100") else f"fig_dist_{which}_{cap}", {**meta, **provenance(exp, files)})
