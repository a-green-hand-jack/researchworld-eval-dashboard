"""Physical-size styles and typography checks for the paper's vector figures."""

from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import pymupdf


# NeurIPS text width. Figure labels are sized in PDF points at 100% placement.
WIDTH_IN = 5.5
MIN_LABEL_PT = 8
LABEL_PT = 9
INK = "#1F262D"
BLUE = "#0072B2"
VERMILION = "#BA3C18"
GREEN = "#00765D"
GRAY = "#65656B"
GRID = "#DEE3E8"


def setup():
    mpl.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": LABEL_PT,
        "axes.labelsize": LABEL_PT,
        "axes.titlesize": LABEL_PT,
        "axes.labelpad": 3,
        "axes.titlepad": 4,
        "axes.linewidth": 0.65,
        "axes.spines.right": False,
        "axes.spines.top": False,
        "axes.edgecolor": INK,
        "axes.labelcolor": INK,
        "axes.axisbelow": True,
        "mathtext.fontset": "dejavusans",
        "text.color": INK,
        "xtick.color": INK,
        "ytick.color": INK,
        "xtick.labelsize": LABEL_PT,
        "ytick.labelsize": LABEL_PT,
        "xtick.major.size": 3,
        "ytick.major.size": 3,
        "legend.fontsize": LABEL_PT,
        "legend.frameon": False,
        "grid.color": GRID,
        "grid.linewidth": 0.65,
        "pdf.fonttype": 42,
        "pdf.use14corefonts": False,
        "savefig.facecolor": "white",
    })


def panel(ax, letter, name):
    ax.set_title(f"{letter}  {name}", loc="left", fontweight="bold")


def audit_pdf(path, placed_width=WIDTH_IN):
    """Check the vector page width, text presence, label size and crop bounds."""
    with pymupdf.open(path) as pdf:
        if len(pdf) != 1:
            raise ValueError(f"Expected a one-page figure: {path}")
        page = pdf[0]
        if any(font[2] == "Type3" for font in page.get_fonts()):
            raise ValueError(f"Unexpected Type 3 font: {path}")
        if abs(page.rect.width / 72 - WIDTH_IN) > 0.01:
            raise ValueError(f"Unexpected native width ({page.rect.width / 72:g} in): {path}")
        scale = placed_width * 72 / page.rect.width
        spans = [span for block in page.get_text("dict")["blocks"] if "lines" in block
                 for line in block["lines"] for span in line["spans"] if span["text"].strip()]
        if not spans:
            raise ValueError(f"Missing embedded figure labels: {path}")
        for span in spans:
            if span["size"] * scale < MIN_LABEL_PT - 0.05:
                raise ValueError(f"{path}: {span['text']!r} is {span['size'] * scale:.2f} pt")
            if not (page.rect + (-1, -1, 1, 1)).contains(pymupdf.Rect(span["bbox"])):
                raise ValueError(f"{path}: {span['text']!r} outside figure page")
        return min(span["size"] * scale for span in spans)


def save(fig, path):
    """Save unchanged page width with deterministic PDF metadata."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, metadata={"CreationDate": None, "ModDate": None})
    plt.close(fig)
    return audit_pdf(path)
