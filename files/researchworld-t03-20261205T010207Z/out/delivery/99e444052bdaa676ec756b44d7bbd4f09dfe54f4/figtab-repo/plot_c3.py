"""Render locked equal-cap selective-display policies and their paired contrast."""

from __future__ import annotations

import argparse
import json
from math import isclose
from pathlib import Path

from estimates import CASE_RESAMPLE, CONSERVATIVE, EXACT_REPLICATE, check_estimate, difference_span, h_point
from graphics import BP_PER_IN, TEX_PT_PER_IN, plt, print_style, save_pdf
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from matplotlib.ticker import FuncFormatter, PercentFormatter

POLICY_STYLES = {
    "always": ("#262626", "s"),
    "split_half": ("#00669E", "v"),
    "contrast_matched": ("#B34500", "o"),
    "contrast_buffered": ("#B34500", "D"),
    "random": ("#555555", "x"),
    "raw_margin": ("#007259", "^"),
    "coord_se": ("#864876", "P"),
    "membership": ("#791912", "p"),
    "membership_direction": ("#791912", "*"),
}
PRIMARY_POLICIES = {"always", "split_half", "contrast_matched", "contrast_buffered"}


def validate(data):
    if not all(data[k].strip() for k in ("source", "setting")):
        raise ValueError("Identify the focal setting and analysis export")
    if not all(0 < data["targets"][k] < 1 for k in ("coverage", "risk", "max_coverage_gap")):
        raise ValueError("Working points and the equivalence margin must be proportions")
    rows = data["policies"]
    ids = {row["id"] for row in rows}
    if len(ids) != len(rows) or not PRIMARY_POLICIES <= ids <= POLICY_STYLES.keys():
        raise ValueError("Expected primary policy rows, each with a unique visual identity")
    if type(data["test_n"]) is not int or data["test_n"] < 1:
        raise ValueError("A positive test cohort size is required")
    for row in rows:
        if not row["label"].strip():
            raise ValueError("Each policy needs a display label")
        if row["status"] == "unavailable":
            if not row["reason"].strip() or any(k in row for k in ("coverage", "risk", "accepted", "wrong")):
                raise ValueError("An unavailable method has no measured coverage or risk")
            continue
        if row["status"] != "measured":
            raise ValueError("Unknown policy status")
        n, a, w = data["test_n"], row["accepted"], row["wrong"]
        if any(type(k) is not int for k in (a, w)) or not 0 <= w <= a <= n:
            raise ValueError("Require 0 <= wrong displays <= accepted <= requested")
        coverage, risk = row["coverage"], row["risk"]
        for summary, numerator, denominator in ((coverage, a, n), (risk, w, a)):
            check_estimate(summary)
            if denominator == 0:
                if summary["status"] != "undefined":
                    raise ValueError("Risk is undefined at zero acceptance")
            elif (summary["status"] != "measured" or summary["basis"] != EXACT_REPLICATE or summary["lo"] is None
                  or not isclose(summary["estimate"], numerator / denominator, rel_tol=0, abs_tol=1e-8)):
                raise ValueError("The decision plane needs exact intervals and consistent designated-run counts")
    for key in ("risk", "coverage"):
        summary = data["contrast_matched_minus_split_half"][key]
        check_estimate(summary, difference=True)
        if summary["status"] == "measured" and summary["basis"] not in {CASE_RESAMPLE, CONSERVATIVE}:
            raise ValueError("Use paired intervals or the conservative exact fallback for differences")
    curve = data.get("contrast_curve", [])
    for i, (coverage, risk) in enumerate(curve):
        if not (0 < coverage <= 1 and 0 <= risk <= 1) or (i and curve[i - 1][0] >= coverage):
            raise ValueError("Plot only strictly increasing positive-coverage curve coordinates")
    if not any(r["status"] == "measured" for r in rows):
        raise ValueError("No measured operating points")
    return rows, curve


