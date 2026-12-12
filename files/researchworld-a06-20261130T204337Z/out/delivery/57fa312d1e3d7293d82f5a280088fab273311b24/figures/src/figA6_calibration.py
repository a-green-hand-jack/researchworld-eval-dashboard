"""Fig. A6 (appendix): SYNTHETIC only. (a) log-only predicted gap against the measured gap on simulated pools, coloured by the true
spread sigma_theta (random search circles, successive halving squares); (b, c) calibration of the replay device on SYNTHETIC
matrices with known truth (replay minus truth in bias and in 95% coverage; generic model and the fitted model of the grid).

Reads: results/gap_pred.csv (`synthetic == 1` rows; predictor G_pred with `Keff_variant == null_bootstrap`; the pools do not depend on the
grid), results/calib.csv (models `generic` and the fitted model of the grid: `fitted_dev72` (72) or `fitted_dev60` (60);
discrepancy = replay - known truth; coverage uses the truth-noise-adjusted replay `replay_ntv`; error bars are the Monte-Carlo
interval of the replay).
Writes: the PDF named by the third argument.
Usage: figA6_calibration.py GAP_PRED.csv CALIB.csv OUT.pdf [FITTED_MODEL=fitted_dev72]
"""
import os, sys
import matplotlib as mpl
import matplotlib.pyplot as plt
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style
import fig2_prediction as f2


def main(gap, calib, out, fitted_model="fitted_dev72"):
    style.setup()
    g = pd.read_csv(gap); c = pd.read_csv(calib)
    fig = plt.figure(figsize=style.fig_size(0.94, 0.52))
    gs = fig.add_gridspec(2, 3, height_ratios=[1.0, 0.16], hspace=0.7, wspace=0.62)
    s, d1, d2 = (fig.add_subplot(gs[0, i]) for i in range(3))
    sc = f2.synth_panel(s, g)
    s.set_ylabel("predicted gap (pt)")
    f2.calib_panels([d1, d2], c, fitted_model)
    d1.set_title("(b) bias, SYNTHETIC\nmatrices, known truth", loc="left", fontsize=style.MIN_FONT_PT)
    d2.set_title("(c) coverage, SYNTHETIC\nmatrices, known truth", loc="left", fontsize=style.MIN_FONT_PT)
    cax = fig.add_subplot(gs[1, 0])
    cb = fig.colorbar(sc, cax=cax, orientation="horizontal", ticks=[0, 4, 8])
    cb.set_label("true spread (pt)", fontsize=style.MIN_FONT_PT)
    cb.ax.tick_params(labelsize=style.MIN_FONT_PT)
    lg = fig.add_subplot(gs[1, 1:]); lg.axis("off")
    pt = lambda **k: mpl.lines.Line2D([], [], ls="", ms=4, **k)
    h = [pt(marker="o", color=style.METHOD_COLOR[n], label=n) for _, n in f2.METH]
    h += [pt(marker=mk, mfc="#444" if f else "none", mec="#444", label=l) for _, l, mk, f in f2.MODEL]
    lg.legend(handles=h, frameon=False, loc="center left", ncol=3, handletextpad=0.2, columnspacing=0.6, borderaxespad=0,
              bbox_to_anchor=(0.0, 0.5), fontsize=style.MIN_FONT_PT)
    fig.savefig(out)


if __name__ == "__main__":
    main(*sys.argv[1:5])
