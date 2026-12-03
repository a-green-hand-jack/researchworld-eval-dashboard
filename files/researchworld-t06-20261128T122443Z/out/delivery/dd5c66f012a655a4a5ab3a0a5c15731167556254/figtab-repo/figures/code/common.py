"""Loading of the result tables and provenance, shared by the figure and table scripts.

Inputs are read only from `results/tables/*.csv` of the delivery root (`paper-repo` `dev`),
passed as `--results`; nothing is typed by hand. Every output writes a provenance record.
"""
import hashlib, json, os
import numpy as np
import pandas as pd
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
import style

W = style.VENUE["text_w"]
PT = style.VENUE["min_pt"]


def table(results, name):
    return pd.read_csv(os.path.join(results, "results", "tables", name + ".csv"))


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


# paper item of each output file (numbers as printed in the paper)
PAPER_ITEM = {
    "fig2_validity": "Figure 1", "fig1_reversal_vs_budget": "Figure 2", "fig3_flip_budgets": "Figure 3",
    "fig4_decomposition_and_test": "Figure 4", "fig6_paired_contrasts": "Figure 5", "fig7_bootstrap_sd": "Figure 6",
    "table1_datasets": "Table 1", "table2_main_results": "Table 2", "tableA_arena55k": "Table 3",
    "tableA_mtbench": "Table 4", "tableA_versions": "Table 5"}


def provenance(out_dir, name, results, inputs, script, note=""):
    """Record what an output was computed from: the input tables (sha256), the script and what the output is."""
    rec = {"paper_item": PAPER_ITEM[name], "output": name, "script": script, "note": note,
           "inputs": {i + ".csv": sha256(os.path.join(results, "results", "tables", i + ".csv")) for i in inputs}}
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, name + ".json"), "w") as f:
        json.dump(rec, f, indent=1)


def panel_label(ax, s):
    ax.text(-0.02, 1.02, s, transform=ax.transAxes, fontweight="bold", ha="right", va="bottom")


def _plain(v, _pos=None):
    return f"{v:g}"


def save(fig, out, name):
    """Write the vector PDF. Log axes get plain decimal tick labels (0.01, 1, 100), not 10^x, so that
    no tick label is set in the 70% exponent size."""
    from matplotlib.ticker import FuncFormatter, NullFormatter
    for ax in fig.axes:
        for axis, scale in ((ax.xaxis, ax.get_xscale()), (ax.yaxis, ax.get_yscale())):
            if scale == "log":
                axis.set_major_formatter(FuncFormatter(_plain))
                axis.set_minor_formatter(NullFormatter())
    os.makedirs(out, exist_ok=True)
    fig.savefig(os.path.join(out, name + ".pdf"))
    plt.close(fig)
