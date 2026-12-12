"""F8: high dimension (Arrhythmia, d=279, E5): single-run reliability and magnitude error vs evaluations.

Reads results/cells_arrhythmia.csv (frac_pass with 95% cluster-bootstrap CI; median_rel_l2). Columns: LR, XGBoost.
Exact references without enumeration: LR closed form, XGBoost interventional TreeSHAP (log-odds output).
x = mean coalitions actually evaluated (permutation and MC stop at whole antithetic pairs/sweeps).
Usage: python f8_highd.py RESULTS_DIR OUTFILE
"""
import sys, textwrap
import pandas as pd
import matplotlib.pyplot as plt
import style as S

res, outfile = sys.argv[1], sys.argv[2]
S.apply()
df = pd.read_csv(f"{res}/cells_arrhythmia.csv")
FLOOR = 4e-3  # errors below this (LR closed form: floating-point level, ~1e-8) are drawn on the floor
MODELS = [("lr", "LR"), ("xgb", "XGBoost")]
EXPL = {"kernel": "kernel", "permutation": "permutation", "mc": "mc", "kernel_unbiased": "unbiased_kernel", "leverage": "leverage"}
fig, axes = plt.subplots(2, 2, figsize=(S.W - 0.1, 3.3), sharex=True, squeeze=False)
for j, (m, mname) in enumerate(MODELS):
    for e, key in EXPL.items():
        g = df[(df.model == m) & (df.explainer == e)].sort_values("budget")
        st = S.EXPLAINER[key]
        kw = dict(color=st["color"], marker=st["marker"], ls=st["ls"], ms=3, label=st["label"])
        axes[0, j].plot(g.mean_evals, g.frac_pass, **kw)
        axes[0, j].fill_between(g.mean_evals, g.frac_pass_lo, g.frac_pass_hi, color=st["color"], alpha=0.15, lw=0)
        axes[1, j].plot(g.mean_evals, g.median_rel_l2.clip(lower=FLOOR), **kw)
    a, b = axes[0, j], axes[1, j]
    for y in (0.95, 0.80):
        a.axhline(y, color=S.INK2, lw=0.7, ls=(0, (1, 1.5)))
    a.set_ylim(-0.03, 1.03); a.set_title(mname)
    b.axhline(0.10, color=S.INK2, lw=0.7, ls=(0, (1, 1.5)))
    b.set_yscale("log"); b.set_ylim(2.5e-3, 3)
    b.set_xlabel("evaluations $m$")
    for ax in (a, b):
        ax.set_xscale("log"); ax.minorticks_off()
        ax.set_xticks([500, 1000, 2000, 5000]); ax.set_xticklabels(["500", "1000", "2000", "5000"])
axes[0, 0].set_ylabel("fraction passing")
axes[1, 0].set_ylabel("rel. $L_2$ error (median)")
n = int(df.n_units.max())
txt = "\n".join(textwrap.wrap(f"Arrhythmia, $d$=279, log-odds output; {n} instance$\\times$seed units, $R$=30 runs each; "
                              "reference: LR closed form, XGBoost interventional TreeSHAP; bands: 95% cluster bootstrap; dotted lines: 95%, 80% (top), 0.10 (bottom); "
                              "median errors below 0.004 (LR, floating-point level) are drawn at the axis floor", 96))
h, l = axes[0, 0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=5, bbox_to_anchor=(0.5, 0.012 + 0.036 * (txt.count("\n") + 1)), fontsize=7, columnspacing=0.7, handlelength=1.3, handletextpad=0.4)
fig.text(0.5, 0.005, txt, ha="center", va="bottom", fontsize=7, color=S.INK2)
fig.tight_layout(rect=(0, 0.075 + 0.036 * (txt.count("\n") + 1), 1, 1), pad=0.4)
S.check_min_font(fig)
S.save_checked(fig, outfile)
