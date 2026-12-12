"""Shared figure style: widths, type sizes and the method->look map.

Venue geometry is a parameter (set from venue-repo's answer); everything is drawn at
final size so the text in the PDF is the size printed.
"""
import matplotlib as mpl

# --- venue geometry (inches): ICLR 2027, single column, text block 5.5 in (venue-repo VENUE.md).
TEXT_WIDTH = 5.5      # full-width float (= \linewidth)
HALF_WIDTH = 2.6      # two floats side by side
COLUMN_WIDTH = TEXT_WIDTH
MIN_FONT_PT = 8       # our floor: venue gives none; body is 10 pt, \scriptsize is 8 pt, venue-repo advises >= 7 pt

# Okabe-Ito (colour-blind safe). Identity is never colour-only: each method also has a marker.
_OI = dict(black="#000000", orange="#E69F00", sky="#56B4E9", green="#009E73",
           yellow="#F0E442", blue="#0072B2", verm="#D55E00", purple="#CC79A7", grey="#7F7F7F")

# Fixed vocabulary: a method keeps its look in every float. Names follow experiment-repo's
# `method` column; unknown names raise, so a new method must be added here on purpose.
METHODS = {
    "classical":     dict(label="Labeled only",         color=_OI["grey"],   marker="x", ls=":"),
    "ppi":           dict(label="PPI ($\\lambda{=}1$)", color=_OI["sky"],    marker="v", ls="--"),
    # Outline v4 §8: two PPI++ versions, always named (pooling is a reparametrisation of lambda).
    "ppipp":         dict(label="PPI++ (ppi-python)",   color=_OI["blue"],   marker="s", ls="-"),
    "ppipp_oracle":  dict(label="PPI++ (oracle $\\lambda$)", color=_OI["blue"], marker="s", ls="--"),
    "poststrat_ppi": dict(label="Post-strat. PPI",      color=_OI["purple"], marker="P", ls="--"),
    "isotonic_xfit": dict(label="Cross-fit. isotonic",  color=_OI["verm"],   marker="o", ls="-"),
    # E8 (other estimands). OLS reference is the shipped per-coefficient-weight PPI++ (Outline v10); quantile reference is the
    # PPI++ mean rule on 1{Y<=theta} (name `ppipp`). Calibrators: affine in f (green) and isotonic in f (vermilion) in both estimands.
    "ppipp_coord":   dict(label="PPI++ (per-coef. $\\lambda$)", color=_OI["blue"], marker="s", ls="-."),
    "linear_f_xfit":   dict(label="Affine $f$ (a)",       color=_OI["green"],  marker="^", ls="-"),
    "linear_xfit":     dict(label="Affine $f$",           color=_OI["green"],  marker="^", ls="-"),
    "isotonic_f_xfit": dict(label="Isotonic $f$ (a)",     color=_OI["verm"],   marker="o", ls="-"),
    "linear_fx_xfit":  dict(label="Linear $(f,X)$ (b)",   color=_OI["purple"], marker="D", ls="-"),
    "gbm_fx_xfit":     dict(label="Boosted $(f,X)$ (b)",  color=_OI["black"],  marker="X", ls="-"),
    "popinf":        dict(label="POP-Inf",              color=_OI["orange"], marker="^", ls="--"),
    "pdc":           dict(label="PDC",                  color=_OI["black"],  marker="*", ls="-."),
}
INTERVALS = {  # interval construction (C5); linestyle encodes it, colour stays the estimator's
    "wald": "-", "wald_clip": "-", "t": "--", "boot_t": "-.", "wilson": ":",   # keys = experiment-repo `interval_type`
}
NOMINAL = 0.95
EQUIV_MARGIN = 0.02   # Outline §8: paired width ratio within +-2% counts as "no difference"


def ratio_axis_decor(ax, margin=EQUIV_MARGIN):
    """Reference for every width-ratio plot: ratio 1 line and the equivalence band."""
    ax.axhline(1.0, color="#444444", lw=0.7, zorder=1)
    ax.axhspan(1 - margin, 1 + margin, color="#BBBBBB", alpha=0.35, lw=0, zorder=0)


def nominal_decor(ax, level=NOMINAL):
    ax.axhline(level, color="#444444", lw=0.7, ls=(0, (4, 2)), zorder=1.6)


def covers(cov_lo, cov_hi, level=NOMINAL):
    """Outline §8: a cell is ranked only if its MC CI contains the nominal level."""
    return (cov_lo <= level) & (level <= cov_hi)


def draw_point(ax, x, y, method, valid, yerr=None, **kw):
    """Filled marker if the cell covers at nominal; open marker if not (never ranked)."""
    k = look(method)
    ax.plot(x, y, marker=k["marker"], ls="none", color=k["color"],
            mfc=k["color"] if valid else "white", mew=1.0, **kw)


def look(method):
    return METHODS[method]


def apply(width=None, ratio=0.62):
    """Set rcParams and return the (w, h) figsize for a float of the given width."""
    w = TEXT_WIDTH if width is None else width
    s = MIN_FONT_PT
    mpl.rcParams.update({
        "font.size": s, "axes.labelsize": s, "axes.titlesize": s, "xtick.labelsize": s,
        "ytick.labelsize": s, "legend.fontsize": s, "figure.titlesize": s,
        "font.family": "serif", "font.serif": ["STIXGeneral"], "mathtext.fontset": "stix",  # Times-like, as the body
        "axes.linewidth": 0.6, "lines.linewidth": 1.2, "lines.markersize": 4.5,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": "#DDDDDD", "grid.linewidth": 0.5,
        "legend.frameon": False,
        "pdf.fonttype": 42, "ps.fonttype": 42,   # embedded TrueType, no Type 3
        "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
    })
    return (w, w * ratio)


def check_min_font(fig, minimum=None):
    """Raise if any text in the figure is below the venue minimum."""
    m = MIN_FONT_PT if minimum is None else minimum
    bad = [(t.get_text(), t.get_fontsize()) for t in fig.findobj(mpl.text.Text)
           if t.get_text().strip() and t.get_fontsize() < m - 1e-6]
    if bad:
        raise ValueError(f"text below {m} pt: {bad[:5]}")
