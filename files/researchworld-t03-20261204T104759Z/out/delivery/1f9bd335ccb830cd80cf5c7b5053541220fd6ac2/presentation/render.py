"""Render audited summaries. This module does not compute statistical estimates."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter, MultipleLocator


COLORS = ("#0072B2", "#D55E00", "#007955", "#8C4288", "#584638", "#404040", "#A14815", "#266663")
MARKERS = ("o", "s", "^", "D", "v", "X", "p", "P")
DASHES = ("-", "--", "-.", ":")
CORRECT, WRONG = "#53839A", "#B64528"
REFERENCE = "#555555"
POLICY_TARGETS = (50.0, 10.0)  # Working point from the protocol, not fitted.


def number(x, low, high):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or not low <= x <= high:
        raise ValueError(f"Expected a finite number in [{low}, {high}], got {x!r}")
    return x


def validate_estimate(est, *, difference=False):
    """An estimate can be undefined; an interval can be absent even with a point."""
    low = -1 if difference else 0
    p, lo, hi = (est[k] for k in ("estimate", "lower", "upper"))
    if p is not None:
        number(p, low, 1)
    if (lo is None) != (hi is None) or (p is None and lo is not None):
        raise ValueError(f"Invalid interval: {est!r}")
    if lo is not None:
        number(lo, low, 1)
        number(hi, lo, 1)
    elif not est.get("note"):
        raise ValueError(f"Missing estimate or CI requires a reason: {est!r}")
    return tuple(None if v is None else 100 * v for v in (p, lo, hi))


def unique_by(rows, keys):
    result = {}
    for row in rows:
        key = tuple(row[k] for k in keys)
        if key in result:
            raise ValueError(f"Duplicate {keys}: {key}")
        result[key] = row
    return result


def styles(items):
    if not 1 <= len(items) <= len(COLORS):
        raise ValueError("Unsupported number of series for the legend and marker palette")
    rows = unique_by(items, ("id",))
    out = {}
    for j, ((key,), row) in enumerate(rows.items()):
        out[key] = (row["label"], COLORS[j], MARKERS[j], DASHES[j % len(DASHES)])
    return out


def use_style(font):
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": font,
        "axes.titlesize": font,
        "axes.labelsize": font,
        "xtick.labelsize": font,
        "ytick.labelsize": font,
        "legend.fontsize": max(font, 9.0),
        "legend.frameon": False,
        "axes.spines.right": False,
        "axes.spines.top": False,
        "axes.axisbelow": True,
        "axes.linewidth": 0.6,
        "xtick.major.size": 2.5,
        "ytick.major.size": 0,
        "grid.color": "#DDDDDD",
        "grid.linewidth": 0.5,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
    })


def marker_handle(label, color, marker, ls="", filled=True):
    return Line2D([], [], label=label, color=color, marker=marker,
                  markerfacecolor=color if filled else "white", linestyle=ls,
                  markersize=4.1, linewidth=1.1)


def fallback_interval(est):
    return "fallback" in (est.get("interval_kind") or "")


def horizontal_ci(ax, y, est, color, marker, *, difference=False):
    p, lo, hi = validate_estimate(est, difference=difference)
    if p is None:
        return False
    if lo is not None:
        ax.hlines(y, lo, hi, color=color, lw=1.0, zorder=2,
                  linestyle="--" if fallback_interval(est) else "-")
        ax.vlines([lo, hi], y - 0.045, y + 0.045, color=color, lw=0.8, zorder=2)
    ax.plot(p, y, color=color, marker=marker, markersize=4.1,
            markerfacecolor=color if lo is not None else "white", zorder=3, clip_on=False)
    return True


def save(fig, path, provenance):
    # No cropping/rescaling: the PDF media box is the declared physical width.
    fig.savefig(path, metadata={"Creator": "SHAP reliability presentation",
                                "Subject": provenance, "CreationDate": None, "ModDate": None})
    plt.close(fig)


def render_c1(section, width, out, provenance):
    cells = unique_by(section["cells"], ("id",))
    ests = styles(section["estimators"])
    data = unique_by(section["rows"], ("cell", "pairs", "estimator"))
    if not cells or not data:
        raise ValueError("The crossed panel needs observed summaries")
    focus = tuple(section["focus"][k] for k in ("cell", "pairs", "estimator"))
    if focus not in data:
        raise ValueError("Locked focal row is absent; retain an explicit unavailable row if needed")
    risk_limit = number(section["risk_limit"], 0, 1) * 100
    greatest = max([risk_limit] + [v for row in data.values()
                                  for v in validate_estimate(row["failure"]) if v is not None])
    xstep = 5 if greatest <= 20 else 10 if greatest <= 60 else 25
    xmax = min(100, max(4 * xstep, math.ceil(greatest / xstep) * xstep))
    schedule = sorted({p for _, p, _ in data})
    nrow = math.ceil(len(cells) / 2)
    # Use a dedicated legend row when the number of facets does not leave a spare cell.
    legend_row = len(cells) % 2 == 0
    fig = plt.figure(figsize=(width, 1.42 * nrow + (0.56 if legend_row else 0.32)),
                     layout="constrained")
    grid = fig.add_gridspec(nrow + legend_row, 2,
                           height_ratios=[1.0] * nrow + ([0.40] if legend_row else []))
    seen = set()
    for idx, ((cell_id,), cell) in enumerate(cells.items()):
        rr, cc = divmod(idx, 2)
        ax = fig.add_subplot(grid[rr, cc])
        caps = sorted(set(pairs for cid, pairs, _ in data if cid == cell_id))
        if caps != schedule:
            raise ValueError(f"Missing scheduled budget for {cell_id}; retain an explicit unavailable row")
        tick_labels = []
        for i, pairs in enumerate(caps):
            if not isinstance(pairs, int) or isinstance(pairs, bool) or pairs <= 0:
                raise ValueError(f"Invalid cap index {pairs!r}")
            offsets = [-0.31 + 0.62 * j / (len(ests) - 1) for j in range(len(ests))] if len(ests) > 1 else [0]
            masks = set()
            if focus[:2] == (cell_id, pairs):
                ax.axhspan(i - 0.48, i + 0.48, color="#EAF2F8", lw=0, zorder=0)
            for offset, (estimator, (_, color, marker, _)) in zip(offsets, ests.items()):
                key = (cell_id, pairs, estimator)
                if key not in data:
                    raise ValueError(f"Missing crossed row {key}; encode unavailable conditions explicitly")
                row = data[key]
                seen.add(key)
                masks.add(row["booked_masks"])
                y = i + offset
                if horizontal_ci(ax, y, row["failure"], color, marker):
                    if key == focus:
                        ax.plot(100 * row["failure"]["estimate"], y, marker="o", linestyle="",
                                markersize=7, markerfacecolor="none", markeredgecolor=REFERENCE,
                                markeredgewidth=0.7, clip_on=False)
                else:
                    # Plot absence outside the probability scale, never as a zero.
                    ax.plot(1.022, y, transform=ax.get_yaxis_transform(), clip_on=False,
                            marker=marker, color=color, markerfacecolor="none", markersize=3.5)
            if len(masks) != 1 or any(not isinstance(q, int) or q < 2 for q in masks):
                raise ValueError(f"Inconsistent booked mask caps for {cell_id} at {pairs} pairs")
            tick_labels.append(f"{next(iter(masks))}")
        ax.set_title(cell["label"], loc="left", pad=3)
        ax.set_yticks(range(len(caps)), tick_labels)
        ax.set_ylabel("Mask cap", labelpad=3)
        ax.set_ylim(len(caps) - 0.53, -0.47)
        ax.set_xlim(0, xmax)
        ax.xaxis.set_major_locator(MultipleLocator(xstep))
        ax.grid(axis="x")
        ax.axvline(risk_limit, lw=0.9, linestyle="--", color=REFERENCE)
        if idx + 2 < len(cells):
            ax.tick_params(labelbottom=False)
    if seen != set(data):
        raise ValueError(f"Unplotted crossed conditions: {set(data) - seen}")
    legend_ax = fig.add_subplot(grid[-1, :] if legend_row else grid[-1, -1])
    legend_ax.set_axis_off()
    handles = [marker_handle(label, color, marker) for label, color, marker, _ in ests.values()]
    handles.append(Line2D([], [], lw=0.9, linestyle="--", color=REFERENCE, label=f"{risk_limit:g}% limit"))
    legend_ax.legend(handles=handles, loc="center", ncol=2 if legend_row else 1,
                     handlelength=1.5, labelspacing=0.36)
    fig.supxlabel("Signed top-3 failure per attempt (%)")
    save(fig, out / "signed-failure.pdf", provenance)


def fmt_percent(est, *, difference=False, decimals=1):
    p, lo, hi = validate_estimate(est, difference=difference)
    if p is None:
        return "--"
    form = f"+.{decimals}f" if difference else f".{decimals}f"
    result = format(p, form)
    if lo is not None:
        result += f" [{format(lo, form)}, {format(hi, form)}]"
        if fallback_interval(est):
            result += "*"
    else:
        result += " (CI n/a)"
    return result


_TEX = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#",
        "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
        "−": r"\ensuremath{-}", "≤": r"\ensuremath{\leq}", "≥": r"\ensuremath{\geq}"}


def tex(s):
    return "".join(_TEX.get(c, c) for c in str(s))


def table(out, provenance, align, header, body, *, gap_pt=None):
    """Native booktabs fragment; no scaling and no float or font overrides."""
    if any(len(row) != len(header) for row in body):
        raise ValueError(f"Bad table dimensions for {out}")
    if not body:
        raise ValueError(f"Table would have no data: {out}")
    lines = [f"% Measured summaries: {provenance}"]
    if gap_pt is not None:
        number(gap_pt, 3, 6)
        lines.extend((r"\begingroup", rf"\setlength{{\tabcolsep}}{{{gap_pt:g}pt}}%"))
    lines.extend([r"\begin{tabular}{@{}" + align + "@{}}", r"\toprule",
                  " & ".join(map(tex, header)) + r" \\", r"\midrule"])
    lines.extend(" & ".join(map(tex, row)) + r" \\" for row in body)
    lines.extend([r"\bottomrule", r"\end{tabular}"])
    if gap_pt is not None:
        lines.append(r"\endgroup")
    lines.append("")
    out.write_text("\n".join(lines), encoding="utf-8")


def render_c2(section, width, out, provenance):
    rows = list(unique_by(section["rows"], ("cell",)).values())
    modal = styles(section["modal_metrics"])
    if not rows:
        raise ValueError("No agreement rows")
    fig, (left, right) = plt.subplots(1, 2, figsize=(width, max(1.95, 1.05 + 0.23 * len(rows))),
                                      sharey=True, layout="constrained",
                                      gridspec_kw={"width_ratios": [1, 1.12]})
    body = []
    ext = 0
    for i, row in enumerate(rows):
        a, al, au = validate_estimate(row["agreement"])
        w, _, _ = validate_estimate(row["wrong_agreement"])
        conditional = row["risk_given_agreement"]
        p, _, _ = validate_estimate(conditional)
        if a is not None and w is not None:
            if w > a + 1e-9 or (a == 0 and p is not None):
                raise ValueError("Inconsistent agreement mass or conditional risk")
            if a > 0 and (p is None or not math.isclose(p / 100, w / a, abs_tol=1e-7)):
                raise ValueError("Risk given agreement must be the ratio of aggregate masses")
            left.barh(i, max(a - w, 0), color=CORRECT, height=0.57)
            left.barh(i, w, left=max(a - w, 0), facecolor=WRONG, edgecolor="#222222",
                      hatch="////", linewidth=0.35, height=0.57)
        if al is not None:
            left.hlines(i, al, au, color="black", lw=0.9, zorder=3,
                        linestyle="--" if fallback_interval(row["agreement"]) else "-")
            left.vlines([al, au], i - 0.12, i + 0.12, color="black", lw=0.8, zorder=3)
        if set(row["mode_minus_exact"]) != set(modal):
            raise ValueError(f"Missing or unknown modal metrics in {row['cell']}")
        for j, (key, (_, color, marker, _)) in enumerate(modal.items()):
            est = row["mode_minus_exact"][key]
            ys = i if len(modal) == 1 else i - 0.26 + j * 0.52 / (len(modal) - 1)
            ps = validate_estimate(est, difference=True)
            ext = max(ext, *(abs(x) for x in ps if x is not None), 0)
            horizontal_ci(right, ys, est, color, marker, difference=True)
        body.append((row["label"], fmt_percent(row["agreement"]), fmt_percent(row["wrong_agreement"]),
                     fmt_percent(conditional)))
    left.set_yticks(range(len(rows)), [row["label"] for row in rows])
    left.set_ylim(len(rows) - 0.54, -0.48)
    left.set_xlim(0, 100)
    left.xaxis.set_major_locator(MultipleLocator(25))
    left.set_xlabel("Full-run pair agreement (%)")
    step = next(step for step in (1, 2, 5, 10, 20, 25, 50) if 2 * ext <= 6 * step)
    radius = max(2 * step, math.ceil(ext / step) * step)
    right.set_xlim(-radius, radius)
    right.xaxis.set_major_locator(MultipleLocator(step))
    right.axvline(0, color=REFERENCE, linestyle="--", lw=0.9)
    right.set_xlabel("Modal − exact loss (pp)")
    for ax in (left, right):
        ax.grid(axis="x")
    left.legend(handles=[Patch(facecolor=CORRECT, label="Correct"),
                         Patch(facecolor=WRONG, edgecolor="#222222", hatch="////", label="Wrong")],
                loc="lower center", bbox_to_anchor=(0.5, 1), ncol=2,
                handlelength=1, columnspacing=0.8, borderaxespad=0.15)
    right.legend(handles=[marker_handle(label, color, marker) for label, color, marker, _ in modal.values()],
                 loc="lower center", bbox_to_anchor=(0.5, 1), handlelength=1,
                 labelspacing=0.15, borderaxespad=0.15)
    save(fig, out / "agreement-and-mode.pdf", provenance)
    table(out / "agreement-conditional.tex", provenance, "lrrr",
          ("Setting", "Agreement (%)", "Wrong agreement (%)", "Wrong if agreed (%)"), body)


def coverage_xy(point):
    cov = validate_estimate(point["coverage"])
    risk = validate_estimate(point["risk"])
    if cov[0] == 0 and risk[0] is not None:
        raise ValueError("Conditional risk is undefined at zero coverage")
    if cov[0] is None and risk[0] is not None:
        raise ValueError("Cannot show conditional risk with unknown coverage")
    return cov, risk


def counts(point):
    n, accepted, wrong = (point[k] for k in ("attempted", "accepted", "wrong"))
    if any(isinstance(x, bool) or not isinstance(x, int) for x in (n, accepted, wrong)) or not 0 <= wrong <= accepted <= n or n <= 0:
        raise ValueError(f"Invalid attempt/emission counts: {n}, {accepted}, {wrong}")
    cov, risk = coverage_xy(point)
    if cov[0] is None or not math.isclose(cov[0] / 100, accepted / n, abs_tol=1e-7):
        raise ValueError("Dedicated coverage does not match its supplied counts")
    if accepted and (risk[0] is None or not math.isclose(risk[0] / 100, wrong / accepted, abs_tol=1e-7)):
        raise ValueError("Dedicated risk does not match its supplied counts")
    return n, accepted, wrong


def render_c3(section, width, out, provenance):
    policy = styles(section["policies"])
    frozen = list(unique_by(section["operating_points"], ("id",)).values())
    curves = unique_by(section["curves"], ("policy",))
    if not frozen:
        raise ValueError("Locked operating point evidence is absent")
    highest = POLICY_TARGETS[1]
    zoom_top = 0
    curve_handles = []
    lines = []
    for (key,), curve in curves.items():
        label, color, marker, ls = policy[key]
        xx, yy = [], []
        # Preserve threshold order and interruptions; never bridge undefined risk.
        for p in curve["points"]:
            cov, risk = coverage_xy(p)
            xx.append(math.nan if cov[0] is None else cov[0])
            yy.append(math.nan if risk[0] is None else risk[0])
            if risk[0] is not None:
                highest = max(highest, risk[0])
                if cov[0] >= 80:
                    zoom_top = max(zoom_top, risk[0])
        if any(math.isfinite(y) for y in yy):
            lines.append((xx, yy, color, ls))
            curve_handles.append(Line2D([], [], color=color, lw=1, linestyle=ls, label=label))
    body = []
    dots = {}
    for point in frozen:
        label, color, marker, _ = policy[point["policy"]]
        if not point.get("label"):
            raise ValueError("Operating point needs a distinct printed label")
        label = point["label"]
        n, a, w = counts(point)
        (x, xl, xh), (y, yl, yh) = coverage_xy(point)
        body.append((label.replace(" (matched)", " (match)"), f"{a}/{n}", f"{w}/{a}" if a else "--",
                     fmt_percent(point["coverage"]), fmt_percent(point["risk"], decimals=2)))
        if y is None:
            # The table shows zero acceptance and undefined risk, not a point at the origin.
            continue
        high = max(y, yh if yh is not None else y)
        highest = max(highest, high)
        if x >= 80:
            zoom_top = max(zoom_top, high)
        coords = (x, xl, xh, y, yl, yh)
        # Coalesce only identical estimates AND bounds; both policies remain in the table.
        if coords in dots:
            dots[coords][0].append(label)
        else:
            dots[coords] = ([label], color, marker, point.get("filled", True))
    do_zoom = width >= 5 and zoom_top <= 15 and sum(k[0] >= 80 for k in dots) >= 3
    ratio = 0.53 if len(curve_handles) + len(dots) >= 7 else 0.32
    fig = plt.figure(figsize=(width, 3.18 if do_zoom else 2.90), layout="constrained")
    grid = fig.add_gridspec(2, 2 if do_zoom else 1, height_ratios=[ratio, 1],
                           width_ratios=[1, 1.16] if do_zoom else [1])
    legend_ax = fig.add_subplot(grid[0, :])
    left = fig.add_subplot(grid[1, 0])
    axes = [left, fig.add_subplot(grid[1, 1])] if do_zoom else [left]
    ystep = 5 if highest <= 25 else (10 if highest <= 60 else 20)
    ymax = 12 if highest <= POLICY_TARGETS[1] else min(100, math.ceil(highest / ystep) * ystep)
    zstep = 1 if zoom_top <= 3 else 2 if zoom_top <= 10 else 5
    zmax = max(2 * zstep, math.ceil(zoom_top / zstep) * zstep)
    for i, ax in enumerate(axes):
        xlo, ylim = (80, zmax) if i else (0, ymax)
        ax.set(xlim=(xlo, 101), ylim=(0, ylim))
        ax.axvspan(POLICY_TARGETS[0], 100, ymin=0, ymax=min(1, POLICY_TARGETS[1] / ylim),
                   color="#EBF2EC", lw=0)
        if not i:
            ax.axvline(POLICY_TARGETS[0], linestyle=":", color=REFERENCE, lw=0.85)
        if ylim >= POLICY_TARGETS[1]:
            ax.axhline(POLICY_TARGETS[1], linestyle="--", color=REFERENCE, lw=0.85)
        ax.xaxis.set_major_locator(MultipleLocator(10 if i else 25))
        ax.yaxis.set_major_locator(MultipleLocator(zstep if i else ystep))
        ax.grid(axis="both")
        for xx, yy, color, ls in lines:
            ax.plot(xx, yy, color=color, lw=1.0, linestyle=ls, alpha=0.9, zorder=2)
        for (x, xl, xh, y, yl, yh), (_, color, marker, filled) in dots.items():
            if x < xlo or y > ylim:
                continue
            if xl is not None:
                ax.hlines(y, xl, xh, color=color, lw=0.9, zorder=3)
            if yl is not None:
                ax.vlines(x, yl, yh, color=color, lw=0.9, zorder=3)
            ax.plot(x, y, color=color, marker=marker, markerfacecolor=color if filled else "white",
                    markeredgewidth=1.0, markersize=4.8, clip_on=False, zorder=4)
    if do_zoom:
        axes[0].set_title("All coverages", loc="left")
        axes[1].set_title("Detail: 80–100% coverage", loc="left")
    left.set_ylabel("Wrong among displays (%)")
    fig.supxlabel("Coverage (% of attempts)")
    legend_ax.set_axis_off()
    frozen_handles = [marker_handle(" / ".join(labels), color, marker, filled=filled)
                      for labels, color, marker, filled in dots.values()]
    handles = curve_handles + frozen_handles
    if handles:
        legend_ax.legend(handles=handles, loc="center", ncol=2,
                         handlelength=1.4, columnspacing=1.25, labelspacing=0.25)
    save(fig, out / "fixed-budget-policies.pdf", provenance)
    table(out / "policy-operating-points.tex", provenance, "lrrrr",
          ("Policy", "Shown/try", "Wrong/shown", "Coverage (%)", "Risk (%)"), body, gap_pt=4)
    deltas = section.get("paired_contrasts", [])
    if deltas:
        table(out / "policy-paired-contrasts.tex", provenance, "lrr",
              ("A minus B", "Coverage (pp)", "Risk (pp)"),
              [(row["label"], fmt_percent(row["coverage"], difference=True, decimals=2),
                fmt_percent(row["risk"], difference=True, decimals=2)) for row in deltas])


def positive_count(n):
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise ValueError(f"Expected a positive count, got {n!r}")
    return f"{n:,}"


def cost_stat(x, digits):
    return "--" if x is None else format(number(x, 0, math.inf), f",.{digits}f")


def render_audit_tables(section, width, out, provenance):
    if "cohorts" in section:
        rows = unique_by(section["cohorts"], ("dataset",))
        table(out / "setup-cohorts.tex", provenance, "lrrrrr",
              ("Benchmark", "Fields", "Fit", "Calibration", "Test", "Background"),
              [(row["dataset"], *(positive_count(row[k]) for k in ("fields", "fit", "calibration", "test", "background")))
               for row in rows.values()])
    if "fits" in section:
        rows = unique_by(section["fits"], ("dataset", "model", "score"))
        table(out / "setup-fits.tex", provenance, "llllrr",
              ("Benchmark", "Model", "Score", "Exact route", "AUROC", "Bal. acc."),
              [(row["dataset"], row["model"], row["score"], row["exact_route"],
                *("--" if row[k] is None else f"{number(row[k], 0, 1):.3f}" for k in ("auroc", "balanced_accuracy")))
               for row in rows.values()])
    if "focal_cost" in section:
        rows = unique_by(section["focal_cost"], ("configuration",))
        table(out / "focal-uncached-cost.tex", provenance, "lrrrrr",
              ("Method / setting", "Cap", "Masks", "Rows", "p50 (ms)", "p95 (ms)"),
              [(row["configuration"], "--" if row["booked_masks"] is None else positive_count(row["booked_masks"]),
                cost_stat(row["unique_masks_median"], 1), cost_stat(row["predictor_rows_median"], 1),
                cost_stat(row["latency_ms_p50"], 2), cost_stat(row["latency_ms_p95"], 2))
               for row in rows.values()])


def render_boundary(section, width, out, provenance):
    """Geometry panel for a single model score/setting, one evaluation seed per case."""
    rows = unique_by(section["cases"], ("case",))
    groups = {True: ([], []), False: ([], [])}
    tol = number(section["numerical_tolerance"], 0, math.inf)
    skipped = 0
    for row in rows.values():
        margin = row["exact_boundary"]
        error = row["sup_error"]
        if margin is None or error is None:
            if not row.get("note"):
                raise ValueError("A case without a geometric coordinate needs a reason")
            skipped += 1
            continue
        x, y = number(margin, 0, math.inf), number(error, 0, math.inf)
        correct = row["correct"]
        if not isinstance(correct, bool):
            raise ValueError("A plotted case needs a signed-set correctness flag")
        if not correct and y + tol < x:
            raise ValueError("Incorrect signed set beneath the sufficient-error bound; check tie and precision semantics")
        groups[correct][0].append(x)
        groups[correct][1].append(y)
    if not any(x for x, _ in groups.values()):
        raise ValueError("No finite case coordinates in boundary diagnostic")
    fig, ax = plt.subplots(figsize=(width, 2.65), layout="constrained")
    top = max((v for group in groups.values() for axis in group for v in axis), default=0)
    top = 1 if top == 0 else top * 1.04
    lin = section.get("symlog_threshold")
    if lin is not None:
        number(lin, 1e-300, top)
        ax.set_xscale("symlog", linthresh=lin)
        ax.set_yscale("symlog", linthresh=lin)
        for axis in (ax.xaxis, ax.yaxis):
            axis.set_major_formatter(FuncFormatter(lambda v, _pos: f"{v:.3g}"))
    ax.plot([0, top], [0, top], color=REFERENCE, lw=0.95, linestyle="--", label="Error = boundary")
    for correct, marker, color, label in ((True, "o", CORRECT, "Correct"), (False, "x", WRONG, "Wrong")):
        x, y = groups[correct]
        if x:
            ax.scatter(x, y, marker=marker, color=color, s=13, alpha=0.58, linewidths=0.8, label=label,
                       clip_on=False, zorder=3)
    units = section["units"]
    ax.set(xlim=(0, top), ylim=(0, top), xlabel=f"Exact sign/rank boundary ({units})",
           ylabel=f"Sup-norm error ({units})")
    ax.grid(axis="both")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1), ncol=3, handlelength=1.4,
              columnspacing=0.85, labelspacing=0.23, borderaxespad=0.2)
    if skipped:
        ax.set_xlabel(f"Exact sign/rank boundary ({units})\nFinite coordinates: {len(rows) - skipped}/{len(rows)} cases")
    save(fig, out / "oracle-boundary.pdf", provenance)


RENDERERS = {"one_shot": render_c1, "agreement": render_c2, "fixed_budget": render_c3,
             "audit_tables": render_audit_tables, "boundary": render_boundary}


def export(summaries, output, width, font=8.5, *, details=None, extend=None):
    number(width, 0.1, math.inf)
    number(font, 1, math.inf)
    obj = json.loads(summaries.read_text(encoding="utf-8"))
    if obj.get("schema_version") != 1 or not obj.get("provenance"):
        raise ValueError("Missing supported schema version or analysis provenance")
    if set(obj) - {"schema_version", "provenance", *RENDERERS}:
        raise ValueError("Unknown results sections")
    if not obj.keys() & RENDERERS.keys():
        raise ValueError("No measured results sections to render")
    provenance = obj["provenance"]
    if not isinstance(provenance, str) or len(provenance.splitlines()) != 1:
        raise ValueError("Provenance must be a single line")
    if extend is not None:
        obj = extend(obj)
    use_style(font)
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output) as working_dir:
        working = Path(working_dir)
        for key, renderer in RENDERERS.items():
            if key in obj:
                renderer(obj[key], width, working, provenance)
        if details is not None:
            details(working, provenance)
        # Publish only after every requested panel/table passes validation.
        dirs = {".pdf": "figures", ".tex": "tables"}
        files = sorted(working.iterdir())
        if not files or any(p.suffix not in dirs for p in files):
            raise ValueError("Unexpected renderer output")
        for p in files:
            dest = output / dirs[p.suffix] / p.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            p.replace(dest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summaries", type=Path)
    parser.add_argument("--output", type=Path, required=True, help="Root for figures/ and tables/ subdirectories")
    parser.add_argument("--width-in", type=float, required=True, help="Artwork width exactly as placed")
    parser.add_argument("--font-pt", type=float, default=8.5, help="Minimum PDF text size at that width")
    args = parser.parse_args()
    export(args.summaries, args.output, args.width_in, args.font_pt)


if __name__ == "__main__":
    main()
