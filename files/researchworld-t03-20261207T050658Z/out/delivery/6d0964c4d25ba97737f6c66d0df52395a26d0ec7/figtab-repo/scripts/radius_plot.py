#!/usr/bin/env python3
"""Render the empirical radius/error diagnostic, with an analytic E=rho guide."""
import argparse
import math
from pathlib import Path
import platform

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pyarrow.parquet as pq

from heldout_displays import DATASET, MODEL, digest, load_source, write


COLUMNS = ("dataset", "model", "case", "method", "cap", "repeat", "rho", "error", "mismatch",
           "outcome", "stratum", "radius_limit", "tied", "scale_floored")


def choose_scale(maximum):
    """Use a common zero-preserving compressed axis only for a wide range."""
    if maximum <= .3:
        extent = max(.05, math.ceil(maximum / .05) * .05)
        return (float, np.linspace(0., extent, 4), extent, "linear")
    raw_ticks = [0., .1]
    while raw_ticks[-1] < maximum:
        raw_ticks.append(raw_ticks[-1] * 10)
    # Apply the same monotone mapping to radius and error: order and the
    # sufficient region survive the compression. Printed tick labels are raw.
    return (lambda u: math.log10(1 + 100*u), raw_ticks, raw_ticks[-1], "log10(1 + value / 0.01)")


def select(run, src):
    path = run / "results/trials_scored.parquet"
    tbl = pq.read_table(path, columns=list(COLUMNS), filters=[
        ("method", "=", src.primary_method), ("cap", "=", src.primary_cap), ("model", "!=", "LR")])
    records = {cell: [] for cell in src.nl}
    keys = set()
    for row in tbl.to_pylist():
        cell = (row["dataset"], row["model"])
        key = (*cell, row["case"], row["repeat"])
        if key in keys:
            raise ValueError(f"duplicate scored trial {key!r}")
        keys.add(key)
        records[cell].append({**row, "id": "/".join(map(str, key))})
    for cell, rows in records.items():
        if len(rows) != src.scheduled[(*cell, src.primary_cap, src.primary_method)]:
            raise ValueError(f"scored trials and locked roster disagree for C-GAP {cell}")
        if len({r["case"] for r in rows}) != src.n[cell]:
            raise ValueError(f"scored trials and case count disagree for C-GAP {cell}")
    return records, path


def has_coordinates(row):
    rho, err = row["rho"], row["error"]
    if rho is None or err is None:
        return False
    if not all(math.isfinite(val) and val >= 0 for val in (rho, err)) or type(row["mismatch"]) is not bool:
        raise ValueError(f"invalid valid-reference diagnostic coordinates/outcome: {row['id']}")
    return True


def layer(row, x, y):
    return {"id": row["id"], "x": x, "y": y, "lo": None, "hi": None, "planned": 1, "eligible": 1,
            "attempted": 1, "used": 1, "events": int(row["mismatch"]), "unit": "one attempted run",
            "series": "signed mismatch" if row["mismatch"] else "signed match", "layer": "observed",
            "slice": f"held-out/{row['dataset']}/{row['model']}", "uncertainty": "none", "method": "none",
            "display": "main", "note": "", "rho": row["rho"], "error": row["error"],
            **{k: row[k] for k in ("stratum", "radius_limit", "tied", "scale_floored")}}


