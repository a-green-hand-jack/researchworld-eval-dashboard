"""Fig 5 (claim C4): do in-run certificates deliver their nominal level on fresh reruns, and at what cost?

(a) observed P(delivered top-3 set = phi*'s | certified at nominal 0.95) per stopping rule, one marker per cell
    (95% bootstrap CI over instances, from e5_calibration.csv); dashed line = nominal level.  Marker shape = cell; the
    d=262 cells (n=30) are red.  No marker where a rule never certifies.
(b) the same for the low-budget streams (`_lo` cells: looks at 1/32..1/2 of the shipped budget), same marker per cell.
(c) cost-accuracy for German XGBoost: share correct vs mean masked-input evaluations, certificate rules (delta = 0.05)
    against the fixed-budget curves of the same stream (budgets 1/4..4x the default).
Inputs: results/summary/e5_calibration.csv, e5_fixed_curve.csv.  Output: figures/fig5_certificates.pdf
"""
import sys, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(__file__))
import figstyle as fs
from data import read, need

K, DELTA = 3, 0.05
RULES = [("K_plugin", "plug-in $z$"), ("K_maxt", "simultaneous $z$"), ("K_maxt_L", "simult. $z$ + looks"), ("K_split", "split-half (Kernel)"),
         ("P_ci", "CI separation"), ("P_ci_L", "CI separation + looks"), ("P_split", "split-half (perm.)"), ("oracle", "oracle $z$")]
RULE_COLOR = {r: c for (r, _), c in zip(RULES, ["#D55E00", "#0072B2", "#56B4E9", "#009E73", "#CC79A7", "#E69F00", "#000000", "0.5"])}
RULE_MARK = {r: m for (r, _), m in zip(RULES, ["o", "s", "D", "^", "v", "P", "X", "*"])}
HARD = ("arrhythmia_lr_s0", "arrhythmia_gbdt_s0")   # d=262, n=30: drawn in red, larger
# base cell -> (label, marker); the same marker marks the cell in the shipped-budget and in the low-budget stream
CELL = {"german_gbdt_s0": ("German XGBoost", "o"), "german_lr_s0": ("German LR", "s"), "german_mlp_s0": ("German MLP", "^"),
        "acspub_gbdt_s0": ("ACS-pub XGBoost", "D"), "german@16_gbdt_s0": ("German $d$=16 XGBoost", "v"),
        "arrhythmia_lr_s0": ("Arrhythmia LR ($d$=262, $n$=30)", "X"), "arrhythmia_gbdt_s0": ("Arrhythmia XGBoost ($d$=262, $n$=30)", "P")}
EASY_C, HARD_C = "#0072B2", "#D55E00"


def base(c):
    return c[:-3] if c.endswith("_lo") else c