def plot(data, output: Path, width_tex_pt: float, min_type_tex_pt: float):
    rows, curve = validate(data)
    width_bp = width_tex_pt * BP_PER_IN / TEX_PT_PER_IN
    below = data["contrast_matched_minus_split_half"]
    targets = data["targets"]
    with print_style(min_type_tex_pt) as font_bp:
        ncols = 3 if width_bp / font_bp >= 42 else 2
        legend_rows = -(-(len(rows) + bool(curve)) // ncols)
        paired_bottom = 3.7 * font_bp
        paired_height = 4.0 * font_bp
        legend_bottom = paired_bottom + paired_height + 2.0 * font_bp
        main_bottom = legend_bottom + (1.6 * legend_rows + 3.8) * font_bp
        main_height = 12.0 * font_bp
        height_bp = main_bottom + main_height + 1.2 * font_bp
        fig = plt.figure(figsize=(width_bp / BP_PER_IN, height_bp / BP_PER_IN))
        try:
            left_bp, right_bp = 5.7 * font_bp, 1.6 * font_bp
            ax = fig.add_axes([left_bp / width_bp, main_bottom / height_bp,
                               1 - (left_bp + right_bp) / width_bp, main_height / height_bp])
            risk_values = [r["risk"]["hi"] for r in rows if r["status"] == "measured" and r["accepted"] > 0]
            largest = max([targets["risk"], *risk_values, *(y for _, y in curve)])
            top, ticks = next((v, t) for v, t in (
                (0.12, [0, .05, .10]), (.25, [0, .10, .20]), (.50, [0, .25, .50]),
                (1, [0, .25, .50, .75, 1]),
            ) if largest <= v)
            ax.set(xlim=(-0.018, 1.018), ylim=(-0.018 * top, 1.018 * top),
                   xticks=[0, 0.25, 0.5, 0.75, 1], yticks=ticks)
            ax.set_xlabel("Display coverage")
            ax.set_ylabel("Wrong among displays")
            ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
            ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
            ax.spines["bottom"].set_bounds(0, 1)
            ax.spines["left"].set_bounds(0, top)
            ax.add_patch(Rectangle((targets["coverage"], 0), 1 - targets["coverage"], targets["risk"],
                                   facecolor="#e2f0ed", zorder=0, linewidth=0))
            ax.axhline(targets["risk"], color="#55847a", linestyle=(0, (3, 2)), linewidth=0.85, zorder=1)
            ax.axvline(targets["coverage"], color="#55847a", linestyle=(0, (3, 2)), linewidth=0.85, zorder=1)
            handles = []
            for row in rows:
                color, marker = POLICY_STYLES[row["id"]]
                label = row["label"]
                if row["status"] == "unavailable":
                    label += " [n/a]"
                elif row["accepted"] == 0:
                    label += " [no display]"
                else:
                    cov, risk = row["coverage"], row["risk"]
                    x, y = cov["estimate"], risk["estimate"]
                    ax.errorbar(x, y, xerr=[[max(0, x - cov["lo"])], [max(0, cov["hi"] - x)]],
                                yerr=[[max(0, y - risk["lo"])], [max(0, risk["hi"] - y)]],
                                fmt=marker, color=color, linewidth=0.9, capsize=2.0,
                                markersize=5.2, zorder=4, clip_on=False)
                handles.append(Line2D([], [], color=color, marker=marker, linestyle="none",
                                      markersize=5.2, label=label))
            if curve:
                x, y = zip(*curve)
                handles.append(ax.plot(x, y, color="#7d6a5e", linewidth=1.05, linestyle=":", zorder=2,
                                       label="Contrast (test sweep)")[0])
            fig.legend(handles=handles, loc="lower center", ncols=ncols, frameon=False,
                       bbox_to_anchor=(0.5, legend_bottom / height_bp), columnspacing=1.0,
                       handlelength=1.45, handletextpad=0.45, borderaxespad=0)

            pad_bp = 3.2 * font_bp
            panel_bp = (width_bp - 3 * pad_bp) / 2
            gap = targets["max_coverage_gap"]
            for i, (key, label) in enumerate((("coverage", "Coverage"), ("risk", "Wrong among displays"))):
                summary = below[key]
                panel_left = pad_bp + i * (panel_bp + pad_bp)
                paired = fig.add_axes([panel_left / width_bp, paired_bottom / height_bp,
                                       panel_bp / width_bp, paired_height / height_bp])
                if key == "coverage":
                    half = difference_span([summary], min_half_range=min(1, gap + 0.025), step=0.025)
                    paired.add_patch(Rectangle((-gap, -0.42), 2 * gap, 0.84, linewidth=0,
                                               facecolor="#e2f0ed", zorder=0))
                else:
                    half = difference_span([summary], min_half_range=0.0025, step=0.0025)
                paired.set(xlim=(-1.07 * half, 1.07 * half), ylim=(-0.5, 0.5),
                           xticks=[-half, 0, half], yticks=[])
                paired.set_title(label, pad=1)
                paired.spines["left"].set_visible(False)
                paired.spines["bottom"].set_bounds(-half, half)
                paired.xaxis.set_major_formatter(FuncFormatter(
                    lambda x, _: f"{100*x:+.2f}".rstrip("0").rstrip(".") if abs(x) > 1e-9 else "0"
                ))
                paired.axvline(0, color="#737373", linestyle=(0, (3, 2)), linewidth=0.85, zorder=1)
                h_point(paired, 0, summary, x_na=0, hollow=summary.get("basis") == CONSERVATIVE)
            fig.text(.5, (paired_bottom - 3.0 * font_bp) / height_bp,
                     "Matched contrast gate − split-half (pp)", ha="center", va="center")
            save_pdf(fig, output, "Coverage and wrong-display risk of locked equal-cap policies")
        finally:
            plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--width-tex-pt", required=True, type=float)
    parser.add_argument("--min-type-tex-pt", required=True, type=float)
    args = parser.parse_args()
    with args.input.open(encoding="utf-8") as source:
        plot(json.load(source), args.output, args.width_tex_pt, args.min_type_tex_pt)


if __name__ == "__main__":
    main()
