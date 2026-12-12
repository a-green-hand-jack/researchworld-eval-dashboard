#!/usr/bin/env python3
"""Draw controlled, operational and diagnostic PDFs; do not estimate effects."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

INK = "#1c2833"
BLUE = "#14597f"
PLUM = "#82395c"
GREY = "#656565"


def number(value, key):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{key}: expected a finite number, got {value!r}")
    return value


def nonnegative_int(value, key):
    value = number(value, key)
    if not isinstance(value, int) or value < 0:
        raise ValueError(f"{key}: expected a nonnegative integer")
    return value


def style(font_pt):
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": font_pt,
        "axes.labelsize": font_pt, "xtick.labelsize": font_pt,
        "ytick.labelsize": font_pt, "legend.fontsize": font_pt,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": 0.65, "xtick.major.width": 0.65, "ytick.major.width": 0.65,
        "axes.edgecolor": GREY, "text.color": INK, "axes.labelcolor": INK,
        "xtick.color": INK, "ytick.color": INK,
        "pdf.fonttype": 42, "pdf.compression": 9,
    })


def portability(result, width, font):
    """Draw paired published estimates, not differences of marginal intervals."""
    k = nonnegative_int(result["k"], "attempted k")
    if k == 0:
        raise ValueError("portability contrast requires a positive attempted budget")
    estimates = result["effects"]
    keys = ("row", "blocked", "interaction")
    if set(estimates) != set(keys):
        raise ValueError(f"portability requires effects {keys}")
    for key in keys:
        check_interval(estimates[key], f"{key} MAE contrast", required=True)

    fig, ax = plt.subplots(figsize=(width, max(1.9, 13.5 * font / 72)), layout="constrained")
    ax.set_axisbelow(True)
    ax.xaxis.grid(True, linewidth=0.55, color="#e4e8ea")
    ax.axvline(0, color=GREY, linewidth=0.9, linestyle="--", zorder=2)
    margin = result.get("interaction_margin")
    if margin is not None:
        margin = number(margin, "practical contrast margin")
        if margin <= 0:
            raise ValueError("practical contrast margin must be positive")
        # The decision region belongs only to the interaction row.
        ax.fill_betweenx([-0.34, 0.34], -margin, margin, color="#e0e8ec", zorder=1)
    for y, key in zip((2, 1, 0), keys, strict=True):
        rec = estimates[key]
        low, high = rec["interval"]
        color = PLUM if key == "interaction" else BLUE
        # Draw separately; a valid interval need not contain its point estimate.
        ax.plot([low, high], [y, y], color=color, linewidth=1.35, marker="|", markersize=5)
        ax.plot(rec["estimate"], y, color=color, marker="D" if key == "interaction" else "o",
                linestyle="none", markersize=5)
    ax.axhline(0.5, color="#aeb5b9", linewidth=0.6, zorder=1)
    ax.set(ylim=(-0.5, 2.5), yticks=[0, 1, 2],
           yticklabels=["Row gain −\nblocked gain", "Lineage-blocked", "Row-held-out"],
           xlabel="MAE gain (score points)")
    fig.suptitle(f"{result['cohort_label']}  |  {k} attempted probes", x=0.02, ha="left", fontsize=font)
    ax.spines.left.set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.margins(x=0.12)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=5, min_n_ticks=3))
    return fig


def budget(result, width, font):
    """Draw the designated policy's absolute loss and upper confidence band."""
    rows = result["budgets"]
    if not rows:
        raise ValueError("no budget estimates supplied")
    budgets = [nonnegative_int(row["k"], "attempted k") for row in rows]
    if budgets[0] != 0 or budgets != sorted(set(budgets)):
        raise ValueError("attempted budgets must be unique and increasing, starting at k=0")
    estimates, uppers = [], []
    for row in rows:
        pair = []
        for key in ["mae", "upper"]:
            value = row[key]
            if value is not None and number(value, key) < 0:
                raise ValueError(f"{key} cannot be negative")
            pair.append(float("nan") if value is None else value)
        if row["mae"] is None and row["upper"] is not None:
            raise ValueError("upper band present without an estimate")
        estimates.append(pair[0])
        uppers.append(pair[1])
    if not any(math.isfinite(v) for v in estimates):
        raise ValueError("no scorable operational budget supplied")
    tolerances = [number(t, "tolerance") for t in result["tolerances"]]
    if not tolerances or tolerances != sorted(set(tolerances)) or tolerances[0] <= 0:
        raise ValueError("tolerances must be positive, unique and increasing")

    coverage = "cell_episode_fraction" in rows[0]
    if coverage:
        fig, (ax, cov) = plt.subplots(2, 1, sharex=True, height_ratios=[2.5, 1],
                                      figsize=(width, max(2.85, 22.5 * font / 72)), layout="constrained")
        fractions = [number(row["cell_episode_fraction"], "remaining target episode fraction") for row in rows]
        if fractions[0] != 1 or not all(0 <= v <= 1 for v in fractions):
            raise ValueError("target episode fractions must be relative to k=0")
        cov.plot(budgets, [100 * v for v in fractions], color=GREY, marker="D", markersize=3, linewidth=1.1)
        cov.set(ylim=(0, 107), yticks=[0, 50, 100], ylabel="Episodes\nleft (%)")
        cov.yaxis.grid(True, linewidth=0.55, color="#e4e8ea")
        cov.set_axisbelow(True)
    else:
        fig, ax = plt.subplots(figsize=(width, max(2.35, 17 * font / 72)), layout="constrained")
        cov = ax
    ax.set_axisbelow(True)
    ax.yaxis.grid(True, linewidth=0.55, color="#e4e8ea")
    for t in tolerances:
        ax.axhline(t, color=GREY, linestyle=":", linewidth=1.0, zorder=2)
    # NaN leaves connecting lines broken for explicitly unavailable budgets.
    ax.plot(budgets, estimates, color=BLUE, marker="o", markersize=4, linewidth=1.3, label="MAE")
    if any(math.isfinite(v) for v in uppers):
        ax.plot(budgets, uppers, color=PLUM, linestyle="--", marker="^", markersize=4,
                linewidth=1.3, label="Simultaneous upper band")
    reference = [row.get("matched_noquery_mae") for row in rows]
    if any(v is not None for v in reference):
        ax.plot(budgets, [float("nan") if v is None else number(v, "same-cell MAE") for v in reference],
                color=GREY, linestyle="-.", marker="s", markerfacecolor="white", markersize=3,
                linewidth=1.0, label="No query, same cells")
    cov.set_xlabel("Attempted probes (k)")
    ax.set(ylabel="MAE (score points)", ylim=(0, None))
    if len(budgets) <= 9 and (width >= 4.75 or len(budgets) <= 6):
        cov.set_xticks(budgets)
    else:
        cov.xaxis.set_major_locator(MaxNLocator(nbins=6, integer=True))
    first = result.get("first_crossing_k")
    if first is not None:
        if first not in budgets:
            raise ValueError("annotated crossing is not a tested k")
        for pane in {ax, cov}:
            pane.axvline(first, color="#9ca1a4", linestyle="--", linewidth=.7, zorder=1)
        idx = budgets.index(first)
        ax.plot(first, uppers[idx], marker="o", markersize=8, markerfacecolor="none", color=PLUM)
    fig.suptitle(f"{result['cohort_label']}  |  {result['policy_label']}", x=0.02, ha="left",
                 fontsize=font)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1), borderaxespad=0, frameon=False,
              handlelength=1.75, ncols=3 if width >= 5.4 else 1, columnspacing=1.1)
    return fig


