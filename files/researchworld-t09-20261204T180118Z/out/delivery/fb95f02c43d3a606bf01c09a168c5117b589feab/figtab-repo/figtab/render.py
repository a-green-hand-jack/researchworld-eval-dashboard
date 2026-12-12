"""Render the study displays from experiment-owned outputs (no estimator fitting)."""

from hashlib import sha256
from importlib.metadata import version
from os.path import relpath
from pathlib import Path
import json

from matplotlib.lines import Line2D
from matplotlib.ticker import LogLocator
import numpy as np

from .figure_style import BLUE, GRAY, GREEN, GRID, VERMILION, WIDTH_IN, panel, plt


ROOT = Path(__file__).resolve().parent.parent
DESIGN_STYLES = {
    "individual": (GRAY, "o", "Individual"),
    "shuffled20": (VERMILION, "s", "Shuffled 20"),
    "aligned20": (BLUE, "^", "Aligned 20"),
    "shuffled80": (VERMILION, "P", "Shuffled 80"),
    "aligned80": (BLUE, "X", "Aligned 80"),
}
FOCAL_DESIGNS = ("individual", "shuffled20", "aligned20")


def mechanism_curves():
    """Evaluate, do not reimplement, the experiment's two spillover mechanisms."""
    from gate_study.simulate import MECHANISMS, mechanism

    s = np.linspace(0., 1., 401)
    z = np.zeros_like(s)
    signals = mechanism(z, s, z, z)
    return s, signals[:, MECHANISMS.index("linear")], signals[:, MECHANISMS.index("tail")]


def twin_curves(ax, s, linear, tail, blind_window):
    """Analytic panel: the two experiment-generating response curves."""
    lo, hi = blind_window
    inside = (s >= lo) & (s <= hi)
    if not np.array_equal(linear[inside], tail[inside]):
        raise ValueError("Twin responses differ inside the proposed blind window")
    panel(ax, "a", "Two spillover responses")
    ax.axvspan(lo, hi, color=GRID, lw=0)
    ax.plot(s, linear, color=BLUE, lw=1.6, label="Linear")
    ax.plot(s, tail, ls="--", color=VERMILION, lw=1.65, label="Tail change")
    ax.set(xlabel="Treated-neighbor fraction", ylabel="Spillover response", xlim=(-.03, 1.03),
           xticks=[0, .25, .5, .75, 1], xticklabels=["0", ".25", ".5", ".75", "1"],
           yticks=[-.5, 0, .5, 1, 1.5])
    ax.legend(loc="upper left", handlelength=1.8, borderaxespad=.2, labelspacing=.27)
    ax.grid(axis="y")


def range_mark(ax, y, value, lo, hi, *, color, marker, label=None, markersize=4):
    """Horizontal estimate/interval marks without assuming the CI brackets the estimate."""
    y, value, lo, hi = np.broadcast_arrays(y, value, lo, hi)
    valid = np.isfinite(lo) & np.isfinite(hi)
    if np.any(lo[valid] > hi[valid]):
        raise ValueError("Interval endpoints are reversed")
    cap = .065
    ax.hlines(y[valid], lo[valid], hi[valid], lw=1.0, color=color)
    ax.vlines(np.r_[lo[valid], hi[valid]], np.tile(y[valid], 2) - cap,
              np.tile(y[valid], 2) + cap, lw=.9, color=color)
    return ax.plot(value, y, marker, ms=markersize, color=color, label=label, ls="none")[0]


def lookup(frame, **spec):
    """Fail loudly on missing/duplicate result keys instead of aggregating silently."""
    for key, value in spec.items():
        frame = frame.loc[frame[key].isna() if value is None else frame[key] == value]
    if len(frame) != 1:
        raise ValueError(f"Expected exactly one result row for {spec}; got {len(frame)}")
    return frame.iloc[0]


