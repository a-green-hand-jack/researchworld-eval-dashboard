"""Render agreement, wrong agreements and modal-reference sensitivity (two full runs)."""

from __future__ import annotations

import argparse
import json
from math import ceil, isclose
from pathlib import Path

from estimates import CASE_RESAMPLE, CONSERVATIVE, EXACT_PAIR, PP_FORMAT, check_estimate, difference_span, h_point
from graphics import BP_PER_IN, TEX_PT_PER_IN, plt, print_style, save_pdf
from matplotlib.patches import Patch
from matplotlib.ticker import PercentFormatter

CORRECT = "#71B9AC"
WRONG = "#CC6E43"
REST = "#e7e7e7"


def validate(data):
    if not all(data[k].strip() for k in ("source", "setting")):
        raise ValueError("Identify the locked setting and analysis export")
    rows = data["fits"]
    if not rows:
        raise ValueError("No audited fits")
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate fit")
    for row in rows:
        if not row["label"].strip():
            raise ValueError("Each fit needs a display label")
        if row["status"] == "unavailable":
            if not row["reason"].strip() or any(k in row for k in ("a", "w", "conditional_risk", "modal_delta")):
                raise ValueError("Unavailable diagnostics must not impute agreement")
            continue
        if row["status"] != "measured" or not 0 <= row["w"] <= row["a"] <= 1:
            raise ValueError("Wrong agreement must be a subset of agreement")
        risk = row["conditional_risk"]
        check_estimate(risk)
        check_estimate(row["modal_delta"], difference=True)
        if risk["status"] == "measured":
            if row["a"] == 0:
                raise ValueError("Conditional risk is undefined at zero agreement")
            if risk["basis"] not in {CASE_RESAMPLE, EXACT_PAIR}:
                raise ValueError("Risk must use whole cases or the designated pair, not a single run")
            if risk["basis"] == CASE_RESAMPLE and not isclose(risk["estimate"], row["w"] / row["a"], abs_tol=1e-8):
                raise ValueError("Conditional risk must be aggregate W/A, not a mean of case ratios")
        delta = row["modal_delta"]
        if delta["status"] == "measured" and delta["basis"] not in {CASE_RESAMPLE, CONSERVATIVE}:
            raise ValueError("Modal-minus-exact risk difference needs a paired estimand or stated fallback")
    if all(row["status"] == "unavailable" for row in rows):
        raise ValueError("No measured repeatability results")
    return rows