def check_interval(statistic, label, *, required=False):
    number(statistic["estimate"], label)
    if statistic["interval"] is None and not required:
        return
    low, high = statistic["interval"]
    if number(low, f"{label} lower limit") > number(high, f"{label} upper limit"):
        raise ValueError(f"{label}: interval limits reversed")


def gain(result, width, font):
    """Matched preselected additions: fitted forecast vs realized, then decomposition."""
    steps = result["steps"]
    ks = [nonnegative_int(step["k"], "attempted probe position") for step in steps]
    if ks != list(range(1, len(ks) + 1)) or not ks:
        raise ValueError("gain steps must be consecutive, including explicitly unsupported steps")
    left = (("forecast", "Fitted forecast", BLUE, "o"), ("realized", "Held-out gain", PLUM, "s"))
    right = (("alignment", "Signed alignment", BLUE, "D"), ("cost", "Update cost", PLUM, "^"))
    if not any(step["realized"] is not None for step in steps):
        raise ValueError("no matched diagnostic steps supplied")
    for step in steps:
        vals = [step[key] for key, *_ in left + right]
        if any(rec is None for rec in vals) and not all(rec is None for rec in vals):
            raise ValueError("gain components must use common support within a step")
        for (key, *_), rec in zip(left + right, vals, strict=True):
            if rec is not None:
                check_interval(rec, key)
                if key in {"forecast", "cost"} and rec["estimate"] < 0:
                    raise ValueError(f"{key} is nonnegative")
    fig, axes = plt.subplots(ncols=2, sharex=True, sharey=True, figsize=(width, max(2.35, 17 * font / 72)),
                             layout="constrained")
    fig.suptitle(result["cohort_label"], x=0.02, ha="left", fontsize=font)
    for ax, pairs in zip(axes, (left, right), strict=True):
        ax.set_axisbelow(True)
        ax.yaxis.grid(True, linewidth=0.55, color="#e4e8ea")
        ax.axhline(0, color=GREY, linestyle=":", linewidth=0.9, zorder=2)
        for (key, label, color, marker), offset in zip(pairs, (-0.12, 0.12), strict=True):
            # Dodge paired estimates rather than suggesting continuity across differing step support.
            x, y = [], []
            for step in steps:
                rec = step[key]
                if rec is None:
                    continue
                xpos = step["k"] + offset
                x.append(xpos)
                y.append(rec["estimate"])
                if rec["interval"] is not None:
                    ax.plot([xpos, xpos], rec["interval"], color=color, linewidth=1.15,
                            marker="_", markersize=4)
            ax.plot(x, y, color=color, marker=marker, linestyle="none", markersize=4.5, label=label)
        ax.set(xlabel="Added probe position", xticks=ks, xlim=(ks[0]-0.4, ks[-1]+0.4))
        ax.legend(loc="lower left", bbox_to_anchor=(0, 1), borderaxespad=0, frameon=False)
    axes[0].set_ylabel("Squared score points")
    return fig