def degree_plot(support, decomp, n=4096):
    """Sensitivity and conditional noise use different aggregation and axis scales."""
    degrees = [8, 32, 128]
    x = np.arange(len(degrees))
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(WIDTH_IN, 2.70))
    fig.subplots_adjust(left=.124, right=.98, bottom=.239, top=.80, wspace=.47)
    for design in FOCAL_DESIGNS:
        color, marker, label = DESIGN_STYLES[design]
        case = {"family": "regular", "n_nominal": n, "design": design}
        kappa = [lookup(support, **case, d_nominal=d) for d in degrees]
        low, high = np.array([[r.kappa_linear_lo, r.kappa_linear_hi] for r in kappa]).T
        middle = np.array([r.kappa_linear_mean for r in kappa])
        ax1.vlines(x, low, high, color=color, linewidth=1)
        ax1.plot(x, middle, marker=marker, color=color, ms=4, lw=1.2, label=label)
        for rho, ls, face in [(0, "--", "white"), (.5, "-", color)]:
            noise = [lookup(decomp, **case, d_nominal=d, rho=rho,
                            method="linear", mechanism="cubic").rms_noise_sd for d in degrees]
            ax2.plot(x, noise, ls, marker=marker, color=color, markerfacecolor=face,
                     ms=4, lw=1.2)
    panel(ax1, "a", "Curvature sensitivity")
    panel(ax2, "b", "Conditional noise")
    ax1.set_ylabel("Mean curvature factor")
    ax2.set_ylabel("RMS noise SD (outcome units)")
    ax2.set_yscale("log")
    ax2.yaxis.set_major_locator(LogLocator(base=10, subs=(1, 2, 4, 6), numticks=12))
    ax2.yaxis.set_minor_locator(plt.NullLocator())
    ax2.yaxis.set_major_formatter(plt.FormatStrFormatter("%g"))
    for ax in (ax1, ax2):
        ax.set(xlabel="Regular-graph degree", xticks=x, xticklabels=degrees, xlim=(-.17, 2.17))
        ax.grid(axis="y")
    fig.legend(*ax1.get_legend_handles_labels(), loc="upper center", ncol=3,
               bbox_to_anchor=(.50, 1.015), handlelength=1.35, columnspacing=1.0)
    ax2.legend([Line2D([0], [0], color=GRAY, ls=ls) for ls in ("--", "-")],
               ["Independent", "Block-correlated"], loc="upper right", ncol=2,
               bbox_to_anchor=(1.02, -.26), handlelength=1.25, columnspacing=.65,
               handletextpad=.32, borderaxespad=0.)
    return fig


def compact(x, precision=3):
    if not np.isfinite(x):
        return "—"
    return f"{x:.{precision}g}"


def twin_plot(twins, errors):
    case = {"family": "regular", "n_nominal": 4096, "d_nominal": 128,
            "design": "individual", "rho": 0.}
    pair = lookup(twins, **case)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(WIDTH_IN, 2.56))
    fig.subplots_adjust(left=.109, right=.979, bottom=.32, top=.82, wspace=.63)
    twin_curves(ax1, *mechanism_curves(), (.25, .75))
    for model, shift, color, marker, label in [
        ("linear", .12, BLUE, "o", "Linear OLS"),
        ("cv", -.12, GREEN, "D", "CV-selected"),
    ]:
        vals = [lookup(errors, **case, method=model, mechanism=m) for m in ("tail", "linear")]
        range_mark(ax2, np.arange(2) + shift, [r.bias for r in vals], [r.bias_lo for r in vals],
                   [r.bias_hi for r in vals], color=color, marker=marker, label=label)
    panel(ax2, "b", "Endpoint error")
    dashed_reference(ax2, 0.)
    ax2.set(xlabel="Mean GATE error", yticks=[0, 1], yticklabels=["Tail", "Linear"], ylim=(-.34, 1.34))
    ax2.grid(axis="x")
    ax2.xaxis.set_major_locator(plt.MaxNLocator(4))
    handles, labels = ax2.get_legend_handles_labels()
    fig.legend(handles, labels, loc="center", ncol=2, bbox_to_anchor=(.738, .964),
               columnspacing=.95, handletextpad=.28)
    blind = f"{int(pair.n_blind):,}/{int(pair.n_trials):,} allocations stay in shaded band"
    gap = compact(pair.mean_prediction_mse_diff)
    truth = f"{pair.truth_endpoint_gap:+.2g}"
    fig.text(.02, .108, blind, ha="left")
    fig.text(.02, .038, f"Tail − linear: true GATE {truth}; mean held-out OLS MSE difference {gap}", ha="left")
    return fig


def mapping_plot(pairs, cases, rho):
    """Contrast added exposure terms with prediction-selected flexibility."""
    labels = [c[0] for c in cases]
    y = np.arange(len(cases))[::-1]
    fig, axes = plt.subplots(1, 2, figsize=(WIDTH_IN, 2.82), sharex=True, sharey=True)
    fig.subplots_adjust(left=.272, right=.973, bottom=.204, top=.794, wspace=.25)
    for ax, mechanism, repair, letter, title in zip(
        axes, ("two_hop", "heterogeneous"), ("two_hop", "local_interaction"),
        ("a", "b"), ("Two-step spillover", "Heterogeneous effects"),
    ):
        for m, shift, color, marker, label in [
            (repair, .14, BLUE, "o", "Mapping repair"),
            ("cv", -.14, VERMILION, "s", "CV-selected"),
        ]:
            p = [lookup(pairs, **cell, rho=rho, mechanism=mechanism, design1=d, design0=d,
                        method1=m, method0="linear") for _, d, cell in cases]
            if not all(r.n_joint for r in p):
                raise ValueError(f"No joint endpoint fits: {mechanism}, {m}")
            range_mark(ax, y + shift, [r.rmse_diff for r in p], [r.rmse_diff_lo for r in p],
                       [r.rmse_diff_hi for r in p], color=color, marker=marker, label=label)
        ax.set(ylim=(-.46, len(y) - .54))
        panel(ax, letter, title)
        dashed_reference(ax, 0.)
        ax.grid(axis="x")
        ax.xaxis.set_major_locator(plt.MaxNLocator(4))
    axes[0].set_yticks(y, labels=labels)
    fig.supxlabel("Change in GATE RMSE vs. linear OLS (outcome units)", y=.019, x=.575)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper center", ncol=2,
               bbox_to_anchor=(.625, 1.0), handlelength=1.3, columnspacing=1.2)
    return fig


