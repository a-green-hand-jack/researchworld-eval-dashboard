#!/usr/bin/env python3
"""Render the two locked C-CHOICE cells from analysis-owned paired summaries."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator

CELLS = {
    "D10-P03-N1599-FAR": ("(a) Dominant excluded", ("S-F20",)),
    "D10-P03-N1599-OVERLAP": ("(b) Matched score laws", ("S-F20", "S-P")),
}
METRICS = ("C_I", "C_B", "V_I", "V_B")
SERIES = {
    "S-F20": ("o", "#005c91", "S − F20"),
    "S-P": ("s", "#913900", "S − P"),
}
COUNTS = ("planned", "eligible", "attempted", "used")
EXPECTED = {(cell, contrast, metric)
            for cell, (_, contrasts) in CELLS.items()
            for contrast in contrasts for metric in METRICS}


def numeric(v):
    return type(v) in (int, float) and math.isfinite(v)


def load(doc, allow_fixture=False):
    """Select contrasts by full key, never by row order or availability."""
    source = doc["source"]
    if source["stage"] != "production" and not (allow_fixture and source["stage"] == "fixture"):
        raise ValueError("Only production results are eligible (use --fixture for a unit test)")
    if not source.get("revision") or not source.get("locator"):
        raise ValueError("Missing upstream result revision or locator")
    selected = {}
    for row in doc["contrasts"]:
        key = tuple(row[k] for k in ("cell", "contrast", "metric"))
        if key not in EXPECTED or key in selected:
            raise ValueError(f"Unregistered or duplicate contrast {key}")
        counts = [row[k] for k in COUNTS]
        if any(type(v) is not int or v < 0 for v in counts) or counts != sorted(counts, reverse=True):
            raise ValueError(f"Invalid paired block counts for {key}: {counts}")
        value, lo, hi = (row[k] for k in ("estimate", "lo", "hi"))
        if value is not None and not (numeric(value) and -1 <= value <= 1 and row["used"]):
            raise ValueError(f"Invalid rate difference for {key}")
        kind = row["uncertainty"]
        note = row.get("note", "")
        if row["family"] != "choice-22":
            raise ValueError(f"Wrong-family contrast: {key}")
        if kind == "none":
            if lo is not None or hi is not None or row["method"] != "none" or not note.strip():
                raise ValueError(f"Unavailable uncertainty must have null endpoints and a reason: {key}")
        elif not (kind in {"ci", "bound"} and value is not None and numeric(lo) and numeric(hi)
                  and lo < hi and row["method"].strip() and row["method"] != "none"):
            raise ValueError(f"Invalid or degenerate uncertainty for {key}")
        if not isinstance(row.get("locator"), str) or not row["locator"].strip():
            raise ValueError(f"Missing result-row locator for {key}")
        if counts[0] != counts[-1] and not note.strip():
            raise ValueError(f"Loss of matched blocks requires a reason: {key}")
        selected[key] = row
    if selected.keys() != EXPECTED:
        raise ValueError(f"Missing contrasts: {sorted(EXPECTED - selected.keys())}")
    return selected


def pp(value):
    return None if value is None else 100 * value


def limits(rows, metrics):
    values = [abs(pp(row[k])) for (_, _, m), row in rows.items() if m in metrics
              for k in ("estimate", "lo", "hi") if row[k] is not None]
    # A shared symmetric scale per metric family; include coverage equivalence band.
    extent = max(3.0, max(values, default=0) * 1.12)
    return -extent, extent


def draw_mark(ax, x, row, styles=SERIES):
    marker, color, _ = styles[row["contrast"]]
    y, lo, hi = (pp(row[k]) for k in ("estimate", "lo", "hi"))
    if y is None:
        ax.plot(x, 0.04, marker="x", color=color, ls="none", ms=6,
                transform=ax.get_xaxis_transform(), zorder=6)
    else:
        if lo is not None:
            # Use actual endpoints: a valid interval need not bracket the estimate.
            stick = ax.plot([x, x], [lo, hi], lw=1.4, color=color, zorder=3,
                            ls="--" if row["uncertainty"] == "bound" else "-")[0]
            ax.plot([x, x], [lo, hi], marker="_", ms=7, lw=0, color=color, zorder=3)
            lo, hi = map(float, stick.get_ydata())
        point = ax.plot(x, y, marker=marker, color=color, ls="none", ms=4.4, zorder=4,
                        mfc="white" if lo is None else color)[0]
        x = float(point.get_xdata()[0])
        y = float(point.get_ydata()[0])
    return dict(id=f'{row["contrast"]}/{row["metric"]}', x=x, y=y, lo=lo, hi=hi,
                **{k: row[k] for k in COUNTS}, events=None,
                unit=row.get("unit", "independent simulation block"), series=row["contrast"], slice=row["cell"],
                layer=row.get("layer", "observed"), uncertainty=row["uncertainty"], method=row["method"],
                display="main" if y is not None else "missing", note=row.get("note", ""),
                family=row["family"], result_locator=row["locator"])


def axis_info(ax, yunit="percentage points"):
    return {
        "x": dict(zip(("min", "max"), ax.get_xlim()), scale="linear", unit="metric slot"),
        "y": dict(zip(("min", "max"), ax.get_ylim()), scale="linear", unit=yunit),
    }


def render(doc, rows, out, width, fontsize, fixture=False):
    out.mkdir(parents=True, exist_ok=True)
    style = {"font.family": "DejaVu Sans", "font.size": fontsize,
             "axes.labelsize": fontsize, "axes.titlesize": fontsize,
             "xtick.labelsize": fontsize, "ytick.labelsize": fontsize,
             "pdf.fonttype": 42, "axes.unicode_minus": True,
             "axes.spines.top": False, "axes.spines.right": False}
    panels = []
    with plt.rc_context(style):
        fig, axs = plt.subplots(2, 2, figsize=(width, 3.80), sharey="row",
                                gridspec_kw={"left": .16, "right": .985, "bottom": .235,
                                             "top": .90, "hspace": .48, "wspace": .17})
        for row_i, (label, metrics) in enumerate((("Coverage", METRICS[:2]), ("Size", METRICS[2:]))):
            for col_i, (cell, (title, contrasts)) in enumerate(CELLS.items()):
                ax = axs[row_i, col_i]
                if row_i == 0:
                    ax.set_title(title, loc="left", fontweight="bold")
                    ax.axhspan(-2, 2, facecolor="#e3e3e3", edgecolor="none", zorder=0)
                ax.axhline(0, color="#525252", lw=.8, zorder=1)
                ax.set_ylim(*limits(rows, metrics))
                ax.set_xlim(-.55, 1.55)
                ax.yaxis.set_major_locator(MaxNLocator(nbins=5, symmetric=True))
                ax.set_xticks([0, 1], ["Interior", "Boundary"])
                ax.tick_params(length=3, pad=3)
                if col_i == 0:
                    ax.set_ylabel(f"{label} difference (pp)")
                else:
                    ax.tick_params(axis="y", left=False)
                    ax.spines["left"].set_visible(False)
                marks = []
                for slot, metric in enumerate(metrics):
                    for contrast_i, contrast in enumerate(contrasts):
                        jitter = ((-.12, .12)[contrast_i] if len(contrasts) > 1 else 0)
                        marks.append(draw_mark(ax, slot + jitter, rows[cell, contrast, metric]))
                panels.append(dict(id=f"{cell}/{label.lower()}", axis=axis_info(ax), marks=marks,
                                   caption=[{k: v for k, v in mark.items()
                                             if k not in ("x", "y", "lo", "hi")} for mark in marks]))
        handles = [Line2D([], [], marker=m, color=c, ls="none", ms=4.4, label=label)
                   for m, c, label in SERIES.values()]
        observed = list(rows.values())
        if any(row["uncertainty"] == "bound" for row in observed):
            handles.append(Line2D([], [], ls="--", color="#525252", label="Bound"))
        if any(row["estimate"] is not None and row["uncertainty"] == "none" for row in observed):
            handles.append(Line2D([], [], marker="o", mfc="white", color="#525252",
                                  ls="none", label="No interval"))
        if any(row["estimate"] is None for row in observed):
            handles.append(Line2D([], [], marker="x", color="#525252", ls="none", label="No estimate"))
        # Keep rare missing/bound keys in a second row rather than exceeding the width.
        fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(.5, .012),
                   ncols=min(3, len(handles)), frameon=False, columnspacing=.85, handletextpad=.35)
        if fixture:
            fig.text(.99, .99, "TEST FIXTURE", ha="right", va="top")
        fig.savefig(out / "choice-contrasts.pdf", metadata={"CreationDate": None, "ModDate": None})
        plt.close(fig)
    return {"source": doc["source"], "native_width_in": width, "native_minimum_type_pt": fontsize,
            "panels": panels}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--width", type=float, default=5.5, help="native width in inches")
    parser.add_argument("--fontsize", type=float, default=9.2, help="native type in PDF points")
    parser.add_argument("--fixture", action="store_true", help="enable and watermark unit test inputs")
    args = parser.parse_args()
    if args.width <= 0 or args.fontsize <= 0:
        parser.error("positive width and type size required")
    raw = args.input.read_bytes()
    doc = json.loads(raw)
    rows = load(doc, args.fixture)
    ledger = render(doc, rows, args.output, args.width, args.fontsize, args.fixture)
    ledger["input_sha256"] = hashlib.sha256(raw).hexdigest()
    (args.output / "choice-panels-observed.json").write_text(json.dumps(ledger, indent=2) + "\n")


if __name__ == "__main__":
    main()
