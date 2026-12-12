"""Native strict-winner stochastic figure and its count table.

Inputs are normalized display records. The analysis owns the trial signs,
confidence limits and deterministic statuses; this module only renders them.
"""

from dataclasses import dataclass
from enum import Enum
from numbers import Integral
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator, PercentFormatter
import numpy as np

from style import GPT, GRID, HUMAN, INK, MUTED, TEXT_WIDTH_IN, paper_style, save_pdf
from table_text import percent, tex_text


def _integer(value):
    return isinstance(value, Integral) and not isinstance(value, bool)


class Audit(str, Enum):
    CERTIFIED = "Certified no overtake"
    WITNESS = "Overtake found"
    UNRESOLVED = "Unresolved"


@dataclass(frozen=True)
class TrialSummary:
    total: int
    definite: int
    ambiguous: int
    mc_lower: float
    mc_upper: float

    def __post_init__(self):
        if not (all(map(_integer, (self.total, self.definite, self.ambiguous)))
                and self.total > 0 and min(self.definite, self.ambiguous) >= 0
                and self.definite + self.ambiguous <= self.total):
            raise ValueError("inconsistent trial counts")
        lo, hi = self.empirical
        if not 0 <= self.mc_lower <= lo <= hi <= self.mc_upper <= 1:
            raise ValueError("pointwise MC interval must contain the empirical range")

    @property
    def empirical(self):
        return self.definite / self.total, (self.definite + self.ambiguous) / self.total


@dataclass(frozen=True)
class BudgetPoint:
    k: int
    audit: Audit
    trials: TrialSummary | None

    def __post_init__(self):
        if not _integer(self.k) or self.k < 0 or not isinstance(self.audit, Audit):
            raise ValueError("invalid budget point")
        if self.audit == Audit.CERTIFIED and self.trials and self.trials.definite:
            raise ValueError("verified trial overtake contradicts deterministic certificate")


@dataclass(frozen=True)
class NativePanel:
    title: str
    n_rows: int
    budgets: tuple[BudgetPoint, ...]
    # For a non-strict baseline, keep the whole panel and label why there is
    # no strict-winner event. Do not manufacture a leader or event rate.
    not_applicable: str | None = None

    def __post_init__(self):
        if not _integer(self.n_rows) or self.n_rows <= 0 or not self.title.strip():
            raise ValueError("invalid native schedule")
        if self.not_applicable and self.budgets:
            raise ValueError("cannot give strict-winner trials for a non-strict baseline")
        if not self.not_applicable and not self.budgets:
            raise ValueError("missing strict-winner budget grid")
        k = [p.k for p in self.budgets]
        if k != sorted(set(k)) or (k and k[-1] > self.n_rows):
            raise ValueError("budget counts must be achieved, unique, sorted and feasible")


_AUDIT_STYLE = {
    Audit.CERTIFIED: dict(marker="s", mfc=HUMAN, mec=HUMAN),
    Audit.WITNESS: dict(marker="^", mfc=GPT, mec=GPT),
    Audit.UNRESOLVED: dict(marker="o", mfc="white", mec=MUTED),
}
_STRUCTURAL = dict(marker="s", mfc="white", mec=INK, mew=1.05)
_NOT_RUN = dict(marker="x", mfc="none", mec=MUTED, mew=1.05)
_SCALE = 0.001   # 0.1% of fitted rows, used only for spacing the budget axis


def _x_transform(x):
    # Matplotlib transforms non-data extents too; a signed extension stays
    # finite for padding below zero, without changing any data coordinate.
    return np.sign(x) * np.log1p(np.abs(x) / _SCALE)


def _x_inverse(x):
    return np.sign(x) * _SCALE * np.expm1(np.abs(x))


def _limits(panels):
    xmax = max([0.05] + [p.k / panel.n_rows for panel in panels for p in panel.budgets])
    xp = _x_transform(xmax) * .048
    intervals = [p.trials.mc_upper for panel in panels for p in panel.budgets
                 if p.trials is not None and p.audit != Audit.CERTIFIED]
    ymax = max(intervals, default=.01)
    ypad = min(.04, max(ymax, .001) * .09)
    return (_x_inverse(-xp), _x_inverse(_x_transform(xmax) + xp)), (-ypad, ymax + ypad)


