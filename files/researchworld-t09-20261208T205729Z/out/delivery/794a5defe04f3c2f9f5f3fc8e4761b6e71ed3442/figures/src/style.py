"""Shared figure style: venue geometry, palette, helpers. All delivered figures import this."""
import os
import matplotlib as mpl

# (text width in, minimum type size pt). Placeholder until venue-repo fixes venue; NeurIPS-style default.
VENUES = {"neurips": (5.5, 7.0), "iclr": (5.5, 7.0), "icml": (6.75, 7.0)}
VENUE = os.environ.get("FIGTAB_VENUE", "neurips")
TEXT_W, MIN_PT = VENUES[VENUE]

# One colour per design / role, fixed across all figures (Okabe-Ito, colour-blind safe).
COL = {"bernoulli": "#0072B2", "complete": "#56B4E9", "gcr": "#D55E00",
       "gcr_div": "#CC79A7", "truth": "#000000", "fit": "#009E73", "grey": "#7f7f7f"}

def apply():
    mpl.rcParams.update({
        "font.size": MIN_PT + 1, "axes.labelsize": MIN_PT + 1, "axes.titlesize": MIN_PT + 1,
        "xtick.labelsize": MIN_PT, "ytick.labelsize": MIN_PT, "legend.fontsize": MIN_PT,
        "font.family": "serif", "mathtext.fontset": "cm",
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": 0.6, "lines.linewidth": 1.2, "pdf.fonttype": 42, "ps.fonttype": 42,
        "figure.dpi": 150, "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
    })

def fig_size(frac=1.0, aspect=0.4):
    """Size in inches for a float placed at `frac` of the text width."""
    w = TEXT_W * frac
    return (w, w * aspect)

def plain_log(*axes, which="xy"):
    """Log axes with plain decimal tick labels (0.01, 0.1, 1, 1000): matplotlib's 10^k mathtext exponents print at 0.7 of the font size."""
    from matplotlib.ticker import FuncFormatter, NullFormatter
    f = FuncFormatter(lambda v, _: f"{v:g}")
    for ax in axes:
        for a in which:
            axis = ax.xaxis if a == "x" else ax.yaxis
            axis.set_major_formatter(f); axis.set_minor_formatter(NullFormatter())

def check_min_type(fig):
    """Raise if any text in `fig` is below the venue minimum (figure is built at the placed size)."""
    fig.canvas.draw()                                        # tick labels exist only after a draw
    bad = [(t.get_text(), t.get_fontsize()) for t in fig.findobj(mpl.text.Text)
           if t.get_text().strip() and t.get_fontsize() < MIN_PT - 1e-6]
    bad += [(t.get_text(), "superscript") for t in fig.findobj(mpl.text.Text) if "$" in t.get_text() and ("^" in t.get_text() or "_" in t.get_text())]
    if bad:
        raise ValueError(f"text below {MIN_PT}pt: {bad[:5]}")

# Designs: colour AND marker (legible in greyscale); names as printed.
DESIGN = {"bern": ("Bernoulli", COL["bernoulli"], "o"), "complete": ("Complete", COL["complete"], "s"),
          "gcr": ("Graph-cluster", COL["gcr"], "^"), "gcr_div": ("Diversified GCR", COL["gcr_div"], "D")}

# Learners: colour AND marker, disjoint from the design colours above.
LEARNER = {"ols_frac": ("OLS (fraction)", "#009E73", "o"), "ols_quad": ("OLS + quadratic", "#E69F00", "^"),
           "lasso": ("lasso", "#7f7f7f", "D"), "gbm": ("boosting", "#000000", "s"), "oracle": ("oracle", "#000000", "x")}

def tex_wrap(lines, sep=3):
    """Wrap a tabular fragment so it prints at 8 pt (\\footnotesize of a 10 pt body, above the 7 pt floor) with tight column padding."""
    head = [l for l in lines if l.startswith("%")]
    body = [l for l in lines if not l.startswith("%")]
    return head + [r"{\footnotesize\setlength{\tabcolsep}{%dpt}" % sep] + body + ["}"]
