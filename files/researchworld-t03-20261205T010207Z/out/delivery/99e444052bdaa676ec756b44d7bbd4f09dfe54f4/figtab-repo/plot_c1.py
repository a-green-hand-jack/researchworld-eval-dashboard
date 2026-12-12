"""Render the signed top-3 failure audit from analysis-owned decision estimates."""

from __future__ import annotations

import argparse
import json
from math import isclose, isfinite
from pathlib import Path

from graphics import BP_PER_IN, TEX_PT_PER_IN, plt, print_style, save_pdf
from matplotlib.lines import Line2D
from matplotlib.ticker import PercentFormatter

# Distinct shapes accompany hue so methods remain separable in grayscale.
STYLES = {
    "antithetic": ("#00669E", "o"),
    "kernel": ("#B34500", "s"),
    "wls": ("#007259", "D"),
    "leverage": ("#864876", "^"),
}
DECISION_BASIS = "designated_replicate_two_sided_95pct_clopper_pearson"


def unique_ids(items, kind):
    ids = [item["id"] for item in items]
    if not ids or not all(isinstance(key, str) and key.strip() for key in ids):
        raise ValueError(f"{kind} must have nonempty string IDs")
    if len(ids) != len(set(ids)):
        raise ValueError(f"Duplicate {kind} ID")
    return ids


def validate(data):
    """Check completeness and prevent count/estimand mix-ups; never fit intervals."""
    if data["basis"] != DECISION_BASIS:
        raise ValueError("C1 decision plot needs designated-replicate exact binomial limits")
    if not data["source"].strip():
        raise ValueError("Supply the analysis export and computing function in source")
    reference = data["reference"]
    if not 0 < reference < 1:
        raise ValueError("Reference failure tolerance must be a proportion in (0, 1)")
    fits = unique_ids(data["fits"], "fit")
    caps = unique_ids(data["caps"], "cap")
    methods = unique_ids(data["methods"], "method")
    if not set(methods) <= STYLES.keys():
        raise ValueError("An estimator is missing a visual identity")
    cohort_sizes = {fit["id"]: fit["test_n"] for fit in data["fits"]}
    if not all(type(n) is int and n > 0 for n in cohort_sizes.values()):
        raise ValueError("Fit cohort sizes must be positive integers")
    for cap in data["caps"]:
        masks = cap["booked_masks_by_fit"]
        if set(masks) != set(fits) or not all(type(q) is int and q > 0 for q in masks.values()):
            raise ValueError(f"Invalid booked cap for {cap['id']}")
    for item in data["caps"] + data["fits"] + data["methods"]:
        if not item["label"].strip():
            raise ValueError(f"Missing display label for {item['id']}")

    expected = {(f, c, m) for f in fits for c in caps for m in methods}
    rows = {}
    for row in data["results"]:
        key = row["fit"], row["cap"], row["method"]
        if key not in expected or key in rows:
            raise ValueError(f"Extraneous or duplicate row: {key}")
        if row["status"] == "unavailable":
            if not row["reason"].strip() or any(k in row for k in ("estimate", "lo", "hi")):
                raise ValueError(f"Unavailable results need a reason and no numeric estimate: {key}")
        elif row["status"] == "measured":
            n, wrong, not_emitted = (row[k] for k in ("n", "wrong", "not_emitted"))
            if any(type(k) is not int or k < 0 for k in (n, wrong, not_emitted)):
                raise ValueError(f"Invalid request counts: {key}")
            if n != cohort_sizes[row["fit"]] or wrong + not_emitted > n:
                raise ValueError(f"Wrong or incomplete request denominator: {key}")
            lo, estimate, hi = (row[k] for k in ("lo", "estimate", "hi"))
            if not (all(isfinite(x) for x in (lo, estimate, hi)) and 0 <= lo <= estimate <= hi <= 1):
                raise ValueError(f"Invalid interval: {key}")
            if not isclose(estimate, (wrong + not_emitted) / n, rel_tol=0, abs_tol=1e-8):
                raise ValueError(f"Failure must include wrong reasons and non-emissions: {key}")
            if lo == hi:
                raise ValueError(f"A finite exact interval must not collapse: {key}")
            status = "reliable" if hi <= reference else "unreliable" if lo > reference else "unresolved"
            if row["decision"] != status:
                raise ValueError(f"Decision conflicts with the interval and benchmark: {key}")
        else:
            raise ValueError(f"Unknown result status: {row['status']}")
        rows[key] = row
    if rows.keys() != expected:
        raise ValueError(f"Absent rows (mark unavailable explicitly): {sorted(expected - rows.keys())}")
    focus = tuple(data["focus"][k] for k in ("fit", "cap", "method"))
    if focus not in rows:
        raise ValueError("Focal cell is not in the grid")
    if not any(row["status"] == "measured" for row in rows.values()):
        raise ValueError("No test results to render")
    return rows, focus