def make_native_random(panels: tuple[NativePanel, ...], *, zoom_mt=False):
    """Return a 5.5-inch figure, without generating any data or fake trials."""
    if len(panels) != 3 or len({p.title for p in panels}) != 3:
        raise ValueError("expected three named native schedules")
    xlim, all_ylim = _limits(panels)
    ylims = (_limits(panels[:1])[1], _limits(panels[1:])[1]) if zoom_mt else (all_ylim,)
    with paper_style():
        fig = plt.figure(figsize=(TEXT_WIDTH_IN, 3.))
        geo = dict(left=.15, right=.987, bottom=.294, top=.91, hspace=.025, height_ratios=(1, .15))
        if zoom_mt:
            gs = fig.add_gridspec(2, 4, wspace=.075, width_ratios=(1., .42, 1., 1.), **geo)
            columns, groups = (0, 2, 3), (0, 1, 1)
        else:
            gs = fig.add_gridspec(2, 3, wspace=.12, **geo)
            columns, groups = (0, 1, 2), (0, 0, 0)
        first = {}
        for idx, (panel, col, group) in enumerate(zip(panels, columns, groups)):
            lead = group not in first
            ax = fig.add_subplot(gs[0, col], sharey=first.get(group))
            first.setdefault(group, ax)
            strip = fig.add_subplot(gs[1, col], sharex=ax)
            ax.set_xscale("function", functions=(_x_transform, _x_inverse))
            ax.set_xlim(xlim)
            ax.set_ylim(ylims[group])
            ticks = [0., .0025, .01, .05]
            labels = ["0", "0.25", "1", "5"]
            if xlim[1] >= .104:
                ticks.append(.10)
                labels.append("10")
            strip.set_xticks(ticks, labels)
            ax.tick_params(axis="x", bottom=False, labelbottom=False)
            ax.yaxis.set_major_locator(MaxNLocator(nbins=4, min_n_ticks=2, prune="lower"))
            ax.yaxis.set_major_formatter(PercentFormatter(1.0))
            ax.tick_params(axis="y", labelleft=lead, left=lead, length=2)
            ax.set_title(panel.title, pad=5)
            ax.grid(axis="y", color=GRID, linewidth=.6)
            ax.set_axisbelow(True)
            ax.spines["bottom"].set_visible(False)
            strip.spines["left"].set_visible(False)
            strip.set_yticks([])
            strip.set_ylim(-1, 1)
            strip.tick_params(axis="x", pad=3, length=2)
            if idx == 0:
                ax.set_ylabel("Strict overtake probability")
                strip.set_ylabel("Audit", rotation=0, va="center", ha="right", labelpad=5)
            if panel.not_applicable:
                ax.text(.5, .5, panel.not_applicable, transform=ax.transAxes,
                        ha="center", va="center", color=MUTED)
                continue
            for p in panel.budgets:
                x = p.k / panel.n_rows
                strip.plot(x, 0, ls="none", ms=4.6, **_AUDIT_STYLE[p.audit])
                if p.audit == Audit.CERTIFIED:
                    ax.plot(x, 0, ls="none", ms=4.6, **_STRUCTURAL, zorder=4)
                elif p.trials:
                    summary = p.trials
                    lo, hi = summary.empirical
                    ax.vlines(x, summary.mc_lower, summary.mc_upper, color=MUTED,
                              linewidth=.75, zorder=2)
                    ax.plot([x, x], [summary.mc_lower, summary.mc_upper], ls="none",
                            marker="_", ms=4.0, mew=.75, color=MUTED, zorder=2)
                    if lo != hi:
                        ax.vlines(x, lo, hi, color=INK, linewidth=3.2, zorder=4)
                    elif lo == 0.:
                        ax.plot(x, lo, ls="none", marker="o", ms=3.6, mfc="white",
                                mec=INK, zorder=4)
                    else:
                        ax.plot(x, lo, ls="none", marker="o", ms=3.6, color=INK, zorder=4)
                else:
                    # Column coordinates, no y value: a missing run cannot
                    # look like a zero-probability observation.
                    ax.plot(x, .95, transform=ax.get_xaxis_transform(), ls="none",
                            ms=4.6, **_NOT_RUN)
        fig.supxlabel("Changed judgments (% of fitted rows; nonlinear scale)",
                      x=.552, y=.173, fontsize=9)
        samples = [p.trials for panel in panels for p in panel.budgets
                   if p.trials is not None and p.audit != Audit.CERTIFIED]
        annotation = []
        if any(s.definite > 0 and not s.ambiguous for s in samples):
            annotation.append((Line2D([], [], ls="none", marker="o", ms=3.6, color=INK), "Trial rate"))
        if any(not s.definite and not s.ambiguous for s in samples):
            annotation.append((Line2D([], [], ls="none", marker="o", ms=3.6, mfc="white", mec=INK), "Trial zero"))
        if any(s.ambiguous for s in samples):
            annotation.append((Line2D([], [], ls="-", lw=3, color=INK), "Ambiguity"))
        if samples:
            annotation.append((Line2D([], [], ls="-", lw=.75, color=MUTED), "95% MC"))
        annotation.append((Line2D([], [], ls="none", ms=4.6, **_STRUCTURAL), "Structural zero"))
        event, event_labels = map(list, zip(*annotation))
        if any(p.trials is None and p.audit != Audit.CERTIFIED for panel in panels for p in panel.budgets):
            event.append(Line2D([], [], ls="none", ms=4.6, **_NOT_RUN))
            event_labels.append("Not run")
        audit = [Line2D([], [], ls="none", ms=4.6, **_AUDIT_STYLE[q]) for q in Audit]
        for items, labels, y in ((event, event_labels, .076),
                                 (audit, [q.value for q in Audit], .001)):
            fig.legend(items, labels, loc="lower center", bbox_to_anchor=(.5, y),
                       borderpad=.25, ncols=len(items), frameon=False,
                       handlelength=.85, handletextpad=.32, columnspacing=.8)
    return fig


