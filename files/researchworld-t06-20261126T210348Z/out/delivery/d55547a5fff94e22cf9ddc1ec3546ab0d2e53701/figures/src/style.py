"""Shared figure style: fixed dataset colour/marker, venue sizes, helpers.

Figures are drawn at their final printed width (no scaling in LaTeX), so the
font sizes below are the printed sizes. Venue numbers come from venue-repo and
are set in VENUE below; nothing else in the figure code hard-codes a size.
"""
import matplotlib as mpl

# From venue-repo#3: NeurIPS 2026, one column, text block 5.5 in; two side panels 2.7 in each.
# The venue sets no minimum inside figures; our working rule: ticks/legend/annotation >= 7 pt,
# axis labels >= 8 pt (apply() uses one floor, so all text is >= 8 pt unless a call lowers it to 7).
VENUE = {"text_width_in": 5.5, "half_width_in": 2.7, "min_font_pt": 7, "label_font_pt": 8}

# Okabe-Ito (colour-blind safe); one colour + marker per dataset, same in every figure.
DATASETS = {  # key as in results/tables/datasets.csv of experiment-repo
    "arena": ("Arena 55k (crowd)",         "#0072B2", "o"),
    "mth":   ("MT-Bench human (expert)",   "#D55E00", "s"),
    "mtg":   ("MT-Bench GPT-4 (judge)",    "#009E73", "^"),
    "nba":   ("NBA (sports)",              "#CC79A7", "D"),
    "judge": ("Arena LLM-judge",           "#E69F00", "v"),
}


def apply(width_in, min_font_pt):
    """Set rcParams so every text element prints at >= min_font_pt at width_in."""
    mpl.rcParams.update({
        "pdf.fonttype": 42, "ps.fonttype": 42,
        "font.family": "serif", "mathtext.fontset": "cm",
        "font.size": min_font_pt, "axes.labelsize": min_font_pt,
        "xtick.labelsize": min_font_pt, "ytick.labelsize": min_font_pt,
        "legend.fontsize": min_font_pt, "axes.titlesize": min_font_pt,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": 0.6, "lines.linewidth": 1.2, "lines.markersize": 3.5,
        "grid.linewidth": 0.4, "grid.alpha": 0.35, "legend.frameon": False,
        "figure.figsize": (width_in, width_in * 0.45),
    })


def plain_log(ax):
    """Major tick labels of a log axis as plain decimals (0.001, 1, 100000), not 10^k: the exponent of a
    mathtext 10^k prints at 70% of the tick size, below the 7 pt floor."""
    import math
    from matplotlib.ticker import FuncFormatter
    def fmt(v, _):
        if v <= 0: return ""
        return f"{v:.0f}" if v >= 1 else f"{v:.{max(0, math.ceil(-math.log10(v) - 1e-9))}f}"
    from matplotlib.ticker import LogLocator, NullFormatter
    for a in (ax.xaxis, ax.yaxis):
        if a.get_scale() != "log": continue
        lo, hi = a.get_view_interval()
        if a is ax.xaxis and math.log10(hi / lo) > 4.5:   # decade labels collide along a half-width x axis: label every second decade
            a.set_major_locator(LogLocator(base=100, numticks=20))
            a.set_minor_locator(LogLocator(base=10, subs=(1.0,), numticks=20)); a.set_minor_formatter(NullFormatter())
        a.set_major_formatter(FuncFormatter(fmt))


def check_fonts(fig, min_font_pt):
    """Fail if any text in fig prints below min_font_pt."""
    small = [(t.get_text(), t.get_fontsize()) for t in fig.findobj(mpl.text.Text)
             if t.get_text().strip() and t.get_fontsize() < min_font_pt - 1e-6]
    if small:
        raise ValueError(f"text below {min_font_pt} pt: {small[:5]}")


def provenance(results_dir, files):
    """One line saying which result files (and which commit of their repo) a figure read."""
    import subprocess
    try:
        c = subprocess.check_output(["git", "-C", str(results_dir), "rev-parse", "HEAD"], text=True).strip()
    except Exception:
        c = "unknown"
    return f"read {', '.join(files)} from {results_dir} at commit {c}"


def binned(x, y, nbins=8):
    """Median and 10/90% of y in log-spaced bins of x; for a dataset too large to draw as points."""
    import numpy as np
    x, y = np.asarray(x, float), np.asarray(y, float)
    edges = np.exp(np.linspace(np.log(x.min()), np.log(x.max()), nbins + 1))
    out = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (x >= lo) & (x <= hi)
        if m.sum() >= 5:
            out.append((np.sqrt(lo * hi), *np.quantile(y[m], [0.5, 0.1, 0.9])))
    return np.array(out).T if out else np.empty((4, 0))


def check_width(path, max_in):
    """Fail if the saved PDF is wider than the width the document places it at (it would be scaled down)."""
    import pymupdf as fitz
    w = fitz.open(path)[0].rect.width / 72
    if w > max_in + 1e-3:
        raise ValueError(f"{path} is {w:.2f} in wide, placed at {max_in} in")
    return w


def pair_key(cid):
    """Join key for a pair-order conclusion id: noise.csv writes 'a~b', conclusions/attacks 'a>b' (the
    ranked order), so match on the unordered pair. Returns None for non pair-order ids."""
    import re
    p = str(cid).split("|")
    if len(p) != 5 or p[3] != "pair_order":
        return None
    items = sorted(re.split(r"[>~]", p[4]))
    return "|".join(p[:4] + items)


def dataset_handles(keys):
    """Opaque legend handles and labels for datasets drawn faint (clouds), in DATASETS order."""
    from matplotlib.lines import Line2D
    ks = [k for k in DATASETS if k in keys]
    return ([Line2D([], [], marker=DATASETS[k][2], color=DATASETS[k][1], ls="none", ms=4.5, mec="none") for k in ks],
            [DATASETS[k][0] for k in ks])
