"""Shared figure style: venue widths, minimum type size, validated palette.

NeurIPS 2026 (venue-repo#3): text width = column width = 5.5 in; two panels at
about 0.48 linewidth (2.6 in); smallest accepted type 7 pt at printed size (venue-repo's
rule, not a venue quote); fonts embedded (pdf.fonttype 42). Create each figure at its
final inch width. Change widths and sizes here only.
"""
import matplotlib as mpl

TEXT_WIDTH_IN = 5.5          # NeurIPS text width
MIN_PT = 7.0                 # smallest type size in any figure
FULL = TEXT_WIDTH_IN
HALF = TEXT_WIDTH_IN / 2 - 0.1

# categorical slots 1-4 of the validated reference palette (light mode);
# every series also differs in marker and linestyle so print/greyscale reads.
COLORS = {"blue": "#2a78d6", "orange": "#eb6834", "aqua": "#1baf7a", "yellow": "#eda100"}
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e3e2de"


def apply():
    mpl.rcParams.update({
        "font.family": "serif", "mathtext.fontset": "cm",
        "font.size": MIN_PT + 1, "axes.labelsize": MIN_PT + 1,
        "axes.titlesize": MIN_PT + 1, "xtick.labelsize": MIN_PT,
        "ytick.labelsize": MIN_PT, "legend.fontsize": MIN_PT,
        "axes.edgecolor": INK2, "axes.linewidth": 0.6,
        "axes.spines.top": False, "axes.spines.right": False,
        "xtick.color": INK2, "ytick.color": INK2,
        "text.color": INK, "axes.labelcolor": INK,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.5,
        "lines.linewidth": 1.4, "lines.markersize": 4,
        "savefig.dpi": 300, "pdf.fonttype": 42, "ps.fonttype": 42,
        "savefig.bbox": "standard",
    })