def main(out):
    fs.apply()
    e = read("e5_calibration.csv")
    fx = read("e5_fixed_curve.csv")
    need(e, ["cell", "rule", "stream", "delta", "k", "mode", "n_inst", "evals_mean", "cert_rate", "p_correct_all", "p_cert", "p_cert_lo", "p_cert_hi"], "e5_calibration")
    need(fx, ["cell", "stream", "k", "evals", "r_mean", "r_lo", "r_hi"], "e5_fixed_curve")
    e = e[(e.k == K) & np.isclose(e.delta, DELTA) & (e["mode"] == "stop")]
    # the Arrhythmia d=40, 100 cells (E5 run later) are in Table A2, not in this figure
    e = e[e.cell.map(base).isin(CELL) | ~e.cell.str.startswith("arrhythmia@")]
    unknown = {base(c) for c in e.cell} - set(CELL)
    assert not unknown, f"fig5: no label/marker for cell(s) {sorted(unknown)}"
    panels = [[c for c in CELL if c in set(e.cell)], [c + "_lo" for c in CELL if c + "_lo" in set(e.cell)]]
    fig, (a, b, c_) = plt.subplots(1, 3, figsize=(fs.FULL, 3.4), gridspec_kw={"width_ratios": [1.25, 0.8, 1.15]})

    for ax, cells in ((a, panels[0]), (b, panels[1])):
        for i, (rule, _) in enumerate(RULES):
            for j, c in enumerate(cells):
                r = e[(e.rule == rule) & (e.cell == c)]
                if r.empty:
                    continue
                r = r.iloc[0]
                y = i + (j - (len(cells) - 1) / 2) * 0.115
                hard = base(c) in HARD
                col = HARD_C if hard else EASY_C
                if not np.isnan(r.p_cert):
                    ax.errorbar(r.p_cert, y, xerr=[[r.p_cert - r.p_cert_lo], [r.p_cert_hi - r.p_cert]], color=col, marker=CELL[base(c)][1], ms=4.5 if hard else 3.2,
                                ls="none", capsize=1.2, elinewidth=0.9 if hard else 0.5, zorder=4 if hard else 3)
                else:
                    ax.text(0.67, y, "never certifies", color=HARD_C, fontsize=7, va="center", ha="left")
        ax.axvline(1 - DELTA, color="k", ls="--", lw=0.7)
        ax.set_ylim(len(RULES) - 0.4, -0.7)
        ax.spines["left"].set_visible(False); ax.tick_params(axis="y", length=0)
        ax.set_xlabel(f"P(top-{K} correct $|$ certified)")
    a.set_yticks(range(len(RULES))); a.set_yticklabels([l for _, l in RULES])
    b.set_yticks([]); b.sharey(a)
    a.set_xlim(0.65, 1.005); b.set_xlim(0.88, 1.003)
    a.text(1 - DELTA - 0.004, -0.55, "nominal", ha="right", va="center", fontsize=7)
    c0 = "german_gbdt_s0"
    for stream, ls, lab in (("kernel", "-", "fixed budget, Kernel"), ("perm", "--", "fixed budget, perm.")):
        g = fx[(fx.cell == c0) & (fx.stream == stream) & (fx.k == K)].sort_values("evals")
        c_.errorbar(g.evals, g.r_mean, yerr=[g.r_mean - g.r_lo, g.r_hi - g.r_mean], color="0.45", ls=ls, marker=".", ms=3, lw=0.9, capsize=1.5, elinewidth=0.6)
    for rule, _ in RULES:
        r = e[(e.rule == rule) & (e.cell == c0)]
        if not r.empty:
            r = r.iloc[0]
            c_.plot(r.evals_mean, r.p_correct_all, color=RULE_COLOR[rule], marker=RULE_MARK[rule], ls="none", ms=5, mec="white", mew=0.4)
    c_.set(xscale="log", xlabel="mean evaluations (log)", ylabel=f"share correct, top-{K}")
    c_.minorticks_off(); c_.set_xticks([500, 1000, 2000, 4000, 8000]); c_.set_xticklabels(["0.5k", "1k", "2k", "4k", "8k"])
    a.set_title("(a) shipped-budget stream", loc="left"); b.set_title("(b) low-budget stream", loc="left")
    c_.set_title("(c) cost, German XGB.", loc="left")
    cells = panels[0]
    h = [plt.Line2D([], [], color=HARD_C if base(c) in HARD else EASY_C, marker=CELL[c][1], ls="none", ms=4.5 if base(c) in HARD else 3.5) for c in cells]
    l = [CELL[c][0] for c in cells]
    h += [plt.Line2D([], [], color="0.45", ls="-", marker=".", ms=3), plt.Line2D([], [], color="0.45", ls="--", marker=".", ms=3)]
    l += ["(c) fixed budget, Kernel", "(c) fixed budget, perm."]
    h += [plt.Line2D([], [], color=RULE_COLOR[r], marker=RULE_MARK[r], ls="none", ms=5) for r, _ in RULES]
    l += ["(c) " + t for _, t in RULES]
    fig.legend(h, l, loc="outside lower center", ncol=4, fontsize=7, handletextpad=0.3, columnspacing=0.8, labelspacing=0.2)
    print("fig5", fs.save(fig, out, fs.FULL))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "fig5_certificates.pdf")
