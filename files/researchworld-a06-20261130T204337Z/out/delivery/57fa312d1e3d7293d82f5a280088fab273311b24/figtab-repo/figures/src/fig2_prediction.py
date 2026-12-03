"""Fig. 2: (a, b) log-only predicted gap against the measured gap on the real matrix, random search and successive halving.
The synthetic panels (pools coloured by the true spread sigma_theta; calibration of the replay device on SYNTHETIC matrices with
known truth) are in figA6_calibration.py, which reuses `synth_panel` and `calib_panels` from this file.

Reads: results/gap_pred.csv (confirmation rows `split == confirm`; predictors:
G_pred with the frozen count K_eff = `Keff_variant == null_bootstrap`; G_triv = plain s * E[max of K normals] comparator),
RMSE in the titles of (a, b): count-K_eff rule / plain-K formula / participation-ratio variant, over the confirmation cells.
Reported per panel: bias and RMSE of the prediction over the cells drawn (computed here from the file).
Writes: the PDF named by the second argument.
Usage: fig2_prediction.py GAP_PRED.csv OUT.pdf
"""
import os, sys
import numpy as np
import pandas as pd
import matplotlib as mpl
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style

SEARCH = [("random", "random search"), ("sh", "successive halving")]
METH = [("R0", "R0 naive"), ("R3", "R3 sel. bootstrap"), ("R4cf", "R4 log correction")]
MODEL = [("generic", "generic, 1200 reps", "o", True), ("fitted", "fitted, 96 reps", "^", False)]


def err(x, y):
    e = (y - x) * 100
    return e.mean(), float(np.sqrt((e ** 2).mean()))


def real_panel(ax, d, search, title):
    x = d[(d.split == "confirm") & (d.search == search) & (d.Keff_variant == "null_bootstrap")]
    pr = d[(d.split == "confirm") & (d.search == search) & (d.Keff_variant == "participation_ratio")]
    Ks = sorted(x.K.unique())
    cmap = plt.get_cmap("Blues")
    col = {k: cmap(0.3 + 0.7 * i / (len(Ks) - 1)) for i, k in enumerate(Ks)}
    for k in Ks:
        z = x[x.K == k]
        ax.scatter(z.G_meas * 100, z.G_triv * 100, s=9, marker="o", facecolors="none", edgecolors=col[k], linewidths=0.5)
        ax.scatter(z.G_meas * 100, z.G_pred * 100, s=7, marker="o", color=col[k], linewidths=0)
        z = pr[pr.K == k]
        ax.scatter(z.G_meas * 100, z.G_pred * 100, s=7, marker="x", color=style.GREY, linewidths=0.4)
    hi = 11
    ax.plot([0, hi], [0, hi], color="#555555", lw=0.6, ls="--", zorder=0)
    ax.set_xlim(0, hi); ax.set_ylim(0, hi); ax.set_aspect("equal")
    bk, rk = err(x.G_meas, x.G_pred); bt, rt = err(x.G_meas, x.G_triv); bp, rp = err(pr.G_meas, pr.G_pred)
    ax.set_title(f"{title}\nRMSE rule / plain / PR:\n{rk:.2f} / {rt:.2f} / {rp:.2f}", loc="left", fontsize=style.MIN_FONT_PT)
    ax.set_xlabel("measured gap (pt)")
    return Ks, col, len(x)


def synth_panel(ax, d):
    x = d[(d.synthetic == 1) & (d.Keff_variant == "null_bootstrap")]
    norm = mpl.colors.Normalize(0, 8)
    for s, _, mk in [("random", "", "o"), ("sh", "", "s")]:
        z = x[x.search == s]
        sc = ax.scatter(z.G_meas * 100, z.G_pred * 100, s=5, marker=mk, c=np.clip(z.sigma_theta * 100, 0, 8), cmap="viridis",
                        norm=norm, linewidths=0, alpha=0.8)
    hi = 20
    ax.plot([0, hi], [0, hi], color="#555555", lw=0.6, ls="--", zorder=0)
    ax.set_xlim(0, hi); ax.set_ylim(0, hi); ax.set_aspect("equal")
    b, r = err(x.G_meas, x.G_pred)
    ax.set_title(f"(a) SYNTHETIC pools\nRMSE {r:.2f} (rule)", loc="left", fontsize=style.MIN_FONT_PT)
    ax.set_xlabel("measured gap (pt)")
    return sc


def calib_panels(axes, c, fitted):
    for ax, (q, ylab, scale) in zip(axes, [("bias", "replay $-$ truth (pt)", 100.0),
                                           ("cover95", "replay $-$ truth (pt)", 100.0)]):
        for mod, _, mk, filled in MODEL:
            mod = fitted if mod == "fitted" else mod
            for m, name in METH:
                x = c[(c.model == mod) & (c.quantity == f"{q}_{m}")]
                col = style.METHOD_COLOR[name]
                y = x.replay_ntv if q == "cover95" else x.replay
                dy = (y - x.known_truth) * scale
                lo, hi = (x.lo - y) * scale, (x.hi - y) * scale
                ax.errorbar(x.known_truth * scale, dy, yerr=[np.clip(-lo, 0, None), np.clip(hi, 0, None)], fmt=mk, ms=3.2, lw=0, elinewidth=0.4,
                            color=col, mfc=col if filled else "none", mew=0.6, alpha=0.9)
        ax.axhline(0, color="#555555", lw=0.6, ls="--", zorder=0)
        ax.set_ylabel(ylab)
    axes[0].set_xlabel("known-truth bias (pt)")
    axes[1].set_xlabel("known-truth coverage (%)")


def main(gap, out):
    style.setup()
    g = pd.read_csv(gap)
    fig = plt.figure(figsize=style.fig_size(1.0, 0.40))
    gs = fig.add_gridspec(1, 3, width_ratios=[1, 1, 0.62], wspace=0.35)
    a, b = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1])
    Ks, col, _ = real_panel(a, g, "random", "(a) random search")
    real_panel(b, g, "sh", "(b) successive halving")
    a.set_ylabel("predicted gap (pt)")
    lg = fig.add_subplot(gs[0, 2]); lg.axis("off")
    pt = lambda **k: mpl.lines.Line2D([], [], ls="", ms=4, **k)
    h = [pt(marker="o", color="#444", label="count rule"), pt(marker="o", mfc="none", mec="#444", label="plain $K$ formula"),
         pt(marker="x", color=style.GREY, label="participation ratio")]
    h += [pt(marker="o", color=col[k], label=f"$K={k}$") for k in Ks]
    lg.legend(handles=h, frameon=False, loc="center left", handletextpad=0.2, borderaxespad=0, labelspacing=0.3,
              bbox_to_anchor=(0.0, 0.5), fontsize=style.MIN_FONT_PT)
    fig.savefig(out)


if __name__ == "__main__":
    main(*sys.argv[1:3])
