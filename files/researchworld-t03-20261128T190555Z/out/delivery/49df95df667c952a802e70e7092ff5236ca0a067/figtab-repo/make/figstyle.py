"""Shared style for the paper's figures: NeurIPS 2026, one column, text width 5.5 in.

All text is >= 7 pt at printed size; figures are saved at their placed width, so
no rescaling happens in LaTeX (\\includegraphics must not use a width other than
the figure's own, see FULL / HALF).
"""
import matplotlib as mpl

FULL = 5.5      # in, text width
HALF = 2.7      # in, one of two side-by-side panels
MIN_PT = 7.0

# Okabe-Ito (colour-blind safe); each series also gets a marker and a line style.
PALETTE = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#000000"]
MARKERS = ["o", "s", "^", "D", "v", "P", "X"]
LINES = ["-", "--", "-.", ":", (0, (5, 1)), (0, (3, 1, 1, 1)), "-"]


def apply():
    # mathtext shrinks sub/superscripts to 0.7 of the font size (5.6 pt in an 8 pt label); 0.875 keeps them at >= 7 pt
    from matplotlib import _mathtext
    _mathtext.SHRINK_FACTOR = 0.875
    mpl.rcParams.update({
        "pdf.fonttype": 42, "ps.fonttype": 42,
        "font.family": "serif", "font.serif": ["Times New Roman", "Nimbus Roman", "Liberation Serif", "DejaVu Serif"],
        "mathtext.fontset": "stix",
        "font.size": 8, "axes.labelsize": 8, "axes.titlesize": 8,
        "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7,
        "axes.linewidth": 0.6, "lines.linewidth": 1.1, "lines.markersize": 3.5,
        "xtick.major.width": 0.6, "ytick.major.width": 0.6,
        "axes.spines.top": False, "axes.spines.right": False,
        "legend.frameon": False, "figure.dpi": 150, "savefig.dpi": 300,
        "axes.prop_cycle": mpl.cycler(color=PALETTE),
        "figure.constrained_layout.use": True,
    })


def check_text_size(fig, min_pt=MIN_PT):
    """Return the smallest font size (pt) among all text artists of fig; raise if below min_pt."""
    sizes = [t.get_fontsize() for t in fig.findobj(mpl.text.Text) if t.get_text().strip()]
    lo = min(sizes) if sizes else None
    if lo is not None and lo < min_pt:
        raise ValueError(f"text of {lo} pt < {min_pt} pt")
    return lo


def check_pdf_text(path, min_pt=MIN_PT):
    """Smallest font size (pt) of any text span in the rendered PDF (sub/superscripts included); raise if below min_pt."""
    import pymupdf
    page = pymupdf.open(path)[0]
    sizes = [s["size"] for b in page.get_text("dict")["blocks"] for l in b.get("lines", []) for s in l["spans"] if s["text"].strip()]
    lo = min(sizes)
    if lo < min_pt - 0.05:
        raise ValueError(f"{path}: rendered text of {lo:.1f} pt < {min_pt} pt")
    return lo


def save(fig, path, width_in):
    """Save vector PDF at its placed width (no bbox_inches='tight': the page size is the placed size)."""
    w, h = fig.get_size_inches()
    assert abs(w - width_in) < 1e-6 and w <= FULL + 1e-6, (w, width_in)
    check_text_size(fig)
    fig.savefig(path, format="pdf")
    check_pdf_text(path)
    return w, h


MODEL_LABEL = {"lr": "LR", "gbdt": "XGBoost", "mlp": "MLP", "rf": "RF"}
MODEL_STYLE = {"lr": dict(marker="o", ls="-"), "gbdt": dict(marker="s", ls="--"),
               "mlp": dict(marker="^", ls="-."), "rf": dict(marker="D", ls=":")}
DATASET_COLOR = {"german": "#0072B2", "acspub": "#D55E00", "arrhythmia": "#009E73", "acs": "#CC79A7", "pima": "#E69F00"}
DATASET_LABEL = {"german": "German ($d$=20)", "acspub": "ACS-pub ($d$=18)", "arrhythmia": "Arrhythmia ($d$=262)",
                 "acs": "ACS ($d$=10)", "pima": "Pima ($d$=8)"}
