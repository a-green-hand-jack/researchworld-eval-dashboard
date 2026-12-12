"""Shared plotting conventions: sizes follow the venue, colours and markers follow the dataset.

Venue numbers are from `venue/VENUE.md` (NeurIPS 2026 main track): floats are placed at 5.5 in
(linewidth), the venue floor for text is 7 pt for scriptsize; figures here use 8 pt.
"""
import matplotlib as mpl

# inches / pt
VENUE = {"name": "NeurIPS 2026 main track", "column_w": 5.5, "text_w": 5.5, "min_pt": 8}

# Okabe-Ito colour-blind-safe palette; marker redundant with colour (greyscale-safe)
DATASETS = {
    "arena55k":     ("Arena-55k (human votes)",       "#0072B2", "o"),
    "arena_judge":  ("Arena-55k (LLM judge)",         "#56B4E9", "s"),
    "mtb_human":    ("MT-Bench (expert human)",       "#D55E00", "^"),
    "mtb_gpt4":     ("MT-Bench (GPT-4 judge)",        "#E69F00", "v"),
    "nba":          ("NBA (games)",                   "#009E73", "D"),
    "arena_m30":    ("Arena chunks (30 models)",      "#0072B2", "o"),
    "arena_b5":     ("Arena fifths (64 models)",      "#0072B2", "o"),
    "arena140k":    ("Arena-140k (human votes)",      "#CC79A7", "P"),
}


def apply(width_in, min_pt):
    """Matplotlib rc for a figure placed at `width_in`; every text element >= `min_pt`."""
    mpl.rcParams.update({
        "pdf.fonttype": 42, "ps.fonttype": 42,
        "font.family": "serif", "font.serif": ["Liberation Serif", "STIXGeneral", "DejaVu Serif"], "mathtext.fontset": "stix",
        "font.size": min_pt, "axes.labelsize": min_pt, "axes.titlesize": min_pt,
        "xtick.labelsize": min_pt, "ytick.labelsize": min_pt, "legend.fontsize": min_pt,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": 0.6, "lines.linewidth": 1.1, "lines.markersize": 4,
        "figure.figsize": (width_in, width_in * 0.6), "savefig.bbox": "standard",
    })