def kernel_plot(examples):
    keys = examples[["graph_id", "rep"]].drop_duplicates().to_numpy()
    if keys.shape != (1, 2) or tuple(keys[0]) != (15, 0):
        raise ValueError("Expected the predetermined graph and allocation for the kernel example")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(WIDTH_IN, 2.5))
    fig.subplots_adjust(left=.129, right=.974, bottom=.207, top=.78, wspace=.44)
    for design, ls in zip(FOCAL_DESIGNS, ("-", "--", "-.")):
        color, _, label = DESIGN_STYLES[design]
        g = examples.loc[examples.design == design].sort_values("s")
        ax1.plot(g.s, 100 * g["count"] / g["count"].sum(), color=color, ls=ls, lw=1.4, label=label)
        ax2.plot(g.s, g.kernel, color=color, ls=ls, lw=1.4)
    ax2.axhline(0., color=GRAY, lw=.8, dashes=(2, 2), zorder=0)
    panel(ax1, "a", "Observed doses")
    panel(ax2, "b", "Signed kernel")
    ax1.set(xlabel="Dose", ylabel="Nodes at each dose (%)")
    ax2.set(xlabel="Kernel argument", ylabel="Endpoint kernel")
    for ax in (ax1, ax2):
        ax.set(xlim=(0., 1.), xticks=[0., .25, .5, .75, 1.], xticklabels=["0", ".25", ".5", ".75", "1"])
        ax.grid(axis="y")
    fig.legend(*ax1.get_legend_handles_labels(), loc="upper center", ncol=3,
               bbox_to_anchor=(.53, 1.001), handlelength=1.5)
    return fig


def alignment_plot(pairs, topologies):
    """Matched fixed-size-sequence designs on each topology."""
    y = np.arange(len(topologies))[::-1]
    fig, axes = plt.subplots(1, 2, figsize=(WIDTH_IN, 2.72), sharex=True, sharey=True)
    fig.subplots_adjust(left=.215, right=.973, bottom=.205, top=.779, wspace=.28)
    for ax, rho, letter, title in zip(axes, (0., .5), ("a", "b"), ("Independent noise", "Block-correlated noise")):
        for clusters, offset, color, marker in [(20, .14, BLUE, "o"), (80, -.14, GREEN, "D")]:
            rows = [lookup(pairs, **cell, rho=rho, mechanism="cubic", method1="linear", method0="linear",
                           design1=f"aligned{clusters}", design0=f"shuffled{clusters}")
                    for _, cell in topologies]
            range_mark(ax, y + offset, [r.rmse_diff for r in rows], [r.rmse_diff_lo for r in rows],
                       [r.rmse_diff_hi for r in rows], color=color, marker=marker, label=f"{clusters} clusters")
        panel(ax, letter, title)
        dashed_reference(ax, 0.)
        ax.grid(axis="x")
        ax.set(ylim=(-.5, len(y) - .5))
        ax.xaxis.set_major_locator(plt.MaxNLocator(4))
    axes[0].set_yticks(y, labels=[label for label, _ in topologies])
    fig.supxlabel("Aligned − shuffled GATE RMSE (outcome units)", x=.59, y=.022)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper center", ncol=2,
               bbox_to_anchor=(.58, 1.00), handlelength=1.3)
    return fig


def dashed_reference(ax, x):
    ax.axvline(x, color=GRAY, lw=.8, dashes=(2, 2), zorder=0)


def write_manifest(path, files, objects):
    """Bind the generated assets to the analyzed bytes and render environment."""
    manifest = {
        "inputs": {relpath(p, ROOT): sha256(p.read_bytes()).hexdigest()
                   for p in sorted(set(Path(f).resolve() for f in files))},
        "render_packages": {pkg: version(pkg) for pkg in ("matplotlib", "pymupdf", "numpy", "pandas")},
        "objects": objects,
    }
    Path(path).write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