def common_curves(result, width, font):
    """Absolute prediction error on fixed recorded target cells, by fit regime."""
    fig, axes = plt.subplots(ncols=2, sharex=True, sharey=True, figsize=(width, max(2.25, 17 * font / 72)),
                             layout="constrained")
    fig.suptitle(result["cohort_label"], x=.02, ha="left", fontsize=font)
    symbols = (("Random", GREY, "s", "--"), ("Pooled variance", BLUE, "o", "-"),
               ("Historical row mean", "#1b6d62", "^", ":"), ("Historical family tail", PLUM, "D", "-."))
    for pane, (regime, label) in zip(axes, (("row", "Row-held-out"), ("blocked", "Lineage-blocked")), strict=True):
        curves = result[regime]
        pane.set_axisbelow(True)
        pane.yaxis.grid(True, linewidth=.55, color="#e4e8ea")
        for policy, color, mark, line in symbols:
            if policy not in curves:
                continue
            ks, ys = zip(*curves[policy], strict=True)
            if not ks or sorted(set(ks)) != list(ks) or ks[0] != 0:
                raise ValueError(f"malformed common-target grid for {regime} {policy}")
            pane.plot(ks, ys, color=color, marker=mark, linestyle=line, markersize=3.5, linewidth=1.25,
                      label=policy)
        pane.set_title(label, loc="left", fontsize=font)
        pane.set_xlabel("Attempted probes (k)")
        pane.xaxis.set_major_locator(MaxNLocator(nbins=6, integer=True))
    axes[0].set_ylabel("MAE (score points)")
    axes[1].legend(loc="upper right", borderaxespad=.2, framealpha=.92, facecolor="white", edgecolor="none",
                   handlelength=1.7, labelspacing=.25)
    return fig


DRAW = {"portability": portability, "budget": budget, "gain": gain, "common_curves": common_curves}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="projection of validated result summary; see README")
    parser.add_argument("output", type=Path, help="destination vector PDF")
    parser.add_argument("--width-in", type=float, required=True, help="physical width at final placement")
    parser.add_argument("--font-pt", type=float, required=True, help="type size in PDF points at that width")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".pdf":
        parser.error("output must be a PDF")
    for v in (args.width_in, args.font_pt):
        if not math.isfinite(v) or v <= 0:
            parser.error("width and font size must be positive and finite")
    payload = json.loads(args.input.read_text(encoding="utf-8"))
    if not isinstance(payload["source"], str) or not payload["source"].strip():
        parser.error("input must name a score-summary source")
    style(args.font_pt)
    fig = DRAW[payload["kind"]](payload, args.width_in, args.font_pt)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    # Keep physical page size; bbox_inches='tight' would change the type scale.
    fig.savefig(args.output, metadata={"CreationDate": None, "ModDate": None,
                                      "Subject": payload["source"]})
    plt.close(fig)


if __name__ == "__main__":
    main()
