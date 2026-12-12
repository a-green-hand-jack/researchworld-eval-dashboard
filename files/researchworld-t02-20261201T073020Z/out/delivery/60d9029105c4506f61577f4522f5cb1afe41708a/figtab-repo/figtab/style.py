"""Shared figure style: venue widths/type size are set in one place (VENUE) and used by every generator."""
import matplotlib as mpl
import matplotlib._mathtext as _mathtext

# ICLR 2027, single column (venue-repo VENUE.md, sec. 4): text block 5.5 in; the venue states no minimum type size,
# its recommendation (>= 7 pt at printed size) is adopted. Figures are drawn at final width, never rescaled.
VENUE = {"col_width_in": 5.5, "text_width_in": 5.5, "min_font_pt": 7}

# Okabe-Ito (colour-blind safe); one colour per regime, with a hatch so greyscale also separates them.
REGIME = {
    "R1 no-fit":        dict(color="#999999", hatch="",   marker="x"),
    "R2 joint":         dict(color="#56B4E9", hatch="..", marker="o"),
    "R3 delayed":       dict(color="#D55E00", hatch="//", marker="s"),
    "R4 stuck":         dict(color="#E69F00", hatch="xx", marker="^"),
    "inconclusive":     dict(color="#FFFFFF", hatch="",   marker="D"),
}


def apply(width_in=None, min_font_pt=None):
    w = width_in or VENUE["col_width_in"]
    f = min_font_pt or VENUE["min_font_pt"]
    if w is None or f is None:
        raise RuntimeError("venue widths/type size not set; see VENUE.md in venue-repo")
    mpl.rcParams.update({"font.size": f, "axes.labelsize": f, "xtick.labelsize": f, "ytick.labelsize": f,
                         "legend.fontsize": f, "axes.titlesize": f, "pdf.fonttype": 42, "figure.dpi": 150,
                         "axes.spines.top": False, "axes.spines.right": False})
    # mathtext shrinks sub/superscripts to 0.7 of the base size (4.9 pt at 7 pt); keep them at the base size so
    # no printed glyph, subscripts included, is below the minimum.
    _mathtext.SHRINK_FACTOR = 1.0
    return w