def plot(data, output: Path, width_tex_pt: float, min_type_tex_pt: float):
    """Write one full-width, native-size forest plot. No statistics are estimated here."""
    rows, focus = validate(data)
    fits, caps, methods = (data[k] for k in ("fits", "caps", "methods"))
    largest = max(data["reference"], *(r["hi"] for r in rows.values() if r["status"] == "measured"))
    limits, ticks = next((limit, ticks) for limit, ticks in (
        (0.25, [0, 0.10, 0.20]), (0.50, [0, 0.25, 0.50]), (1.0, [0, 0.50, 1.0]),
    ) if largest <= limit)
    width_bp = width_tex_pt * BP_PER_IN / TEX_PT_PER_IN
    with print_style(min_type_tex_pt) as font_bp:
        row_bp = font_bp * max(3.7, 1.05 * len(methods) + 0.7)
        body_bp = row_bp * len(fits)
        ncols = max(1, min(2, (len(methods) + 1) // 2))
        nlegend_rows = -(-len(methods) // ncols)
        bottom_bp = font_bp * (4.0 + 1.45 * nlegend_rows)
        top_bp = 2.6 * font_bp
        height_bp = bottom_bp + body_bp + top_bp
        fig = plt.figure(figsize=(width_bp / BP_PER_IN, height_bp / BP_PER_IN))
        try:
            dpi = fig.dpi
            labels = [fig.text(0.025, 0.5, fit["label"], ha="left", va="center") for fit in fits]
            fig.canvas.draw()
            renderer = fig.canvas.get_renderer()
            left_bp = 0.025 * width_bp + 0.9 * font_bp + max(
                label.get_window_extent(renderer).width * BP_PER_IN / dpi for label in labels
            )
            right_bp = 1.4 * font_bp
            gap_bp = 2.25 * font_bp
            facet_bp = (width_bp - left_bp - right_bp - gap_bp * (len(caps) - 1)) / len(caps)
            if facet_bp < 8.0 * font_bp:
                raise ValueError("C1 facets do not fit this placement width; shorten labels or split the plot")
            handles = [Line2D([], [], color=STYLES[method["id"]][0], marker=STYLES[method["id"]][1],
                              linewidth=1.0, markersize=4.5, label=method["label"]) for method in methods]
            for col, cap in enumerate(caps):
                ax = fig.add_axes([(left_bp + col * (facet_bp + gap_bp)) / width_bp,
                                   bottom_bp / height_bp, facet_bp / width_bp, body_bp / height_bp])
                ax.set(xlim=(-0.025 * limits, 1.025 * limits), ylim=(len(fits) - 0.5, -0.5), yticks=[])
                ax.set_xticks(ticks)
                ax.xaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=0))
                ax.set_title(cap["label"], pad=5)
                ax.spines["left"].set_visible(False)
                ax.spines["bottom"].set_bounds(0, limits)
                ax.grid(axis="x", color="#e7e7e7", linewidth=0.7, zorder=0)
                ax.axvline(data["reference"], color="#666666", linestyle=(0, (3, 2)), linewidth=1, zorder=1)
                for i, fit in enumerate(fits):
                    if i:
                        ax.axhline(i - 0.5, color="#e7e7e7", linewidth=0.7, zorder=0)
                    if col == 0:
                        labels[i].set_y((bottom_bp + body_bp - (i + 0.5) * row_bp) / height_bp)
                    for j, method in enumerate(methods):
                        key = fit["id"], cap["id"], method["id"]
                        row = rows[key]
                        y = i + (j - (len(methods) - 1) / 2) * (1.05 * font_bp / row_bp)
                        color, marker = STYLES[method["id"]]
                        if row["status"] == "unavailable":
                            ax.text(0.52 * limits, y, "n/a", va="center", ha="center", color=color)
                            continue
                        estimate, lo, hi = (row[k] for k in ("estimate", "lo", "hi"))
                        ax.errorbar(estimate, y, xerr=[[estimate - lo], [hi - estimate]],
                                    fmt=marker, ms=4.6, color=color, elinewidth=1.1, capsize=1.9,
                                    markeredgecolor="white", markeredgewidth=0.4, zorder=3, clip_on=False)
                        if key == focus:
                            ax.plot(estimate, y, "o", markersize=8.5, markerfacecolor="none",
                                    markeredgecolor="#222222", markeredgewidth=0.9, zorder=4, clip_on=False)
            fig.text((left_bp + width_bp - right_bp) / (2 * width_bp),
                     (bottom_bp - 2.8 * font_bp) / height_bp,
                     "Failure to deliver the exact signed top-3 set", ha="center", va="center")
            fig.legend(handles=handles, loc="lower center", ncols=ncols, frameon=False, borderaxespad=0.1)
            save_pdf(fig, output, "One-attempt signed top-3 failure")
        finally:
            plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Normalized, measured C1 analysis export (JSON)")
    parser.add_argument("output", type=Path, help="Output vector PDF path")
    parser.add_argument("--width-tex-pt", required=True, type=float, help="Final placement width in TeX pt")
    parser.add_argument("--min-type-tex-pt", required=True, type=float, help="Final minimum type size in TeX pt")
    args = parser.parse_args()
    with args.input.open(encoding="utf-8") as source:
        plot(json.load(source), args.output, args.width_tex_pt, args.min_type_tex_pt)


if __name__ == "__main__":
    main()
