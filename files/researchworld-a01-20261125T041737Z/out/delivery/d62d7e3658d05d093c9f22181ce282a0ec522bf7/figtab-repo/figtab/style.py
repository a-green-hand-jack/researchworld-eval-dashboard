"""Shared style, input validation and number formatting for every figure and table script.

Type sizes and widths come from the venue (NeurIPS 2026, venue/venue.md in paper-repo): text block 5.5 in, figure text >= 7 pt.
Override with --text-width / --font-pt.
"""
import argparse
import json
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

COL_W = 2.6    # in, one of two side-by-side panels (NeurIPS 2026, one column layout)
TEXT_W = 5.5   # in, NeurIPS 2026 text block (venue.md)
FONT_PT = 7.0  # smallest text in a figure at placed width (venue-repo recommendation: >= 7 pt)

# Okabe-Ito: colour-blind safe; one colour and marker per rule, the same in every figure.
RULES = {
    "mean":      ("mean",            "#000000", "o"),
    "zmean":     ("z-scored mean",   "#666666", "s"),
    "median":    ("median",          "#0072B2", "^"),
    "min":       ("min",             "#D55E00", "v"),
    "max":       ("max",             "#B8A800", "P"),
    "pow2":      ("power mean p=2",  "#CC79A7", "D"),
    "pow-1":     ("power mean p=-1", "#56B4E9", "X"),
    "geo":       ("geometric mean",  "#009E73", "h"),
    "pow3":      ("power mean p=3",  "#7B3294", "p"),
    "pow0.5":    ("power mean p=0.5", "#1B7837", "H"),
    "borda":     ("Borda",           "#E69F00", "*"),
    "copeland":  ("Copeland",        "#882255", "<"),
    "plurality": ("plurality",       "#44AA99", ">"),
}
BOARDS = {
    "helm_mmlu": ("HELM MMLU (57 tasks, 79 models)", "#0072B2"),
    "oll":       ("Open LLM Leaderboard (6 tasks)",   "#D55E00"),
    "oll_sub":   ("OLL-sub",                          "#009E73"),
}


def rule_style(rule):
    if rule not in RULES and rule.startswith("L") and rule[1:].isdigit():  # k-th-largest rule other than max/median/min
        return f"{rule[1:]}-th largest", "#999999", "d"
    if rule not in RULES:
        print(f"warning: rule '{rule}' has no entry in style.RULES; using grey", file=sys.stderr)
        return rule, "#999999", "o"
    return RULES[rule]


def parser(desc):
    p = argparse.ArgumentParser(description=desc)
    p.add_argument("--results", required=True, help="directory with the result CSV files of experiment-repo")
    p.add_argument("--out", required=True, help="output directory")
    p.add_argument("--col-width", type=float, default=COL_W)
    p.add_argument("--text-width", type=float, default=TEXT_W)
    p.add_argument("--font-pt", type=float, default=FONT_PT)
    return p


def apply_rc(font_pt):
    plt.rcParams.update({
        "font.family": "serif", "font.serif": ["Liberation Serif", "STIXGeneral", "DejaVu Serif"],  # Times-like, as the NeurIPS kit (ptm)
        "mathtext.fontset": "stix",
        "font.size": font_pt, "axes.labelsize": font_pt, "axes.titlesize": font_pt,
        "xtick.labelsize": font_pt, "ytick.labelsize": font_pt, "legend.fontsize": font_pt,
        "axes.linewidth": 0.5, "xtick.major.width": 0.5, "ytick.major.width": 0.5,
        "xtick.major.size": 2.5, "ytick.major.size": 2.5, "lines.linewidth": 1.0, "lines.markersize": 3.5,
        "axes.spines.top": False, "axes.spines.right": False,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.dpi": 300,
        "legend.frameon": False, "axes.grid": False,
    })


def load(results, name, columns, levels=None, dtype=None, meta_name=None):
    """Read results/<name>.csv; fail on a missing file, meta file, column or unknown level.
    meta_name: read the meta file of another result file (a stand-in, recorded in the returned meta) when <name> has none yet."""
    path = os.path.join(results, name + ".csv")
    meta = os.path.join(results, (meta_name or name) + ".meta.json")
    for f in (path, meta):
        if not os.path.exists(f):
            sys.exit(f"missing input {f}: no figure is drawn without the result file and its meta file")
    df = pd.read_csv(path, na_values=["NA"], dtype=dtype)
    miss = [c for c in columns if c not in df.columns]
    if miss:
        sys.exit(f"{path}: missing columns {miss}")
    for col, ok in (levels or {}).items():
        bad = sorted(set(df[col].dropna().astype(str)) - set(ok))
        if bad:
            sys.exit(f"{path}: unknown {col} values {bad}")
    with open(meta) as fh:
        m = json.load(fh)
    if meta_name:
        m = dict(m, meta_stand_in=f"{meta_name}.meta.json (no {name}.meta.json)")
    return df, m


def save(fig, out, stem, meta_used):
    os.makedirs(out, exist_ok=True)
    fig.savefig(os.path.join(out, stem + ".pdf"))  # constrained layout: page size = placed size, no cropping
    with open(os.path.join(out, stem + ".inputs.json"), "w") as fh:
        json.dump(meta_used, fh, indent=1, sort_keys=True, default=str)
    plt.close(fig)


def fmt(x, nd=2):
    """Format a number for a table: fixed significant digits; missing as an en dash."""
    if pd.isna(x):
        return "--"
    if abs(x) >= 100:
        return f"{x:.0f}"
    if abs(x) >= 10:
        return f"{x:.1f}"
    return f"{x:.{nd}f}"


def fmt_ci(mid, lo, hi, nd=2):
    return f"{fmt(mid, nd)} [{fmt(lo, nd)}, {fmt(hi, nd)}]"


def newfig(width, height, nrows, ncols, **kw):
    """Constrained layout, exact width: the PDF has the placed width so the type size is the printed size."""
    return plt.subplots(nrows, ncols, figsize=(width, height), squeeze=False, layout="constrained", **kw)


def plain_log(ax, axis="x", minor_labels=False):
    """Log axis with plain decimal labels (no 10^x mathtext, which prints below the venue minimum).
    minor_labels: also label the 2, 3, 5 multiples (useful when the range spans less than a decade)."""
    import math

    from matplotlib.ticker import FuncFormatter, NullFormatter
    ax_ = ax.xaxis if axis == "x" else ax.yaxis
    ax_.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    if minor_labels:
        ax_.set_minor_formatter(FuncFormatter(
            lambda v, _: f"{v:g}" if v > 0 and round(v / 10 ** math.floor(math.log10(v))) in (2, 3, 5) else ""))
    else:
        ax_.set_minor_formatter(NullFormatter())


def legend_below(fig, ax, ncol, extra=()):
    """extra: (handle, label) pairs appended after the axis' own entries."""
    h, l = ax.get_legend_handles_labels()
    for eh, el in extra:
        h.append(eh)
        l.append(el)
    fig.legend(h, l, loc="outside lower center", ncol=ncol, handlelength=1.6, columnspacing=1.2)
