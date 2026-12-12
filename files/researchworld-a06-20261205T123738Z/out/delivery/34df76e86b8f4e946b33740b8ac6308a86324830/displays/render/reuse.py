"""Real reuse and decision-agreement figure from validated replay artifacts."""

from dataclasses import dataclass
import json
from pathlib import Path

from matplotlib import colormaps
from matplotlib.colors import ListedColormap, LogNorm
from matplotlib.ticker import MaxNLocator
import numpy as np

from .gain_support import BinnedGain, gain_bins
from .style import BLUE, GREEN, INK, ORANGE, PURPLE, display_figure, icml_style, write_vector_pdf


@dataclass(frozen=True)
class Gap:
    """An experiment-supplied estimate and interval in pp, not recomputed here."""

    n: int
    K: int
    metric: str  # accuracy or gain
    mean_pp: float
    lower_pp: float
    upper_pp: float


def observed_gain_bins(episode_path, *, N, n, K):
    """Read the full-menu primary real episode export from replay/run.py."""
    episode_path = Path(episode_path)
    meta = json.loads(episode_path.with_suffix(".json").read_text())
    if (meta["domain"], meta["N"], meta["n"], meta["K"], meta["path"]) != ("real", N, n, K, 0):
        raise ValueError("gain pairs must be from the primary full-menu real replay")
    with np.load(episode_path, allow_pickle=False) as z:
        episodes = z["episode"]
        if not np.array_equal(episodes, np.arange(len(episodes))) or np.any(z["panel"] != 0):
            raise ValueError("gain pairs must enumerate the independent real permutations once")
        search = z["search_correct"].astype(np.int64) - z["search_default_correct"]
        fresh = z["oracle_correct"].astype(np.int64) - z["oracle_default_correct"]
        if len(search) != len(episodes) or (search < 0).any():
            raise ValueError("invalid exhaustive real replay counts")
    return gain_bins(search, fresh, n, N - n)


def _draw_gaps(ax, records, ns, Ks):
    x = np.arange(len(ns), dtype=float)
    colors = [BLUE, ORANGE, GREEN, PURPLE]
    markers = ["o", "s", "^", "D"]
    styles = ["solid", "dashed", "dashdot", "dotted"]
    if len(Ks) > len(markers):
        raise ValueError("too many menu sizes for this figure design")
    handles = []
    ax.axhline(0, color="#777777", lw=0.6, zorder=0)
    shifts = np.linspace(-0.18, 0.18, len(Ks)) if len(Ks) > 1 else [0.0]
    for i, (K, dx) in enumerate(zip(Ks, shifts)):
        cells = [records[n, K] for n in ns]
        mean, low, high = np.array([(a.mean_pp, a.lower_pp, a.upper_pp) for a in cells]).T
        if not np.isfinite([mean, low, high]).all() or np.any(low > high):
            raise ValueError("invalid reuse confidence limits")
        ax.vlines(x + dx, low, high, color=colors[i], lw=0.9, zorder=2)
        line, = ax.plot(x + dx, mean, color=colors[i], marker=markers[i], linestyle=styles[i],
                        markerfacecolor="none", markeredgewidth=0.85, markersize=4.4,
                        label=f"{K} prompts", zorder=2)
        handles.append(line)
    ax.set_xticks(x, labels=ns)
    ax.set_xlim(-0.35, x[-1] + 0.35)
    ax.set_xlabel("Search questions")
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4))
    ax.ticklabel_format(axis="y", style="plain", useOffset=False)
    return handles


def _draw_joint(ax, binned):
    e = binned.edges_pp
    counts = np.ma.masked_equal(binned.counts.T, 0)
    vmax = max(2, int(counts.max()))
    palette = ListedColormap(colormaps["Blues"](np.linspace(0.25, 1, 256)))
    heat = ax.pcolormesh(e, e, counts, cmap=palette, norm=LogNorm(vmin=1, vmax=vmax), zorder=0)
    ax.plot(e[[0, -1]], e[[0, -1]], color="#545454", lw=0.6, zorder=1)
    for threshold, ls in ((0, "--"), (2, ":")):
        ax.axhline(threshold, color=INK, lw=0.75, ls=ls, zorder=2)
        ax.axvline(threshold, color=INK, lw=0.75, ls=ls, zorder=2)
    ax.set_aspect("equal", adjustable="box")
    ax.set(xlim=(e[0], e[-1]), ylim=(e[0], e[-1]),
           xlabel="Search gain (pp)", ylabel="Fresh gain (pp)")
    ax.xaxis.set_major_locator(MaxNLocator(nbins=4, integer=True))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4, integer=True))
    return heat, [10**i for i in range(len(str(vmax)))] if vmax >= 10 else [1, vmax]


def render_reuse(path, gaps: list[Gap], binned: BinnedGain, *, ns, Ks):
    """Write the full-width figure. Verify counts against replay before calling."""
    ns, Ks = tuple(ns), tuple(Ks)
    lookup = {(row.metric, row.n, row.K): row for row in gaps}
    expected = {(metric, n, K) for metric in ("accuracy", "gain") for n in ns for K in Ks}
    if not ns or not Ks or set(lookup) != expected or len(lookup) != len(gaps):
        raise ValueError("reuse figure requires one aggregate estimate per metric, n and K")
    with icml_style():
        fig = display_figure("wide", 2.8)
        gs = fig.add_gridspec(2, 3, width_ratios=(1, 1, 1.25), height_ratios=(1, 0.11))
        axa = fig.add_subplot(gs[0, 0])
        axb = fig.add_subplot(gs[0, 1], sharey=axa)
        axc = fig.add_subplot(gs[0, 2])
        for ax, metric, title in ((axa, "accuracy", "(a) Accuracy reuse"),
                                  (axb, "gain", "(b) Paired gain reuse")):
            handles = _draw_gaps(ax, {(n, K): lookup[metric, n, K] for n in ns for K in Ks}, ns, Ks)
            ax.set_title(title, loc="left")
        axa.set_ylabel("Search minus fresh (pp)")
        axb.tick_params(axis="y", labelleft=False)
        axc.set_title("(c) Paired gain agreement", loc="left")
        heat, ticks = _draw_joint(axc, binned)
        cax = fig.add_subplot(gs[1, 2])
        cb = fig.colorbar(heat, cax=cax, orientation="horizontal", ticks=ticks,
                          format="%d", label="Episodes per bin")
        cb.minorticks_off()
        cb.outline.set_linewidth(0.55)
        leg_ax = fig.add_subplot(gs[1, :2])
        leg_ax.axis("off")
        leg_ax.legend(handles=handles, loc="center", ncol=len(Ks), columnspacing=0.75,
                      handletextpad=0.4, borderpad=0)
        write_vector_pdf(fig, path)