def plot(data, output: Path, width_tex_pt: float, min_type_tex_pt: float):
    rows = validate(data)
    width_bp = width_tex_pt * BP_PER_IN / TEX_PT_PER_IN
    with print_style(min_type_tex_pt) as font_bp:
        fallback_present = any(row["status"] == "measured" and (
            row["conditional_risk"].get("basis") == EXACT_PAIR
            or row["modal_delta"].get("basis") == CONSERVATIVE
        ) for row in rows)
        row_bp = 3.1 * font_bp
        bottom_bp, top_bp = (5.4 if fallback_present else 4.1) * font_bp, 4.4 * font_bp
        body_bp = row_bp * len(rows)
        height_bp = bottom_bp + body_bp + top_bp
        fig = plt.figure(figsize=(width_bp / BP_PER_IN, height_bp / BP_PER_IN))
        try:
            labels = [fig.text(0.021, 0.5, row["label"], ha="left", va="center") for row in rows]
            fig.canvas.draw()
            renderer = fig.canvas.get_renderer()
            label_bp = max(label.get_window_extent(renderer).width * BP_PER_IN / fig.dpi for label in labels)
            left_bp = 0.021 * width_bp + label_bp + font_bp
            gap_bp, right_bp = 2.55 * font_bp, 1.35 * font_bp
            usable_bp = width_bp - left_bp - 2 * gap_bp - right_bp
            panel_widths = [0.42 * usable_bp, 0.27 * usable_bp, 0.31 * usable_bp]
            if min(panel_widths) < 5.5 * font_bp:
                raise ValueError("C2 panels are too narrow; shorten fit labels or choose a taller layout")
            axes = []
            for i, (panel_bp, title) in enumerate(zip(panel_widths, (
                "Two full runs", "Wrong among\nagreements", "Modal − exact\nrisk (pp)",
            ))):
                x_bp = left_bp + sum(panel_widths[:i]) + i * gap_bp
                ax = fig.add_axes([x_bp / width_bp, bottom_bp / height_bp, panel_bp / width_bp, body_bp / height_bp])
                ax.set(ylim=(len(rows) - 0.5, -0.5), yticks=[])
                ax.spines["left"].set_visible(False)
                ax.set_title(title, pad=5, va="bottom")
                for j in range(len(rows) - 1):
                    ax.axhline(j + 0.5, color="#e7e7e7", linewidth=0.7, zorder=0)
                axes.append(ax)
            bars, risk, delta = axes
            risk_values = [v for row in rows if row["status"] == "measured"
                           for result in [row["conditional_risk"]] if result["status"] == "measured"
                           for v in (result["hi"], result["estimate"]) if v is not None]
            max_risk = max([0.01, *risk_values])
            scale = 0.01 if max_risk <= 0.05 else 0.1
            upper_risk = min(1.0, scale * ceil((max_risk - 1e-10) / scale))
            for ax, limit in ((bars, 1.0), (risk, upper_risk)):
                ax.set(xlim=(-0.02 * limit, 1.02 * limit), xticks=[0, limit])
                ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
                ax.spines["bottom"].set_bounds(0, limit)
            half = difference_span([row["modal_delta"] for row in rows if row["status"] == "measured"])
            delta.set(xlim=(-1.05 * half, 1.05 * half), xticks=[-half, 0, half])
            delta.xaxis.set_major_formatter(PP_FORMAT)
            delta.spines["bottom"].set_bounds(-half, half)
            delta.axvline(0, color="#737373", linestyle=(0, (3, 2)), linewidth=1, zorder=1)
            for i, row in enumerate(rows):
                labels[i].set_y((bottom_bp + body_bp - (i + 0.5) * row_bp) / height_bp)
                if row["status"] != "measured":
                    for ax, x in zip(axes, (0.5, upper_risk / 2, 0)):
                        ax.text(x, i, "n/a", color="#666666", ha="center", va="center")
                    continue
                a, w = row["a"], row["w"]
                bars.barh(i - 0.21, 1, height=0.32, color=REST)
                bars.barh(i - 0.21, a - w, height=0.32, color=CORRECT)
                bars.barh(i - 0.21, w, left=a - w, height=0.32, color=WRONG, edgecolor="#482408",
                          hatch="///", linewidth=0.0)
                wrong_text = "<0.01" if 0 < w < 0.00005 else f"{w * 100:.2f}"
                bars.text(0.5, i + 0.22, f"{wrong_text}% wrong", ha="center", va="center")
                for ax, statistic, midpoint in ((risk, "conditional_risk", upper_risk / 2), (delta, "modal_delta", 0)):
                    summary = row[statistic]
                    fallback = summary.get("basis") in {EXACT_PAIR, CONSERVATIVE}
                    h_point(ax, i, summary, x_na=midpoint, hollow=fallback)
            keys = [Patch(facecolor=CORRECT, label="Correct agreement"),
                    Patch(facecolor=WRONG, edgecolor="#482408", hatch="///", linewidth=0, label="Wrong agreement"),
                    Patch(facecolor=REST, label="No agreement display")]
            fig.legend(handles=keys, loc="lower center", ncols=3, frameon=False,
                       columnspacing=1.15, handlelength=1.5, borderaxespad=0.15)
            if fallback_present:
                fig.text(0.5, 1.9 * font_bp / height_bp, "Open point: designated-run fallback",
                         ha="center", va="bottom")
            save_pdf(fig, output, "Agreement from two full-cap runs and sensitivity to the reference")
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