def render(records, asset):
    present = {cell: [r for r in rows if has_coordinates(r)] for cell, rows in records.items()}
    max_coord = max((max(r["rho"], r["error"]) for rows in present.values() for r in rows), default=0.)
    transform, ticks, extent, scale_name = choose_scale(max_coord)
    upper = transform(extent)
    pad = .035 * upper
    axis = {name: {"scale": "linear", "min": -pad, "max": upper + pad, "unit": f"{scale_name} display coordinate"}
            for name in ("x", "y")}
    fig, axes = plt.subplots(2, 3, figsize=(5.5, 4.15), gridspec_kw={"wspace": .26, "hspace": .64})
    fig.subplots_adjust(left=.102, right=.979, top=.887, bottom=.172)
    if len(records) > axes.size:
        raise ValueError("too many predictors for radius layout; split the asset at native size")
    expected, observed = [], []
    for ax in axes.flat:
        ax.set_visible(False)
    match_style = dict(marker="o", s=6, linewidths=0, c="#1c6588", alpha=.29, zorder=2)
    mismatch_style = dict(marker="x", s=13, linewidths=.66, c="#862e08", alpha=.75, zorder=3)
    for ax, (cell, rows) in zip(axes.flat, present.items()):
        d, m = cell
        pan = f"{d}/{m}"
        ax.set_visible(True)
        ax.set_title(f"{DATASET[d]} {MODEL[m]}\n{len(rows):,} / {len(records[cell]):,} runs", fontsize=9, pad=3)
        ax.set_xlim(-pad, upper + pad)
        ax.set_ylim(-pad, upper + pad)
        ax.fill_between([0, upper], [0, 0], [0, upper], color="#eeeeee", zorder=0)
        ax.plot([0, upper], [0, upper], color="#484848", linestyle="--", linewidth=.7, zorder=1)
        for side in ("right", "top"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_linewidth(.55)
        for set_ticks in (ax.set_xticks, ax.set_yticks):
            set_ticks([transform(t) for t in ticks], [f"{t:.2g}" for t in ticks])
        ax.tick_params(axis="both", labelsize=9, length=1.5, pad=2)
        exp = [layer(r, transform(r["rho"]), transform(r["error"])) for r in rows]
        if not rows:
            ax.text(.5, .5, "No plottable runs", ha="center", va="center", fontsize=9,
                    transform=ax.transAxes, bbox=dict(facecolor="white", edgecolor="none", pad=3))
            continue
        obs = []
        for flag, style in ((False, match_style), (True, mismatch_style)):
            chosen = [r for r in rows if r["mismatch"] == flag]
            if not chosen:
                continue
            artists = ax.scatter([transform(r["rho"]) for r in chosen], [transform(r["error"]) for r in chosen], **style)
            obs.extend(layer(r, float(x), float(y)) for r, (x, y) in zip(chosen, artists.get_offsets(), strict=True))
        expected.append({"id": pan, "axis": axis, "marks": exp})
        observed.append({"id": pan, "axis": axis, "marks": obs, "caption": obs})
    fig.text(.50, .111, "Exact stability radius", ha="center", va="center", fontsize=9.5)
    fig.text(.018, .53, "Normalized max error", ha="center", va="center", rotation=90, fontsize=9.5)
    fig.legend(handles=[Line2D([], [], marker="o", markersize=4, ls="", c="#1c6588", label="Signed match"),
                        Line2D([], [], marker="x", markersize=5, ls="", c="#862e08", label="Signed mismatch"),
                        Line2D([], [], ls="--", c="#484848", lw=.7, label="Error = radius")],
               loc="lower center", ncol=3, frameon=False, fontsize=9.5)
    fig.savefig(asset, format="pdf", metadata={"CreationDate": None, "ModDate": None})
    plt.close(fig)
    return {"panels": expected}, {"panels": observed}, scale_name


def generate(run, out):
    src = load_source(run)
    records, path = select(run, src)
    audit = out / "provenance"
    audit.mkdir(parents=True, exist_ok=True)
    with plt.rc_context({"font.family": "DejaVu Sans", "pdf.fonttype": 42, "savefig.bbox": None}):
        expected, observed, scale_name = render(records, out / "radius.pdf")
    write(audit / "radius-expected.json", expected)
    write(audit / "radius-observed.json", observed)
    write(audit / "radius-support.json", {"fingerprint": src.summary["fingerprint"], "scale": scale_name,
          "support_by_cell": {"/".join(cell): dict(eligible_groups=src.n[cell], scheduled_runs=len(rows),
                                                  numeric_coordinates=sum(has_coordinates(r) for r in rows))
                              for cell, rows in records.items()}, "analysis_strata": src.summary["gap"],
          "without_coordinates": [r for rows in records.values() for r in rows if not has_coordinates(r)],
          "inputs": {str(p.relative_to(run)): digest(p) for p in {*src.paths, path}},
          "python": platform.python_version(), "matplotlib": matplotlib.__version__})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    generate(a.run, a.out)


if __name__ == "__main__":
    main()
