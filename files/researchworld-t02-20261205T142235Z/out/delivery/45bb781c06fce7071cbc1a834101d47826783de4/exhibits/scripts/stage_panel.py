"""Display the early-fit and post-gate held-out contrasts on separate axes."""

import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator, FuncFormatter, MaxNLocator

from plot_style import HELD, TRAIN, WIDTH_IN, context, tick_number
from results_io import Interval, fixed, natural, number, one


def stage_rows(contrasts, narrow_width):
    early = one(contrasts, wave="stage", rule="primary", endpoint="F",
                left_arm=f"native_{narrow_width}", right_arm="early_add")
    late = one(contrasts, wave="stage", rule="primary", endpoint="G", left_arm="late_sham", right_arm="late_add")
    return early, late


def support(row, joint_key):
    allocated, present, full, joint = (natural(row, k) for k in ("allocated_n", "pair_present_n", "pair_full_n", joint_key))
    if not 0 <= full <= present <= allocated or not 0 <= joint <= present:
        raise ValueError("invalid stage coverage")
    return allocated, present, full, joint


def fmt_signed(x):
    if x is None:
        return "not estimable"
    return fixed(x, signed=True).replace("-", "−")


def interval_draw(ax, iv, color, margin, fit_cutoff):
    guides = [0]
    if margin is not None:
        if not margin > 0:
            raise ValueError("invalid nonpositive equivalence margin")
        ax.axvspan(-margin, margin, color="#e5edf1", lw=0)
        guides += [-margin, margin]
    if fit_cutoff is not None:
        guides.append(fit_cutoff)
        ax.axvline(fit_cutoff, color="#3f5662", linewidth=1, linestyle="--", zorder=1)
    ax.axvline(0, color="#5c6166", linewidth=.8, zorder=1)
    if iv.estimate is not None:
        ax.plot([iv.low, iv.high], [0, 0], color=color, linewidth=1.9, solid_capstyle="butt", zorder=2)
        ax.vlines([iv.low, iv.high], -.105, .105, color=color, linewidth=1.1, zorder=2)
        ax.scatter([iv.estimate], [0], color=color, s=26, marker="o", zorder=3)
        guides += [iv.low, iv.high, iv.estimate]
    else:
        ax.text(.5, .49, "No evaluable pairs", transform=ax.transAxes, ha="center", va="center",
                bbox={"facecolor": "white", "edgecolor": "none"})
    start, stop = min(guides), max(guides)
    pad = max(1., .1 * (stop-start))
    # Show zero even if every estimate and interval is far from it.
    ax.set_xlim(start-pad, stop+pad)
    ax.set_ylim(-.6, .6)
    ax.spines["left"].set_visible(False)
    ax.spines["bottom"].set_linewidth(.55)
    ax.set_yticks([])
    loc = MaxNLocator(nbins=4, min_n_ticks=2)
    candidates = loc.tick_values(start, stop)
    ticks = {float(v) for v in candidates if start-pad <= v <= stop+pad}
    ax.xaxis.set_major_locator(FixedLocator(sorted(ticks)))
    ax.xaxis.set_major_formatter(FuncFormatter(tick_number))
    ax.tick_params(axis="x", length=2.7, pad=2.3)


def make_stage_figure(early, late, audit, *, horizon_l, fit_cutoff=-10):
    """No complete-follow-up imputation, risk conversion, or active-null decision."""
    early_interval, late_interval = Interval.from_result(early), Interval.from_result(late)
    allocation, early_present, early_full, early_joint = support(early, "joint_F_n")
    late_allocated, eligible, late_full, late_joint = support(late, "joint_G_n")
    if allocation != late_allocated or early_present != allocation:
        raise ValueError("stage arms are drawn from different allocated ledgers")
    fit_h = natural(early, "horizon")
    if eligible and natural(late, "horizon") != horizon_l:
        raise ValueError("late analysis horizon disagrees with the frozen protocol")
    if not math.isfinite(fit_cutoff) or fit_cutoff >= 0:
        raise ValueError("early-fit cutoff must represent earlier fitting")
    margin = number(late, "margin")
    with context():
        fig = plt.figure(figsize=(WIDTH_IN, 3.15))
        left = fig.add_axes((.054, .59, .410, .15))
        right = fig.add_axes((.549, .59, .410, .15))
        interval_draw(left, early_interval, TRAIN, None, fit_cutoff)
        interval_draw(right, late_interval, HELD, margin, None)
        for ax, x, title, comparator, iv, unit in [
            (left, .044, "A   Fit from initialization", "Early add minus narrow", early_interval, "Optimizer updates"),
            (right, .539, "B   Held-out after the fit gate", "Post-fit add minus resume sham", late_interval, "Post-gate updates"),
        ]:
            fig.text(x, .95, title, size=10, weight="bold", va="top")
            fig.text(x, .87, comparator, va="top")
            pair_label = (f"{fmt_signed(iv.estimate)}  [{fmt_signed(iv.low)}, {fmt_signed(iv.high)}]" if iv.estimate is not None
                          else "Contrast not estimable")
            fig.text(x, .79, pair_label, va="top")
            ax.set_xlabel(unit, labelpad=2.2)
        fig.text(.044, .409, f"Cap {fit_h:,} · {early_full}/{allocation} evaluated", va="top")
        fig.text(.044, .337, f"Joint fit: {early_joint}/{allocation}", va="top")
        cutoff_text = f"Dashed: {fit_cutoff:g} earlier-fit criterion".replace("-", "−")
        fig.text(.044, .265, cutoff_text, va="top")
        fig.text(.539, .409, f"Cap {horizon_l:,} · {eligible}/{allocation} eligible", va="top")
        fig.text(.539, .337, f"Joint passage: {late_joint}/{eligible} · {late_full} evaluated" if eligible
                 else "No eligible pair for joint passage", va="top")
        margin_text = (f"Shading: ±{margin:g} updates" if margin is not None else "No frozen equivalence margin")
        fig.text(.539, .265, margin_text, va="top")
        rule = Line2D([.044, .953], [.198, .198], color="#7d8285", linewidth=.5, transform=fig.transFigure)
        fig.add_artist(rule)
        fig.text(.044, .167, f"Unchanged logits: at init {audit['early_equal']}/{allocation}; post-fit {audit['late_equal']}/{eligible}." if eligible
                 else f"Unchanged logits: at init {audit['early_equal']}/{allocation}; no post-fit insertion.", va="top")
        diagnostics = (f"Sham overlap reproduced: {audit['sham_ok']}/{eligible}. Active added block: {audit['active']}/{eligible}." if eligible
                       else "No eligible late pair for sham or activity checks.")
        fig.text(.044, .093, diagnostics, va="top")
    return fig
