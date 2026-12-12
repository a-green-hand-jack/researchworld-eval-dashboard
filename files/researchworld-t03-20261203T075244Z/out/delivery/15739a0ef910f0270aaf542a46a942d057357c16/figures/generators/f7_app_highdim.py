"""F7 appendix variant: equal cost at d=16 and d=20 (ACS-Employment, German).

One run at budget 3m vs the mean of 3 runs at m, KernelSHAP / Leverage SHAP / PermutationSHAP; difference in fraction passing
(p_top3 >= 0.9 and median relative L2 <= 0.10), mean of 3 runs minus single run (negative: one larger run is better), pooled over the
4 model types; 95% cluster bootstrap over (model_seed, instance_id) (B=1000), same estimator as f7_equalcost_flags.py (a, b).
PermutationSHAP evaluates in whole permutations, so its two arms cost the same only at some budgets: a budget is 'cost-matched' when
evals of the single run are within 0.9-1.1 of the three runs (rows of paper_numbers equalcost_diff_frac_pass_matched_mean); matched
budgets are filled markers, unmatched ones hollow. Kernel and Leverage SHAP arms always cost the same.
Reads results/e4_equalcost_instances_<ds>.parquet. Usage: python f7_app_highdim.py RESULTS_DIR OUTFILE
"""
import sys
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import style as S

res, outfile = sys.argv[1], sys.argv[2]
S.apply()
NAMES = {"acs_employment": "ACS-Employment ($d$=16)", "german": "German ($d$=20)"}
KEYS = ["kernel", "leverage", "permutation"]
rng = np.random.default_rng(0)
B = 1000


def boot_diff(g):
    s = g.groupby("cl")["diff"].agg(["sum", "count"]).values
    est = s[:, 0].sum() / s[:, 1].sum()
    idx = rng.integers(0, len(s), (B, len(s)))
    bs = s[idx, 0].sum(1) / s[idx, 1].sum(1)
    return est, *np.percentile(bs, [2.5, 97.5])


fig, axes = plt.subplots(1, 2, figsize=(S.W - 0.1, 2.35), sharey=True)
for i, (ax, d) in enumerate(zip(axes, NAMES)):
    q = pd.read_parquet(f"{res}/e4_equalcost_instances_{d}.parquet")
    q = q[~q.tie_excluded].copy()
    q["diff"] = (((q.p_top3_avg3 >= 0.9) & (q.rel_l2_med_avg3 <= 0.10)).astype(float)
                 - ((q.p_top3_single3m >= 0.9) & (q.rel_l2_med_single3m <= 0.10)).astype(float))
    q["cl"] = pd.factorize(q.model_seed.astype(str) + "_" + q.instance_id.astype(str))[0]
    ms = sorted(q.budget_m.unique())
    for k in KEYS:
        st = S.EXPLAINER[k]
        sub = q[q.explainer == k]
        c = np.array([boot_diff(sub[sub.budget_m == m]) for m in ms])
        x = np.arange(len(ms)) + {"kernel": -0.06, "leverage": 0.0, "permutation": 0.06}[k]
        ax.errorbar(x, c[:, 0], yerr=[c[:, 0] - c[:, 1], c[:, 2] - c[:, 0]], color=st["color"], ls=st["ls"], lw=1.0,
                    capsize=1.5, elinewidth=0.7, marker=None)
        if k == "permutation":
            r = np.array([sub[sub.budget_m == m].evals_single3m.mean() / sub[sub.budget_m == m].evals_avg3.mean() for m in ms])
            ok = (r >= 0.9) & (r <= 1.1)
        else:
            ok = np.ones(len(ms), bool)
        ax.plot(x[ok], c[ok, 0], ls="none", marker=st["marker"], ms=3.5, color=st["color"])
        ax.plot(x[~ok], c[~ok, 0], ls="none", marker=st["marker"], ms=3.5, color=st["color"], mfc="white", mew=0.9)
    ax.axhline(0, color=S.INK2, lw=0.7)
    ax.set_xticks(range(len(ms))); ax.set_xticklabels([str(m) for m in ms]); ax.set_xlim(-0.4, len(ms) - 0.6)
    ax.set_xlabel("budget $m$ (3 runs of $m$ vs 1 of $3m$)")
    ax.set_title(f"({'ab'[i]}) {NAMES[d]}", fontsize=8)
axes[0].set_ylabel("$\\Delta$ pass fraction")
hs = [Line2D([], [], color=S.EXPLAINER[k]["color"], marker=S.EXPLAINER[k]["marker"], ms=3.5, ls=S.EXPLAINER[k]["ls"], lw=1.0,
             label=S.EXPLAINER[k]["label"]) for k in KEYS]
hs.append(Line2D([], [], color=S.INK2, marker="s", ms=3.5, mfc="white", mew=0.9, ls="none", label="arms' cost differs by $>$10%"))
fig.legend(handles=hs, loc="lower center", ncol=2, bbox_to_anchor=(0.5, 0.0), fontsize=7, handlelength=1.8,
           columnspacing=1.2, handletextpad=0.4)
fig.tight_layout(rect=(0, 0.17, 1, 1), w_pad=0.8)
S.check_min_font(fig)
S.save_checked(fig, outfile)
