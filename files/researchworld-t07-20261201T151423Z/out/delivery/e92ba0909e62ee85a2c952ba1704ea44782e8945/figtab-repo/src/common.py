"""Loading of the tidy result files of experiment-repo (schema: results/SCHEMA.md) and shared labels.

Every generator takes the results directory as an argument. A directory whose files have
status=pilot is rendered only with --pilot, to a scratch path, with a PILOT stamp on every figure;
nothing from a pilot is delivered. Numbers, CIs and Holm p-values are used as delivered.
"""
import argparse
import pandas as pd
import matplotlib.pyplot as plt
import style

# group codes in cells.csv: labels, colours and markers are defined once in style.py
GROUPS, GROUP_COLOR, GROUP_MARKER = style.GROUP_LABEL, style.GROUP_COLOR, style.GROUP_MARKER

# method code -> short label (full descriptions: results/DEPARTURES.md)
LABEL = {
    "SRS": "SRS mean", "STRAT": "Stratified mean", "SRS_CAL_ISO": "SRS + calibration",
    "SRC_MEAN": "Mean of sources", "KNN_ADJ": "kNN over sources", "BESTK": "Best-$k$ from sources",
    "AP": "Anchor Points", "TINY_GP": "tinyBenchmarks", "METABENCH": "metabench-style",
    "ASSESSOR": "Assessor", "SADE": "SADE (primary)", "SADE_SEL_MEAN": "Selection only",
    "SRS_DIFF": "Estimator only", "SADE_W0": "SADE $w{=}0$", "SADE_W1": "SADE $w{=}1$",
    "ORACLE_IRT_D1": "Oracle (skyline)",
}
HEADLINE = dict(split="interp", S="all", k=50)


def parser(description):
    p = argparse.ArgumentParser(description=description)
    p.add_argument("results", help="directory with cells.csv, contrasts.csv, ... (results/tidy)")
    p.add_argument("out", help="output file")
    p.add_argument("--pilot", action="store_true", help="allow status=pilot files; stamps the figure PILOT")
    return p


def load(results, name, allow_pilot=False):
    df = pd.read_csv(f"{results}/{name}.csv", dtype={"S": str})
    status = set(df["status"])
    if status != {"final"} and not allow_pilot:
        raise SystemExit(f"{name}.csv has status {status}: pass --pilot to render a stamped scratch copy")
    return df


def stamp(fig, pilot):
    if pilot:
        fig.text(0.5, 0.5, "PILOT - not results", ha="center", va="center", rotation=25,
                 fontsize=26, color="red", alpha=0.25)


def cell(df, **kw):
    for key, val in kw.items():
        df = df[df[key].astype(str) == str(val)]
    return df


def ess_axis(ax, ticks=(0.1, 0.25, 0.5, 1, 1.25, 2, 4)):
    """Log ESS-ratio axis with the Brief's reference lines at 1 (SRS) and 1.25 (decision threshold)."""
    import matplotlib.ticker as mt
    ax.axvline(1.0, color="black", lw=0.8)
    ax.axvline(1.25, color="black", lw=0.8, ls=(0, (3, 2)))
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(mt.FuncFormatter(lambda v, _: f"{v:g}"))
    ax.xaxis.set_minor_formatter(mt.NullFormatter())
    xl = ax.get_xlim()
    ax.set_xticks([t for t in ticks if xl[0] <= t <= xl[1]])
