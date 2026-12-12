"""Shared figure style: one colour/marker per method across every figure.

Widths are parameters (inches) set from the venue template; fonts are chosen so
that the smallest text is >= MIN_PT at the placed width (figures are drawn at
their placed size, never rescaled in LaTeX).
"""
import matplotlib as mpl
import os, subprocess, datetime

MIN_PT = 8.0  # venue asks >= 7 pt at placed size; we keep 8
# Okabe-Ito colour-blind-safe palette
PALETTE = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#000000", "#999999"]
MARKERS = ["o", "s", "^", "D", "v", "P", "X", "*"]
_assigned = {}


def method_style(name):
    """Stable (colour, marker) per method name, in order of first request."""
    if name not in _assigned:
        i = len(_assigned) % len(PALETTE)
        _assigned[name] = (PALETTE[i], MARKERS[i])
    return _assigned[name]


def apply(base_pt=8.5):
    mpl.rcParams.update({
        "font.size": base_pt, "axes.labelsize": base_pt, "axes.titlesize": base_pt,
        "xtick.labelsize": MIN_PT, "ytick.labelsize": MIN_PT, "legend.fontsize": MIN_PT, "legend.title_fontsize": MIN_PT,
        "font.family": "serif", "font.serif": ["Liberation Serif", "STIXGeneral", "DejaVu Serif"], "mathtext.fontset": "stix", "pdf.fonttype": 42, "ps.fonttype": 42,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.alpha": 0.25, "grid.linewidth": 0.5,
        "lines.linewidth": 1.4, "lines.markersize": 3.5,
        "figure.dpi": 150, "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
    })


# display names of the selectors / predictors / datasets as the paper writes them
SEL_NAME = {"random": "random", "maxvar": "max-variance", "hub": "hub", "medoids": "medoids", "pivqr": "pivoted QR",
            "stratified": "stratified", "lomo_fa": "greedy LOMO", "greedyA_fa": "greedy A-optimal",
            "greedyA_emp": "greedy A-opt. (emp. cov.)", "greedyA_avail": "greedy A-opt. (per model)",
            "greedyA_tgt": "greedy A-opt. (target-aware)", "LOBO": "all others (ref.)", "none": "none"}
PRED_NAME = {"fa": "FA", "ridge": "ridge", "knn": "kNN", "mean": "column mean", "gauss": "Gaussian",
             "pcaridge": "PCA-ridge", "additive": "additive", "softimpute": "soft-impute"}
# short names; sizes are read from results/datasets.csv
DATA_NAME = {"mteb_eng_v2": "MTEB(eng,v2)", "mteb_eng_v1": "MTEB(eng,v1)", "mteb_multi": "MTEB(multi)",
             "olb": "Open LLM LB", "helm_lite": "HELM Lite", "mteb_sparse": "MTEB (all, sparse)"}
DATA_ORDER = ["mteb_eng_v2", "mteb_eng_v1", "mteb_multi", "helm_lite", "olb"]
# one colour per selector, used by every figure
SEL_COLOR = {"random": "#999999", "maxvar": "#E69F00", "hub": "#56B4E9", "medoids": "#009E73", "pivqr": "#CC79A7",
             "stratified": "#882255", "greedyA_avail": "#D55E00", "greedyA_tgt": "#6A3D9A", "lomo_fa": "#0072B2", "greedyA_fa": "#0072B2", "greedyA_emp": "#000000"}
SEL_MARK = {"random": "o", "maxvar": "v", "hub": "^", "medoids": "s", "pivqr": "P", "stratified": "X",
            "lomo_fa": "D", "greedyA_fa": "D", "greedyA_emp": "*", "greedyA_avail": "H", "greedyA_tgt": "p"}


def provenance(results_dir, out, files, note):
    """Write OUT.txt: which result files (and which commit of experiment-repo) the figure was computed from."""
    try:
        rev = subprocess.check_output(["git", "-C", results_dir, "rev-parse", "HEAD"], text=True).strip()
    except Exception:
        rev = "unknown"
    with open(os.path.splitext(out)[0] + ".txt", "w") as f:
        f.write(f"output: {os.path.basename(out)}\nresults checkout commit: {rev}\nfiles: {', '.join(files)}\n{note}\n")


def logk_axis(ax, kmax):
    """Log-k axis with plain integer ticks."""
    ticks = [x for x in ((1, 2, 5, 10, 30) if kmax >= 30 else (1, 2, 5, 10, 20)) if x <= kmax]
    ax.set_xscale("log"); ax.minorticks_off(); ax.set_xticks(ticks); ax.set_xticklabels([str(x) for x in ticks])
    ax.set_xlim(0.85, kmax * 1.15)


def load_curves(res, experiment, metric, datasets=None):
    """[(dataset, rows)] of results/curves_<dataset>.csv for one experiment and metric, in paper order, plus file names / notes."""
    import pandas as pd
    parts, files, notes = [], [], []
    for d in (datasets or DATA_ORDER):
        f = os.path.join(res, f"curves_{d}.csv")
        if not os.path.exists(f):
            continue
        t = pd.read_csv(f)
        t = t[(t.experiment == experiment) & (t.metric == metric)]
        if len(t):
            parts.append((d, t)); files.append(os.path.basename(f))
            notes.append(f"{d}: n_seeds={int(t.n_seeds.min())}-{int(t.n_seeds.max())}, n_heldout_models={int(t.n_heldout_models.max())}")
    return parts, files, notes
