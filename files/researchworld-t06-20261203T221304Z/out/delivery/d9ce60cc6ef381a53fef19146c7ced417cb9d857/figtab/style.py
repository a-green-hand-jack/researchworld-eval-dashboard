"""One place for the venue's sizes and the shared look of every figure.

Venue numbers (venue-repo `venue/requirements.md`, NeurIPS 2026): text block 5.5 in, one column; floats printed at
10 pt body / <= 8 pt footnotesize; style floors 7 pt (scriptsize) -> figure text >= 7 pt at printed size, we use 8;
Type 1 / embedded TrueType only; figures at final width, no downscaling; <= 8 floats in the 9-page main text.
"""
import matplotlib as mpl

TEXT_WIDTH_IN = 5.5      # full text width (venue-repo)
COL_WIDTH_IN = 5.5       # NeurIPS is one column: same as text width
MIN_FONT_PT = 8.0        # smallest type the venue prints at; nothing below this

# Okabe-Ito: colour-blind safe; the design's order is fixed, never cycled.
DESIGN_COLOR = {
    "crowd": "#0072B2",
    "expert": "#D55E00",
    "llm_judge": "#009E73",
    "sports": "#CC79A7",
    "synthetic": "#7F7F7F",
}
DESIGN_MARKER = {"crowd": "o", "expert": "s", "llm_judge": "^", "sports": "D", "synthetic": "x"}
DESIGN_LABEL = {
    "crowd": "crowd (Arena)", "expert": "expert (MT-Bench human)",
    "llm_judge": "LLM judge (MT-Bench GPT-4)", "sports": "sports (NBA)", "synthetic": "synthetic",
}
ACTION_COLOR = {"removal": "#0072B2", "flip": "#D55E00", "insertion": "#009E73", "noise": "#7F7F7F"}
INK = "#222222"
GRID = "#DDDDDD"


def apply():
    mpl.rcParams.update({
        "font.family": "serif", "font.serif": ["Liberation Serif", "Times New Roman", "DejaVu Serif"],
        "mathtext.fontset": "stix",
        "font.size": MIN_FONT_PT, "axes.labelsize": MIN_FONT_PT,
        "axes.titlesize": MIN_FONT_PT, "legend.fontsize": MIN_FONT_PT,
        "xtick.labelsize": MIN_FONT_PT, "ytick.labelsize": MIN_FONT_PT,
        "axes.edgecolor": INK, "axes.linewidth": 0.6, "axes.grid": True,
        "grid.color": GRID, "grid.linewidth": 0.5, "axes.axisbelow": True,
        "axes.spines.top": False, "axes.spines.right": False,
        "lines.linewidth": 1.4, "lines.markersize": 4,
        "legend.frameon": False, "pdf.fonttype": 42, "savefig.dpi": 300,
    })


def check_min_font(fig):
    """Fail if any text in the figure is below the venue minimum at placed width."""
    small = [(t.get_text(), t.get_fontsize()) for t in fig.findobj(mpl.text.Text)
             if t.get_text().strip() and t.get_fontsize() < MIN_FONT_PT - 1e-6]
    if small:
        raise ValueError(f"text below {MIN_FONT_PT}pt: {small[:5]}")
