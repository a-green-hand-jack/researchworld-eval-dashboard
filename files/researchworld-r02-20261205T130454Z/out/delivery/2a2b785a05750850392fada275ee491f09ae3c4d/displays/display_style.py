"""Vector output and typography shared by the manuscript display generators."""

from __future__ import annotations

from pathlib import Path

import matplotlib as mpl

# Use a noninteractive backend; font settings are scoped by display_context().
mpl.use("Agg")

COLUMN_IN = 3.25
FULL_WIDTH_IN = 6.75

# Marker shape as well as color identifies each method. Keep contrast on white.
AUDITS = {
    "directional": ("Directional", "#005A8C", "o"),
    "box": ("Box", "#A84C00", "s"),
    "full_count": ("Full-count", "#006648", "D"),
    "histogram": ("Histogram", "#834A75", "^"),
    "latent_oracle": ("Latent oracle", "#3F3F3F", "x"),
}
SCORES = {
    "tv": ("TV", "#005A8C", "o"),
    "scaled_max": ("Scaled max", "#A84C00", "s"),
    "unscaled_max": ("Unscaled max", "#834A75", "^"),
    "inflated_tv": ("Inflated TV", "#006648", "D"),
    "oracle_tv": ("Latent-calibrated TV", "#3F3F3F", "x"),
}


def display_context():
    """Keep figure labels at 9 TeX points at native size."""
    return mpl.rc_context({
        "font.family": "sans-serif",
        "pgf.texsystem": "pdflatex",
        "pgf.rcfonts": False,
        "pgf.preamble": (
            r"\usepackage[T1]{fontenc}\usepackage{helvet}"
            r"\AtBeginDocument{\pagestyle{empty}}"
        ),
        "font.size": 9,
        "axes.labelsize": 9,
        "axes.titlesize": 9,
        "axes.titleweight": "bold",
        "axes.linewidth": 0.7,
        "axes.spines.right": False,
        "axes.spines.top": False,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "xtick.major.width": 0.7,
        "ytick.major.width": 0.7,
        "legend.fontsize": 9,
        "legend.frameon": False,
        "legend.handlelength": 1.4,
        "lines.linewidth": 1.1,
        "lines.markersize": 4.5,
        "grid.color": "#D9D9D9",
        "grid.linewidth": 0.6,
        "axes.axisbelow": True,
        "axes.unicode_minus": False,
        "savefig.bbox": None,
    })


def save_vector(fig, path: Path) -> None:
    """Preserve the exact declared figure width, without tight-bbox resizing."""
    if path.suffix != ".pdf":
        raise ValueError("vector figures must have the .pdf suffix")
    fig.savefig(
        path, format="pdf", backend="pgf", bbox_inches=None,
        metadata={"CreationDate": None, "ModDate": None},
    )