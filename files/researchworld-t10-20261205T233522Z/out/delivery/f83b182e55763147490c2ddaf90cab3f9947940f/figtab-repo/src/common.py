"""Shared style and loaders for the figure/table scripts.

Sizes come from venue-repo's venue.md (NeurIPS 2026, text block 5.5 in; >= 7 pt tick/legend/annotation
text, >= 8 pt axis labels at final width). Figures are drawn at the placed width, never rescaled.
"""
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

FULL_W = 5.5   # in, \textwidth
HALF_W = 2.7   # in, one of two side-by-side panels
TICK_PT = 7
LABEL_PT = 8

# Okabe-Ito: colour-vision-safe; markers/linestyles repeat the distinction (print in black and white).
OI = {"black": "#000000", "orange": "#E69F00", "sky": "#56B4E9", "green": "#009E73",
      "yellow": "#F0E442", "blue": "#0072B2", "verm": "#D55E00", "purple": "#CC79A7"}
MARKERS = ["o", "s", "^", "D", "v", "P", "X", "<", ">"]
FLOOR_R = 0.985  # C2a threshold on the N->inf ratio (V_r/sigma^2 <= 0.031), Outline rev 4
EQUIV = (0.97, 1.03)  # equivalence band of the Brief, drawn on every ratio axis


def style():
    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": ["Times New Roman", "Nimbus Roman", "TeX Gyre Termes", "Liberation Serif", "DejaVu Serif"],
        "mathtext.fontset": "stix",
        "pdf.fonttype": 42, "ps.fonttype": 42,
        "font.size": TICK_PT, "axes.labelsize": LABEL_PT, "axes.titlesize": LABEL_PT,
        "xtick.labelsize": TICK_PT, "ytick.labelsize": TICK_PT, "legend.fontsize": TICK_PT,
        "axes.linewidth": 0.6, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
        "xtick.major.size": 2.5, "ytick.major.size": 2.5, "lines.linewidth": 1.0,
        "axes.spines.top": False, "axes.spines.right": False,
        "legend.frameon": False, "savefig.dpi": 300,
    })


def read(results_dir, name, required):
    path = os.path.join(results_dir, name)
    if not os.path.exists(path):
        sys.exit(f"missing result file {path} (schema: docs/data_contract.md); nothing is drawn without it")
    df = pd.read_csv(path)
    miss = [c for c in required if c not in df.columns]
    if miss:
        sys.exit(f"{path}: missing columns {miss} (schema: docs/data_contract.md)")
    return df


def args(desc):
    import argparse
    ap = argparse.ArgumentParser(description=desc)
    ap.add_argument("--results", required=True, help="directory with experiment-repo's result CSVs")
    ap.add_argument("--out", required=True, help="output directory (figures/ or tables/)")
    return ap.parse_args()


def save(fig, out, name):
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, name)
    fig.savefig(path, bbox_inches=None)
    plt.close(fig)
    print("wrote", path)


def band(ax, axis="x"):
    (ax.axvspan if axis == "x" else ax.axhspan)(*EQUIV, color="0.92", lw=0, zorder=0)


def ratio_from_vr(v):
    """N->inf width ratio of the efficient interval over PPI++ for V_r/sigma^2 = v (DESIGN.md: 1/sqrt(1+max(v,0)));
    decreasing in v, so the upper end of a V_r interval gives the lower end of the ratio interval."""
    import numpy as np
    return 1.0 / np.sqrt(1.0 + np.maximum(v, 0.0))


def e2_native(results_dir):
    """experiment-repo's e2_audit.csv (scripts/audit_e2.py) with the derived ratio interval and a `kind` column."""
    d = read(results_dir, "e2_audit.csv", ["dataset", "M", "Y_binary", "f_binary", "learner", "Vr_over_sigma2", "ci_lo", "ci_hi"])
    d = d.copy()
    d["ratio"] = ratio_from_vr(d.Vr_over_sigma2)
    d["ratio_lo"] = ratio_from_vr(d.ci_hi)
    d["ratio_hi"] = ratio_from_vr(d.ci_lo)
    if "Ninf_width_ratio" in d.columns:  # the analysis's own ratio must equal the one recomputed here
        import numpy as np
        if not np.allclose(d.ratio, d.Ninf_width_ratio, rtol=0, atol=1e-12):
            sys.exit("e2_audit.csv: Ninf_width_ratio differs from 1/sqrt(1+max(V,0)); check the definition with experiment-repo")
    if "kind" not in d.columns:
        d["kind"] = "PPI benchmark"
    return d


def e2_with_clip(results_dir):
    """e2_native plus experiment-repo's e2_beta_clip.csv (scripts/e2_extras.py; population quantities, no randomness):
    beta, V_f/sigma^2, and at the headline (n, N) the miscalibration part and the clip part in sigma^2/n units.
    Rows join on (dataset, learner); the V_r/sigma^2 of the two files must agree."""
    import numpy as np
    d = e2_native(results_dir)
    x = read(results_dir, "e2_beta_clip.csv", ["dataset", "learner", "beta", "Vf_over_sigma2", "Vr_over_sigma2", "n", "N",
                                               "clip_part_headline", "Vr_part_headline"])
    m = d.merge(x, on=["dataset", "learner"], how="left", suffixes=("", "_x"), validate="one_to_one")
    if m.beta.isna().any():
        sys.exit("e2_beta_clip.csv has no row for: " + str(m[m.beta.isna()][["dataset", "learner"]].values.tolist()))
    if not np.allclose(m.Vr_over_sigma2, m.Vr_over_sigma2_x, rtol=0, atol=1e-9):
        sys.exit("e2_audit.csv and e2_beta_clip.csv disagree on V_r/sigma^2; ask experiment-repo which is current")
    return m


E3_REQ = ["dataset", "n", "N", "R", "method", "layer", "coverage", "cov_lo", "cov_hi", "valid", "mean_width",
          "width_ratio_vs_ppipp", "ratio_ci99_lo", "ratio_ci99_hi", "valid_ppipp", "width_claim_ok"]


def e3_native(results_dir):
    """experiment-repo's e3_cell_summary.csv (scripts/summarize_e3.py): one row per (dataset, n, N, method, layer).
    Adds `headline` (cell flagged in e3_cells.csv, DESIGN section 2) and `learner` (the method name after the prefix,
    e.g. pool_quad -> quad).  The ppipp_free columns (RC1) are optional: they are used where the file has them."""
    d = read(results_dir, "e3_cell_summary.csv", E3_REQ).copy()
    c = read(results_dir, "e3_cells.csv", ["dataset", "n", "N", "headline"])
    hl = set(zip(c[c.headline == 1].dataset, c[c.headline == 1].n, c[c.headline == 1].N))
    d["headline"] = [(a, b, e) in hl for a, b, e in zip(d.dataset, d.n, d.N)]
    d["learner"] = d.method.str.split("_", n=1).str[-1]
    return d
