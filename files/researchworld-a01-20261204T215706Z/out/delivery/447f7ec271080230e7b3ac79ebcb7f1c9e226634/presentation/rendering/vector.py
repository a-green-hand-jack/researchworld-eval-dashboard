"""ICML vector-figure styles and Type 1 PDF export at physical placement size."""

from datetime import datetime, timezone
from pathlib import Path

# LaTeX uses 72.27 pt/in; PDF PostScript points are 72 bp/in.
_TEX_PER_PDF_POINT = 72.27 / 72
ICML_FULL_WIDTH = 6.75
ICML_COLUMN_WIDTH = 3.25
TARGET_MIN_FONT_BP = 9  # house target; the venue's figure-label guidance is qualitative


def tex_font_size(pdf_points: float) -> float:
    return pdf_points * _TEX_PER_PDF_POINT


def icml_style(min_font_bp: float) -> dict:
    if min_font_bp < TARGET_MIN_FONT_BP:
        raise ValueError("use at least 9 pt at final figure width")
    minimum = tex_font_size(min_font_bp)
    return {
        "font.family": "sans-serif",
        "font.size": minimum,
        "axes.labelsize": tex_font_size(min_font_bp + 0.5),
        "axes.titlesize": tex_font_size(min_font_bp + 0.5),
        "axes.edgecolor": "#333333",
        "axes.linewidth": 0.65,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.titlepad": 3,
        "axes.axisbelow": True,
        "axes.formatter.useoffset": False,
        "figure.facecolor": "white",
        "savefig.facecolor": "white",
        "savefig.transparent": False,
        "xtick.labelsize": minimum,
        "ytick.labelsize": minimum,
        "xtick.major.size": 2.4,
        "ytick.major.size": 2.4,
        "xtick.major.pad": 2.6,
        "ytick.major.pad": 2.6,
        "pgf.texsystem": "pdflatex",
        "pgf.rcfonts": False,
        "pgf.preamble": (r"\usepackage[T1]{fontenc}\usepackage{helvet}"
                         r"\input{glyphtounicode}\pdfgentounicode=1\pagestyle{empty}"
                         r"\pdfinfoomitdate=1\pdftrailerid{}"),
    }


def save_vector(fig, output: Path, title: str) -> None:
    """Compile the PGF figure alone with embedded Type 1 TeX/URW fonts."""
    if output.suffix != ".pdf":
        raise ValueError("vector figure output must end in .pdf")
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, backend="pgf", format="pdf", metadata={
        "Title": title, "Creator": "Matplotlib + PGF",
        "CreationDate": datetime(1970, 1, 1, tzinfo=timezone.utc), "ModDate": None,
    })
