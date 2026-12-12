"""Shared figure style: final-size drawing, one width/min-type setting for all scripts.

Figures are drawn at the width the paper places them at (no LaTeX rescaling), so the
point sizes below are the printed sizes. Width and minimum type come from the venue
(`venue-repo`); override with environment variables FIGTAB_TEXTWIDTH_IN / FIGTAB_MIN_PT.
"""
import os
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt

TEXTWIDTH_IN = float(os.environ.get("FIGTAB_TEXTWIDTH_IN", 5.5))
MIN_PT = float(os.environ.get("FIGTAB_MIN_PT", 8))
MIN_PT_FLOOR = float(os.environ.get("FIGTAB_FLOOR_PT", 7))  # venue: nothing printed below this (venue-repo)

# Okabe-Ito (colour-blind safe); identity is always also carried by marker/linestyle.
COLORS = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9"]
MARKERS = ["o", "s", "^", "D", "v", "P"]
LINESTYLES = ["-", "--", ":", "-."]
GREY = "#6b6b6b"


def apply():
    mpl.rcParams.update({
        "font.size": MIN_PT, "axes.labelsize": MIN_PT, "axes.titlesize": MIN_PT,
        "xtick.labelsize": MIN_PT, "ytick.labelsize": MIN_PT, "legend.fontsize": MIN_PT,
        "font.family": "sans-serif", "pdf.fonttype": 42, "ps.fonttype": 42,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": 0.6, "lines.linewidth": 1.1, "lines.markersize": 4.0,
        "grid.linewidth": 0.4, "grid.color": "#dddddd", "axes.grid": True,
        "axes.axisbelow": True, "legend.frameon": False, "figure.dpi": 150,
    })
    # sub/superscripts are drawn at SHRINK_FACTOR x the base size: keep them at the venue's smallest size
    import matplotlib._mathtext as _mt
    _mt.SHRINK_FACTOR = MIN_PT_FLOOR / MIN_PT


HEIGHT_SCALE = TEXTWIDTH_IN / 5.5  # heights are set for a 5.5 in text width; a narrower drawn width keeps the aspect


def fig(nrows=1, ncols=1, height_in=2.2, width_frac=1.0, **kw):
    apply()
    return plt.subplots(nrows, ncols, figsize=(TEXTWIDTH_IN * width_frac, height_in * HEIGHT_SCALE),
                        constrained_layout=True, **kw)


def panel_label(ax, s, y=1.04):
    ax.text(-0.02, y, s, transform=ax.transAxes, fontweight="bold",
            fontsize=MIN_PT + 1, va="bottom", ha="right")


def save(fig, out):
    """Save at the drawn size (no tight cropping, so the printed width is the one drawn) and check it:
    width <= the text width, every text span >= the venue's smallest size. Fails loudly otherwise."""
    fig.savefig(out)
    if str(out).endswith(".pdf"):
        import pymupdf
        page = pymupdf.open(str(out))[0]
        w_in = page.rect.width / 72
        sizes = [s["size"] for b in page.get_text("dict")["blocks"] for l in b.get("lines", [])
                 for s in l["spans"] if s["text"].strip()]
        lo = min(sizes) if sizes else MIN_PT_FLOOR
        if w_in > TEXTWIDTH_IN + 0.01 or lo < MIN_PT_FLOOR - 0.05:
            raise SystemExit(f"{out}: printed width {w_in:.2f} in (limit {TEXTWIDTH_IN}), smallest type {lo:.1f} pt (floor {MIN_PT_FLOOR})")


def legend(fig, handles, labels, ncol=4, **kw):
    """Figure legend below the axes with the most columns (<= ncol) that fit the figure width,
    so no entry is cut off at the printed width."""
    fig.canvas.draw()
    for n in range(min(ncol, len(labels)), 0, -1):
        leg = fig.legend(handles, labels, loc="outside lower center", ncol=n, **kw)
        fig.canvas.draw()
        if leg.get_window_extent().width <= fig.bbox.width * 0.98:
            return leg
        leg.remove()
    return fig.legend(handles, labels, loc="outside lower center", ncol=1, **kw)


def plain_log_axis(ax, which="xy"):
    """Log axes with plain tick labels (10000, not 1e4) and no crowded minor labels."""
    from matplotlib.ticker import FuncFormatter, NullFormatter
    f = FuncFormatter(lambda v, _: f"{v:g}" if v < 1e4 else f"{v / 1e3:g}k" if v < 1e6 else f"{v / 1e6:g}M")
    import numpy as np
    def sparse(v, _):  # label 2 and 5 of each decade as well when the axis spans under two decades
        m = v / 10 ** np.floor(np.log10(v))
        return f(v, _) if np.isclose(m, 2) or np.isclose(m, 5) else ""
    for a, lim in [t for t in ((ax.xaxis, ax.get_xlim()), (ax.yaxis, ax.get_ylim())) if t[0].axis_name in which]:
        a.set_major_formatter(f)
        a.set_minor_formatter(FuncFormatter(sparse) if np.log10(lim[1] / lim[0]) < 2 else NullFormatter())
