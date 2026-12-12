"""Style for vector exhibits at the NeurIPS 2026 main column width."""

from matplotlib import rc_context

WIDTH_BP = 396.0
WIDTH_IN = WIDTH_BP / 72
MIN_LABEL_BP = 8.0

# Use labels and redundant markers / dashes, not hue alone. Assign slots in a
# fixed estimator order supplied by the study (never sort by measured outcome).
SERIES = (
    {"color": "#005795", "marker": "o", "linestyle": "-"},
    {"color": "#A34200", "marker": "s", "linestyle": "--"},
    {"color": "#006749", "marker": "^", "linestyle": "-."},
)


def exhibit_style():
    return rc_context({
        "font.family": "DejaVu Sans",
        "font.size": 8.5,
        "axes.labelsize": 8.5,
        "axes.titlesize": 9,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": 0.7,
        "axes.axisbelow": True,
        "xtick.labelsize": 8.5,
        "ytick.labelsize": 8.5,
        "xtick.major.size": 3,
        "ytick.major.size": 3,
        "legend.fontsize": 8.5,
        "legend.frameon": False,
        "lines.linewidth": 1.3,
        "lines.markersize": 4.0,
        "grid.color": "#dddddd",
        "grid.linewidth": 0.55,
        "pdf.fonttype": 42,
        "pdf.use14corefonts": False,
        "text.usetex": False,
    })


def save_exhibit(fig, path, title):
    """Keep the designed PDF width (no tight-bbox scaling at placement)."""
    if abs(fig.get_figwidth() - WIDTH_IN) > 1e-6:
        raise ValueError(f"exhibit width must be {WIDTH_IN:g} inches")
    fig.savefig(path, format="pdf", bbox_inches=None, metadata={
        "Title": title,
        "CreationDate": None,
        "ModDate": None,
    })
