"""Vector and placement defaults for the ICLR 5.5-inch column."""

import matplotlib as mpl
import matplotlib.ticker as mticker
import numpy as np

WIDTH_IN = 5.5
FONT_PT = 9.5  # PDF points, at 5.5-inch placement
STYLE = {
    "font.family": "DejaVu Sans",
    "font.size": FONT_PT,
    "axes.labelsize": FONT_PT,
    "axes.titlesize": 10,
    "xtick.labelsize": FONT_PT,
    "ytick.labelsize": FONT_PT,
    "legend.fontsize": FONT_PT,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.spines.left": True,
    "axes.spines.bottom": True,
    "axes.linewidth": 0.55,
    "xtick.major.width": 0.55,
    "ytick.major.width": 0.55,
    "axes.axisbelow": True,
    "pdf.fonttype": 42,
    "figure.dpi": 144,
    "savefig.bbox": None,
    "text.color": "#252b30",
    "axes.labelcolor": "#252b30",
    "xtick.color": "#252b30",
    "ytick.color": "#252b30",
}
TRAIN = "#176287"
HELD = "#a84b19"
GRID = "#d6dadd"


def context():
    return mpl.rc_context(STYLE)


def tick_number(value, _):
    """Keep update axes compact without a small offset or exponent label."""
    if abs(value) >= 1000:
        label = f"{value / 1000:g}k"
    else:
        label = f"{value:g}"
    return label.replace("-", "−")


def update_axis(axis, horizon, linear_to=None):
    """Set clock units and shareable major ticks on an already scaled axis."""
    if linear_to is None:
        locator = mticker.MaxNLocator(nbins=4, integer=True, min_n_ticks=2)
    else:
        locator = mticker.SymmetricalLogLocator(base=10, linthresh=linear_to)
    transform = axis.get_transform()
    end = transform.transform(np.array([horizon]))[0]
    # Filter in display space: values far apart numerically can crowd a log axis.
    ticks = [0]
    prior = 0
    for tick in locator.tick_values(0, horizon):
        if 0 < tick < horizon:
            fraction = transform.transform(np.array([tick]))[0] / end
            if prior + 0.16 < fraction < 0.81:
                ticks.append(int(tick))
                prior = fraction
    ticks.append(horizon)
    axis.set_major_locator(mticker.FixedLocator(ticks))
    axis.set_minor_locator(mticker.NullLocator())
    axis.set_major_formatter(mticker.FuncFormatter(tick_number))


def save_vector(fig, path):
    """Do not tighten the PDF box: it is the physical scale contract."""
    with context():
        fig.savefig(path, format="pdf", metadata={"CreationDate": None, "ModDate": None})
