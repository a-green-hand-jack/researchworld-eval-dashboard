#!/usr/bin/env python3
"""Render a horizontal interval display and its point/caption ledgers.

Input is a JSON bundle emitted by a snapshot-specific adapter. This utility
never aggregates results, constructs intervals, or fills unsupported points.
"""

import argparse
import csv
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

KEYS = ("panel", "series", "point")
COUNTS = ("n_independent", "n_eligible", "n_evaluated", "n_events")
MARKS = ("estimate", "lower", "upper", "interval", "scope", "level")
FIELDS = KEYS + ("snapshot", "status") + MARKS + COUNTS
STATUSES = {
    "no_support": "No support",
    "missing": "Missing",
    "failed": "Failed",
    "not_run": "Not run",
    "not_applicable": "Not applicable",
    "timeout": "Timed out",
}
# Shape remains distinguishable without color. Avoid unfilled line glyphs.
STYLES = (("#196481", "o"), ("#9B4625", "s"), ("#252525", "D"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def dump_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def finite(x):
    return type(x) in (int, float) and math.isfinite(x)


def index_marks(doc):
    snapshot = doc["snapshot"]
    require(isinstance(snapshot, str) and snapshot.strip(), "missing snapshot")
    expected = set()
    require(bool(doc["panels"]), "empty display")
    first_rows = None
    for panel, spec in doc["panels"].items():
        require(bool(spec["series"]), f"{panel}: no series")
        row_ids = [r["point"] for r in spec["rows"]]
        require(len(row_ids) == len(set(row_ids)) and bool(row_ids), f"{panel}: missing or duplicate rows")
        if not spec.get("show_labels", True):
            require(row_ids == first_rows, f"{panel}: hidden labels require rows aligned to the first panel")
        if first_rows is None:
            first_rows = row_ids
        used_labels = set()
        for series, meta in spec["series"].items():
            points = meta["points"]
            require(set(points) <= set(row_ids) and len(points) == len(set(points)) and bool(points),
                    f"{panel}/{series}: invalid expected grid")
            used_labels.update(points)
            require(meta["interval"] in {"ci", "prediction", "spread", "bound", "none"},
                    f"{panel}/{series}: this renderer supports two-sided or no intervals only")
            expected.update((panel, series, point) for point in points)
        require(used_labels == set(row_ids), f"{panel}: unkeyed rows")
    points = {}
    for raw in doc["marks"]:
        key = tuple(raw[k] for k in KEYS)
        require(key in expected and key not in points, f"unexpected or duplicate mark: {key}")
        require(raw["snapshot"] == snapshot, f"{key}: stale snapshot")
        panel, series, _ = key
        meta = doc["panels"][panel]["series"][series]
        for count in COUNTS:
            val = raw.get(count)
            require(val is None or type(val) is int and val >= 0, f"{key}: invalid {count}")
        eligible, evaluated = (raw.get(n) for n in ("n_eligible", "n_evaluated"))
        require(eligible is None or evaluated is None or evaluated <= eligible, f"{key}: evaluated > eligible")
        if raw["status"] == "measured":
            need = ("estimate",) if meta["interval"] == "none" else ("estimate", "lower", "upper")
            require(all(finite(raw.get(k)) if k in need else raw.get(k) is None
                        for k in ("estimate", "lower", "upper")), f"{key}: absent or nonfinite numeric mark")
            if len(need) > 1:
                require(raw["lower"] <= raw["upper"], f"{key}: reversed endpoints")
            require(all(k not in raw or raw[k] == meta[k] for k in ("interval", "scope", "level")),
                    f"{key}: interval metadata disagree")
            if meta["quantity"] != "reference":
                require(raw.get("n_independent", 0) and eligible is not None and evaluated,
                        f"{key}: missing measured support")
        else:
            require(raw["status"] in STATUSES and not any(raw.get(k) is not None for k in MARKS + ("n_events",)),
                    f"{key}: unsupported mark must carry status and no values")
            if raw["status"] == "no_support":
                require(evaluated == 0, f"{key}: no_support requires zero evaluated")
        point = {k: raw.get(k) for k in FIELDS}
        if raw["status"] == "measured":
            point.update({k: meta[k] for k in ("interval", "scope", "level")})
        points[key] = point
    require(points.keys() == expected, f"missing marks: {sorted(expected - points.keys())}")
    return points


def value_limits(marks, refs):
    vals = [m[k] for m in marks for k in ("estimate", "lower", "upper") if m[k] is not None]
    vals.extend(r["value"] for r in refs)
    if not vals:
        # Axis bounds for a fully unavailable panel, not measurements.
        return (-1, 1)
    require(all(finite(v) for v in vals), "non-finite reference or mark")
    lo, hi = min(vals), max(vals)
    pad = 0.09 * (hi - lo) if lo != hi else max(abs(lo) * 0.15, 0.1)
    return (lo - pad, hi + pad)


def draw_panel(ax, panel, spec, points):
    refs = spec.get("references", [])
    rows = spec["rows"]
    positions = {row["point"]: i for i, row in enumerate(rows)}
    marks = [m for key, m in points.items() if key[0] == panel]
    for ref in refs:
        style = ":" if ref.get("kind") == "margin" else "-"
        ax.axvline(ref["value"], color="#595959", linestyle=style, linewidth=0.85, zorder=0)
    for y, row in enumerate(rows):
        if row.get("separator_before"):
            ax.axhline(y - 0.5, color="#CCCCCC", linewidth=0.6, zorder=0)
    styles = len(spec["series"])
    require(styles <= len(STYLES), f"{panel}: split panels with more than {len(STYLES)} series")
    for j, (series, meta) in enumerate(spec["series"].items()):
        color, marker = STYLES[j]
        offset = (j - (styles - 1) / 2) * 0.24
        for point in meta["points"]:
            mark = points[panel, series, point]
            y = positions[point] + offset
            if mark["status"] != "measured":
                ax.text(0.98, y, STATUSES[mark["status"]], transform=ax.get_yaxis_transform(),
                        ha="right", va="center", color="#404040")
                continue
            a, b = mark["lower"], mark["upper"]
            dot_y = y
            if a is not None:
                # Offset within a one-series row so short intervals remain visible.
                interval_y = y + 0.15 if styles == 1 else y
                dot_y = y - 0.14 if styles == 1 else y
                ax.hlines(interval_y, a, b, color=color, linewidth=1.05)
                ax.vlines([a, b], interval_y - 0.08, interval_y + 0.08, color=color, linewidth=0.75)
            # Draw the estimate independently: endpoints need not contain it.
            ax.plot(mark["estimate"], dot_y, marker=marker, markersize=3.2, color=color,
                    markeredgewidth=0.6, linestyle="none", zorder=3)
        if styles > 1:
            ax.plot([], [], color=color, marker=marker, markersize=3.5, label=meta["legend"])
    ax.set(ylim=(len(rows) - 0.52, -0.52), xlim=value_limits(marks, refs), xlabel=spec["xlabel"])
    ax.set_title(spec["title"], loc="left", fontweight="bold")
    if spec.get("show_labels", True):
        ax.set_yticks(range(len(rows)), [r["label"] for r in rows])
        for tick, row in zip(ax.get_yticklabels(), rows):
            if row.get("emphasis"):
                tick.set_fontweight("bold")
    else:
        ax.set_yticks([])
    ax.xaxis.set_major_locator(MaxNLocator(nbins=spec.get("nbins", 5), min_n_ticks=3))
    ax.tick_params(axis="y", length=0, pad=4)
    ax.tick_params(axis="x", length=2.5, pad=2.5)
    ax.spines[["left", "top", "right"]].set_visible(False)
    if styles > 1:
        ax.legend(loc="upper left", bbox_to_anchor=(0, -0.29), ncol=1, frameon=False,
                  borderaxespad=0, bbox_transform=ax.transAxes)


def draw_footer(ax, footer):
    ax.axis("off")
    ax.text(0.0, 0.97, footer["title"], transform=ax.transAxes, va="top", fontweight="bold")
    columns = footer["columns"]
    yy = 0.76
    dy = 0.68 / len(footer["body"])
    for x, heading, align in columns:
        ax.text(x, yy, heading, va="center", ha=align, transform=ax.transAxes)
    ax.plot([0, 0.98], [yy - 0.062, yy - 0.062], color="#AAAAAA", lw=0.6, transform=ax.transAxes)
    for i, row in enumerate(footer["body"], 1):
        for (x, _, align), value in zip(columns, row, strict=True):
            ax.text(x, yy - i * dy, value, va="center", ha=align, transform=ax.transAxes)


def render(doc, out_dir, stem):
    points = index_marks(doc)
    style = doc["layout"]
    width_bp, height_bp, font_bp = (style[k] for k in ("width_bp", "height_bp", "font_bp"))
    require(all(finite(v) and v > 0 for v in (width_bp, height_bp, font_bp)), "invalid physical layout")
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = {"snapshot": doc["snapshot"], "value_axis": "x", "panels": {}}
    pdf = out_dir / f"{stem}.pdf"
    with plt.rc_context({"font.family": "DejaVu Sans", "font.size": font_bp, "axes.titlesize": font_bp,
                         "axes.labelsize": font_bp, "xtick.labelsize": font_bp, "ytick.labelsize": font_bp,
                         "legend.fontsize": font_bp, "pdf.fonttype": 42, "axes.linewidth": 0.7}):
        fig = plt.figure(figsize=(width_bp / 72, height_bp / 72), layout="constrained")
        footer = doc.get("footer_table")
        n = len(doc["panels"])
        grid = fig.add_gridspec(2 if footer else 1, n, height_ratios=[1.25, 1] if footer else None)
        axs = [fig.add_subplot(grid[0, j]) for j in range(n)]
        try:
            if footer:
                draw_footer(fig.add_subplot(grid[1, :]), footer)
            for ax, (panel, spec) in zip(axs, doc["panels"].items()):
                draw_panel(ax, panel, spec, points)
                lo, hi = map(float, ax.get_xlim())
                # check_panel_data uses these historical field names for the clipped value axis.
                manifest["panels"][panel] = {k: spec[k] for k in ("unit", "population", "independent_unit", "series")}
                manifest["panels"][panel].update(y_min=lo, y_max=hi, references=spec.get("references", []))
            fig.savefig(pdf, metadata={"CreationDate": None, "ModDate": None})
        finally:
            plt.close(fig)
    with (out_dir / f"{stem}-points.csv").open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(points.values())
    dump_json(out_dir / f"{stem}-panels.json", manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("out_dir", type=Path)
    parser.add_argument("--stem", required=True)
    ns = parser.parse_args()
    render(json.loads(ns.bundle.read_text(encoding="utf-8")), ns.out_dir, ns.stem)


if __name__ == "__main__":
    main()