def render_native_random(panels: tuple[NativePanel, ...], output: Path, *, zoom_mt=False):
    fig = make_native_random(panels, zoom_mt=zoom_mt)
    try:
        save_pdf(fig, output)
    finally:
        plt.close(fig)


def native_random_counts_tex(panels: tuple[NativePanel, ...]) -> str:
    """Appendix companion: d, a and R are shown even at a structural zero."""
    lines = [
        r"\begin{tabular}{@{}rrrrrrrl@{}}",
        r"\toprule",
        r"Rows & Share (\%) & $R$ & $d$ & $a$ & Empirical (\%) & 95\% MC (\%) & Audit \\",
        r"\midrule",
    ]
    for idx, panel in enumerate(panels):
        if idx:
            lines.append(r"\addlinespace")
        title = tex_text(panel.title)
        lines.append(rf"\multicolumn{{8}}{{@{{}}l}}{{\textbf{{{title}}} ($N={panel.n_rows:,}$)}} \\")
        if panel.not_applicable:
            lines.append(rf"\multicolumn{{8}}{{@{{}}l}}{{{tex_text(panel.not_applicable)}}} \\")
        for p in panel.budgets:
            summary = p.trials
            verdict = {Audit.CERTIFIED: "Certified", Audit.WITNESS: "Witnessed",
                       Audit.UNRESOLVED: "Unresolved"}[p.audit]
            if summary is not None:
                lo, hi = summary.empirical
                observed = percent(lo) if lo == hi else f"[{percent(lo)}, {percent(hi)}]"
                interval = f"[{percent(summary.mc_lower)}, {percent(summary.mc_upper)}]"
                evidence = [str(summary.total), str(summary.definite), str(summary.ambiguous),
                            observed, interval]
            else:
                evidence = ["--"] * 5
            fields = [str(p.k), percent(p.k / panel.n_rows), *evidence, verdict]
            lines.append(" & ".join(fields) + r" \\")
    lines.extend([r"\bottomrule", r"\end{tabular}"])
    return "\n".join(lines) + "\n"
