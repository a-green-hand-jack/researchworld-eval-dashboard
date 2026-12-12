"""Matched decision figure: common methods and caps within each setting."""

from dataclasses import dataclass

import numpy as np

from .style import BLUE, GREEN, INK, ORANGE, PURPLE, display_figure, icml_style, write_vector_pdf

# Fixed-only exact remains a distinct policy, not an interim group-look result.
POLICIES = {
    "hybrid": ("Hybrid", BLUE, "o"),
    "audit": ("Audit-only betting", GREEN, "s"),
    "exact_group": ("Exact group-look", ORANGE, "^"),
    "exact_fixed": ("Exact one-look", PURPLE, "D"),
    "search_only": ("Discounted search only", INK, "x"),
}


@dataclass(frozen=True)
class AdoptionSetting:
    title: str
    n: int
    episodes: int
    alternatives: int
    rows: dict  # one canonical decisions.csv row per policy

    def axis_label(self):
        return (f"{self.title}\nSearch: {self.n:,}\n"
                f"Alt.: {self.alternatives:,}/{self.episodes:,}")


def render_adoption(path, settings):
    """Draw fractions as percentages; a missing power denominator is labeled."""
    with icml_style():
        fig = display_figure("wide", 3.22)
        gs = fig.add_gridspec(2, 3, height_ratios=(1, 0.12))
        axes = [fig.add_subplot(gs[0, 0])]
        axes += [fig.add_subplot(gs[0, i], sharey=axes[0]) for i in (1, 2)]
        fields = ("false_joint", "power", "mean_audit_calls")
        titles = ("(a) False certification", "(b) Power", "(c) Audit cost")
        units = ("Percent of episodes", "Percent of alternatives", "Mean capped calls")
        y = np.arange(len(settings), dtype=float)
        shifts = np.linspace(-0.30, 0.30, len(POLICIES))
        handles = []
        for j, (ax, field, title, unit) in enumerate(zip(axes, fields, titles, units)):
            scale = 100 if field != "mean_audit_calls" else 1
            ax.set(title=title, xlabel=unit, ylim=(y[-1] + 0.53, -0.53))
            # Alternating white space, not shaded bands behind text.
            for split in y[:-1] + 0.5:
                ax.axhline(split, color="#cccccc", lw=0.55, zorder=0)
            ax.tick_params(axis="y", length=0)
            if j == 0:
                ax.set_yticks(y, labels=[s.axis_label() for s in settings])
                ax.axvline(5, color="#555555", lw=0.6, ls="--", zorder=1)
            else:
                ax.tick_params(axis="y", labelleft=False)
                ax.spines["left"].set_visible(False)
            xmax = 6 if j == 0 else 100 if j == 1 else 1
            for (method, (label, color, marker)), offset in zip(POLICIES.items(), shifts):
                for i, s in enumerate(settings):
                    if (field == "power" and s.alternatives == 0 or
                            field == "false_joint" and s.alternatives == s.episodes):
                        continue
                    val, lo, hi = [s.rows[method][k] * scale for k in (field, field + "_lo", field + "_hi")]
                    if not np.isfinite([val, lo, hi]).all() or lo > hi:
                        raise ValueError(f"invalid adoption estimates for {s.title} {method} {field}")
                    yy = y[i] + offset
                    ax.hlines(yy, max(0, lo), hi, color=color, lw=0.75, zorder=2)
                    ax.plot(val, yy, color=color, marker=marker, markersize=4.3, lw=0,
                            markeredgewidth=0.85, markerfacecolor="white", zorder=3,
                            clip_on=False)
                    xmax = max(xmax, val, hi)
                if j == 0:
                    line, = ax.plot([], [], color=color, marker=marker, markersize=4.3,
                                    markeredgewidth=0.85, markerfacecolor="white", label=label)
                    handles.append(line)
            # A little inset for markers centered exactly on 0 or 100.
            ax.set_xlim(-0.025 * xmax, 1.045 * xmax)
            if field == "false_joint":
                for i, s in enumerate(settings):
                    if s.alternatives == s.episodes:
                        ax.text(0.48 * xmax, y[i], "0 false certificates\nNo oracle nulls", ha="center", va="center")
            if field == "power":
                ax.set_xticks([0, 25, 50, 75, 100])
                for i, s in enumerate(settings):
                    if s.alternatives == 0:
                        ax.text(50, y[i], "No alternatives", ha="center", va="center")
            else:
                ax.locator_params(axis="x", nbins=4)
        leg_ax = fig.add_subplot(gs[1, :])
        leg_ax.axis("off")
        leg_ax.legend(handles=handles, loc="center", ncol=len(handles),
                      columnspacing=1.0, handletextpad=0.45, borderpad=0)
        write_vector_pdf(fig, path)
