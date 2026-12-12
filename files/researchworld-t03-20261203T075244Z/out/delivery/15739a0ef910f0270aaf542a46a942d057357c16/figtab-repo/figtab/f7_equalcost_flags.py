"""F7: what to do with a few extra runs. (a,b) equal cost: one run at budget 3m vs the mean of 3 runs at m; (c,d) can r
repeated runs flag a failure without the exact value?

Reads results/e4_equalcost_instances_<ds>.parquet (pass indicators recomputed with the pre-set criteria: p_top3 >= 0.9 and
median relative L2 <= 0.10, tie-excluded dropped; reproduces e4_equalcost_<ds>.csv to 1e-5) and e4_flags_<ds>.csv.
(a,b): difference in fraction passing, average-of-3 minus single-3m (negative: one larger run is better), pooled over models; 95% cluster bootstrap over
(model_seed, instance_id) (B=1000). (c,d): AUC of the disagreement score among r runs, mean over models, band = min..max over models.
Usage: python f7_equalcost_flags.py RESULTS_DIR OUTFILE [flag_dataset]   (flag_dataset default acs_income)
"""
import sys
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
import style as S

res, outfile = sys.argv[1], sys.argv[2]
fds = sys.argv[3] if len(sys.argv) > 3 else "acs_income"
S.apply()
NAMES = {"pima": "Pima", "acs_income": "ACS-Income"}
KEYS = ["kernel", "leverage", "permutation"]
rng = np.random.default_rng(0)
B = 1000


def boot_diff(g):
    """mean and 95% cluster-bootstrap CI of g.diff over clusters g.cl (ratio of cluster sums)."""
    s = g.groupby("cl")["diff"].agg(["sum", "count"]).values
    est = s[:, 0].sum() / s[:, 1].sum()
    idx = rng.integers(0, len(s), (B, len(s)))
    bs = s[idx, 0].sum(1) / s[idx, 1].sum(1)
    return est, *np.percentile(bs, [2.5, 97.5])


fig, axes = plt.subplots(2, 2, figsize=(S.W - 0.1, 3.2))
for ax, d in zip(axes[0], NAMES):
    q = pd.read_parquet(f"{res}/e4_equalcost_instances_{d}.parquet")
    q = q[~q.tie_excluded].copy()
    q["diff"] = (((q.p_top3_avg3 >= 0.9) & (q.rel_l2_med_avg3 <= 0.10)).astype(float)
                 - ((q.p_top3_single3m >= 0.9) & (q.rel_l2_med_single3m <= 0.10)).astype(float))
    q["cl"] = pd.factorize(q.model_seed.astype(str) + "_" + q.instance_id.astype(str))[0]
    ms = sorted(q.budget_m.unique())
    for k in KEYS:
        st = S.EXPLAINER[k]
        c = np.array([boot_diff(q[(q.explainer == k) & (q.budget_m == m)]) for m in ms])
        x = np.arange(len(ms)) + {"kernel": -0.06, "leverage": 0.0, "permutation": 0.06}[k]
        ax.errorbar(x, c[:, 0], yerr=[c[:, 0] - c[:, 1], c[:, 2] - c[:, 0]], color=st["color"], marker=st["marker"], ms=3,
                    ls=st["ls"], lw=1.0, capsize=1.5, elinewidth=0.7, label=st["label"])
    ax.axhline(0, color=S.INK2, lw=0.7)
    ax.set_xticks(range(len(ms))); ax.set_xticklabels([str(m) for m in ms]); ax.set_xlim(-0.4, len(ms) - 0.6)
    ax.set_xlabel("budget $m$ (3 runs of $m$ vs 1 of $3m$)")
    ax.set_title(f"({'ab'[list(NAMES).index(d)]}) {NAMES[d]}", fontsize=8)
axes[0, 0].set_ylabel("$\\Delta$ pass fraction")

fl = pd.read_csv(f"{res}/e4_flags_{fds}.csv")
fl = fl[fl.explainer == "kernel"]
shade = {2: "#8aa3c4", 3: "#4a6fa5", 5: "#16345c"}
mk = {2: "o", 3: "s", 5: "^"}
for ax, tgt, ttl in [(axes[1, 0], "first_run_wrong", "(c) is the first run wrong?"),
                     (axes[1, 1], "instance_not_rank_reliable", "(d) is the instance rank-unreliable?")]:
    for r in (2, 3, 5):
        g = fl[(fl.target == tgt) & (fl.r_runs == r)].groupby("budget").auc.agg(["mean", "min", "max"])
        ax.plot(g.index, g["mean"], color=shade[r], marker=mk[r], ms=3, lw=1.0, label=f"$r$={r} runs")
        ax.fill_between(g.index, g["min"], g["max"], color=shade[r], alpha=0.15, lw=0)
    ax.set_xscale("log"); ax.set_ylim(0.5, 1.0)
    bud = sorted(fl.budget.unique()); tk = [b for b in (20, 50, 100, 200, 500, 1000) if b in bud]
    ax.set_xticks(tk); ax.set_xticklabels([str(b) for b in tk]); ax.minorticks_off()
    ax.set_xlabel("budget $m$ of each run"); ax.set_title(ttl, fontsize=8)
axes[1, 0].set_ylabel("AUC")
axes[1, 1].sharey(axes[1, 0]); plt.setp(axes[1, 1].get_yticklabels(), visible=False)
h, l = axes[0, 0].get_legend_handles_labels()
h2, l2 = axes[1, 0].get_legend_handles_labels()
fig.legend(h + h2, l + l2, loc="lower center", ncol=6, bbox_to_anchor=(0.5, 0.095), fontsize=7, handlelength=1.5, columnspacing=0.8, handletextpad=0.4)
import textwrap
note = (f"(a,b) $\\Delta$ = pass fraction of mean of 3 runs of $m$ minus 1 run of $3m$ ($<0$: single run better); 4 model types pooled, "
        f"bars: 95% cluster bootstrap. (c,d) AUC of run disagreement, {NAMES[fds]}, KernelSHAP, mean over models, band: min--max. $R$=30")
fig.text(0.5, 0.045, "\n".join(textwrap.wrap(note, 88)), ha="center", va="top", fontsize=7, color=S.INK2)
fig.tight_layout(rect=(0, 0.19, 1, 1), h_pad=0.6, w_pad=0.6)
S.check_min_font(fig)
S.save_checked(fig, outfile)
