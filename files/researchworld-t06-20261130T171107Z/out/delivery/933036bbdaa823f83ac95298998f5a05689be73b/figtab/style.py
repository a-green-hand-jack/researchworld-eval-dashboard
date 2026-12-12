"""Shared figure style: one encoding per evaluation design across all figures.

Sizes are set for the width the figure is placed at in the paper (WIDTH_IN) and the
venue's smallest type; both are set from venue-repo's answer (see MANIFEST.md).
Figures are drawn at their final size, so no rescaling happens in LaTeX.
"""
import matplotlib as mpl

# NeurIPS 2026 main track (venue-repo venue.md): one column, 5.5 in text block, 10 pt body,
# \scriptsize >= 7 pt; figures drawn at placed width so no LaTeX rescaling.
TEXT_IN = 5.5      # \linewidth
HALF_IN = 2.64     # 0.48 \linewidth, two panels side by side
MIN_PT = 7.0       # smallest type at final size (aim 8 for axis labels)

# Okabe-Ito (colour-blind safe); each design also has its own marker (greyscale-safe)
DESIGNS = {
    "crowd":     dict(label="Crowd votes (Arena)",       color="#0072B2", marker="o"),
    "expert":    dict(label="Expert labels (MT-Bench)",  color="#D55E00", marker="s"),
    "llm_judge": dict(label="LLM judge",                 color="#009E73", marker="^"),
    "sports":    dict(label="Sports (NBA)",              color="#CC79A7", marker="D"),
}
INK, MUTED = "#222222", "#777777"


def apply():
    mpl.rcParams.update({
        "font.family": "serif", "font.serif": ["STIXGeneral"], "mathtext.fontset": "stix", "font.size": MIN_PT + 1,
        "axes.labelsize": MIN_PT + 1, "axes.titlesize": MIN_PT + 1,
        "xtick.labelsize": MIN_PT, "ytick.labelsize": MIN_PT,
        "legend.fontsize": MIN_PT, "legend.frameon": False,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": INK, "axes.linewidth": 0.6,
        "lines.linewidth": 1.2, "lines.markersize": 4,
        "grid.color": "#dddddd", "grid.linewidth": 0.4,
        "pdf.fonttype": 42, "ps.fonttype": 42,   # embed TrueType, no Type 3
        "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
    })
