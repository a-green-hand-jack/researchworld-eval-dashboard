"""Shared figure style: one place for width, type size and colours.

Source: venue-repo#2 (NeurIPS 2026, single column, text block 5.5 in wide).
The venue states no smallest type size inside figures; venue-repo's planning rule
is >= 7 pt printed (8 pt preferred) for figure text and \\footnotesize (8 pt) or
larger for tables. Figures are drawn at their final printed width, so type size
on the page equals the size set here; include them without rescaling
(`\\includegraphics[width=\\linewidth]`, or a fraction with `width_in()`).
"""
import matplotlib as mpl

WIDTH_IN = 5.5   # full text width, inches (venue-repo#2)
FLOOR_PT = 7     # smallest printed text allowed (venue-repo planning rule)
MIN_PT = 8       # type size used for all figure text


def width_in(fraction=1.0):
    """Printed width of a figure placed at `fraction` of \\linewidth."""
    return WIDTH_IN * fraction

# Okabe-Ito, colour-blind safe; verdicts use shape/hatch as well as colour.
OKABE_ITO = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#000000"]
VERDICT = {"sufficient": "#009E73", "undecided": "#999999", "insufficient": "#D55E00"}
VERDICT_MARKER = {"sufficient": "o", "undecided": "s", "insufficient": "X"}


def apply():
    mpl.rcParams.update({
        "font.family": "serif",
        "font.size": MIN_PT,
        "axes.labelsize": MIN_PT,
        "axes.titlesize": MIN_PT,
        "xtick.labelsize": MIN_PT,
        "ytick.labelsize": MIN_PT,
        "legend.fontsize": MIN_PT,
        "pdf.fonttype": 42,  # no Type 3 fonts (venue)
        "ps.fonttype": 42,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.prop_cycle": mpl.cycler(color=OKABE_ITO),
        "figure.dpi": 150,
        "savefig.bbox": "tight",
    })


def check_text_sizes(fig):
    """Raise if any text in `fig` prints below FLOOR_PT (call before saving)."""
    small = [(t.get_text(), t.get_fontsize()) for t in fig.findobj(mpl.text.Text)
             if t.get_text().strip() and t.get_fontsize() < FLOOR_PT]
    if small:
        raise ValueError(f"text below {FLOOR_PT} pt: {small[:5]}")


def save(fig, path, metadata):
    """Save and fail if the PDF page is wider than the text block: it would be scaled down in the paper and its text with it."""
    from pypdf import PdfReader
    fig.savefig(path, metadata=metadata)
    w = float(PdfReader(str(path)).pages[0].mediabox.width) / 72
    if w > WIDTH_IN + 0.01:
        raise ValueError(f"{path}: {w:.2f} in wide, text block is {WIDTH_IN} in; the text would print below its size")
