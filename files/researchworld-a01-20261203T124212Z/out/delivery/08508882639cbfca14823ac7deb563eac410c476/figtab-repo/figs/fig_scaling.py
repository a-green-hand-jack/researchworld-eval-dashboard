"""Figure 3 (E5): minimum breadth and cost against the number of tasks m (random task subsets of HELM-MMLU).
Usage: python3 fig_scaling.py EXP_DIR OUTDIR
Reads results/scaling_helm.csv: for each m in {3,5,9,15,25,40}, 20 random subsets of m subjects (seeded by experiment-repo),
targets at positions 2..10 of each rule's own ranking on the subset (`pos` 1..9, 0-based), 180 (subset, target) cases per (m, rule), ceiling 100.
Panels: (a) breadth, (b) breadth / m, (c) cost (points added, linear).
Marker = median over the cases, bar = interquartile range; rules are dodged horizontally by a few percent."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
exp, out = sys.argv[1:3]
style()
s = pd.read_csv(res(exp, "scaling_helm.csv"))
assert s.feasible.all()
fig, axs = plt.subplots(2, 2, figsize=(TEXTWIDTH, 4.5), gridspec_kw=dict(wspace=0.3, hspace=0.45))
ax = axs[0]; ac = axs[1, 0]; axs[1, 1].axis("off")
Ms = sorted(s.m.unique()); meta = {"m": [int(x) for x in Ms], "cases_per_cell": int(s.groupby(["m", "rule"]).size().iloc[0]), "rules": {}}
for i, r in enumerate(RULES):
    d = s[s.rule == r]
    q = np.array([np.percentile(d[d.m == m].min_breadth, [25, 50, 75]) for m in Ms])
    qc = np.array([np.percentile(d[d.m == m].cost, [25, 50, 75]) for m in Ms])
    meta["rules"][r] = {"q25": q[:, 0], "median": q[:, 1], "q75": q[:, 2], "cost_q25": qc[:, 0], "cost_median": qc[:, 1], "cost_q75": qc[:, 2]}
    x = np.array(Ms) * 1.045 ** (i - 3)          # small horizontal dodge so coinciding rules stay visible
    for a, div in [(ax[0], 1.0), (ax[1], np.array(Ms, float))]:
        a.errorbar(x, q[:, 1] / div, yerr=[(q[:, 1] - q[:, 0]) / div, (q[:, 2] - q[:, 1]) / div], color=COLOR[r], lw=1.0,
                   elinewidth=0.7, capsize=0, marker=MARK[r], ms=3.5, label=NAME[r], alpha=0.95)
    ac.errorbar(x, qc[:, 1], yerr=[qc[:, 1] - qc[:, 0], qc[:, 2] - qc[:, 1]], color=COLOR[r], lw=1.0, elinewidth=0.7, capsize=0,
                marker=MARK[r], ms=3.5, alpha=0.95)
mf = np.array(Ms); maj = mf // 2 + 1
ax[0].plot(Ms, maj, color=INK2, ls=(0, (4, 3)), lw=0.9, label="$\\lfloor m/2\\rfloor{+}1$")
ax[1].plot(Ms, maj / mf, color=INK2, ls=(0, (4, 3)), lw=0.9)
for a in [*ax, ac]:
    a.set_xscale("log"); a.set_xticks(Ms); a.set_xticklabels([str(m) for m in Ms]); a.minorticks_off()
    a.set_xlabel("number of tasks in the leaderboard, $m$")
ax[0].set_yscale("log"); ax[0].set_yticks([1, 2, 5, 10, 20]); ax[0].set_yticklabels(["1", "2", "5", "10", "20"])
ax[0].set_ylabel("median minimum breadth (tasks)"); ax[1].set_ylabel("minimum breadth / $m$"); ax[1].set_ylim(0, 0.8)
ac.set_yscale("log"); ac.set_ylabel("median cost (points added)"); ac.set_title("(c) points that must be added", loc="left")
ax[0].set_title("(a) tasks that must be raised", loc="left"); ax[1].set_title("(b) as a share of all tasks", loc="left")
h, l = ax[0].get_legend_handles_labels()
axs[1, 1].legend(h, l, loc="center left", ncol=1, frameon=False, handlelength=1.8)
save(fig, out, "fig_scaling", {**meta, **provenance(exp, ["scaling_helm.csv"])})
