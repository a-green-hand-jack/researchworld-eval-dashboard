#!/usr/bin/env python3
"""Render all primary-confirmation accuracy and loss curves, without smoothing."""

import argparse
from dataclasses import dataclass
import gzip
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator, PercentFormatter
import numpy as np

from plot_style import GRID, HELD, TRAIN, WIDTH_IN, context, save_vector, update_axis


@dataclass
class Trace:
    block: int
    width: int
    # Columns: update, train accuracy, held-out accuracy, train loss, held-out loss.
    values: np.ndarray
    failed: bool


def load_primary(manifest, traces_root):
    doc = json.loads(manifest.read_text())
    wave = doc["waves"]["primary"]
    spec = doc.get("default_spec", {}) | wave.get("override", {})
    if wave["mode"] != "primary":
        raise ValueError("the manifest's primary wave is not primary confirmation")
    blocks = wave["blocks"] if "blocks" in wave else list(range(*wave["block_range"]))
    widths = sorted(spec["grid_widths"])
    horizon = spec["H"]
    expected_held = spec["p"] ** 2 - spec["train_n"]
    if not blocks or len(set(blocks)) != len(blocks) or len(widths) != 4 or len(set(widths)) != 4:
        raise ValueError("expected a nonempty primary ledger with unique blocks and four unique widths")
    if min(spec["train_n"], expected_held, horizon) <= 0:
        raise ValueError("invalid train/held size or horizon")
    if horizon % 10:
        raise ValueError("the primary horizon must lie on the 10-update grid")
    files = traces_root / "primary"
    data = {w: [] for w in widths}
    fields = ("t", "train_correct", "held_correct", "train_loss", "held_loss")
    for block in sorted(blocks):
        path = files / f"{block}.json.gz"
        with gzip.open(path, "rt", encoding="utf-8") as f:
            payload = json.load(f)
        if [payload[k] for k in ("block", "mode", "spec", "schema")] != [block, "primary", spec, 1]:
            raise ValueError(f"{path}: bundle does not match the primary manifest or trace schema")
        columns = payload["trace_columns"]
        indices = [columns.index(k) for k in fields]
        arms = payload["arms"]
        if set(arms) != {f"native_{w}" for w in widths}:
            raise ValueError(f"{path}: native sweep arms differ from the manifest")
        for width in widths:
            name = f"native_{width}"
            arm = arms[name]
            n, m = arm["train_n"], arm["held_n"]
            if (arm["actual_budget"], n, m) != (horizon, spec["train_n"], expected_held):
                raise ValueError(f"{path}/{name}: unexpected horizon or train/held counts")
            failure = arm["first_nonfinite_evaluation"]
            stop = horizon if failure is None else failure - 10
            if failure is not None and (not 0 <= failure <= horizon or failure % 10):
                raise ValueError(f"{path}/{name}: invalid failure checkpoint")
            rows = np.array([[row[i] for i in indices] for row in arm["rows"]], dtype=float).reshape(-1, len(fields))
            if not np.array_equal(rows[:, 0], np.arange(0, stop + 1, 10)):
                raise ValueError(f"{path}/{name}: missing or off-grid trace rows")
            last = arm["last_valid_update"]
            if last != (int(rows[-1, 0]) if len(rows) else None):
                raise ValueError(f"{path}/{name}: last valid checkpoint mismatch")
            if not np.isfinite(rows).all():
                raise ValueError(f"{path}/{name}: nonfinite value reported as valid")
            rows[:, 1:3] /= [n, m]
            if np.any((rows[:, 1:3] < 0) | (rows[:, 1:3] > 1)) or np.any(rows[:, 3:] < 0):
                raise ValueError(f"{path}/{name}: invalid accuracy or cross-entropy")
            data[width].append(Trace(block, width, rows, failure is not None))
    if not any(len(trace.values) for traces in data.values() for trace in traces):
        raise ValueError("no valid measured checkpoint for any allocated run")
    return spec, data


def plot(spec, data, metric, *, linear_to=None):
    horizon = spec["H"]
    if linear_to is not None and not (0 < linear_to < horizon):
        raise ValueError("symlog transition must lie inside the update horizon")
    accuracy = metric == "accuracy"
    columns = (1, 2) if accuracy else (3, 4)
    with context():
        fig, ax = plt.subplots(2, 2, figsize=(WIDTH_IN, 3.95), sharex=True, sharey=True)
        fig.subplots_adjust(left=.15, right=.953, bottom=.18, top=.85, wspace=.18, hspace=.35)
        for width, axes in zip(data, ax.ravel(), strict=True):
            traces = data[width]
            failed = sum(trace.failed for trace in traces)
            for trace in traces:
                if len(trace.values):
                    for c, color, ls in zip(columns, (TRAIN, HELD), ("-", "--"), strict=True):
                        axes.plot(trace.values[:, 0], trace.values[:, c], color=color, linestyle=ls,
                                  linewidth=.65, alpha=.44, rasterized=False,
                                  marker="." if len(trace.values) == 1 else None, markersize=2)
            support = f"n={len(traces)}" + (f", {failed} failed" if failed else "")
            axes.set_title(f"Width {width} ({support})", loc="left", pad=3)
            axes.set_xlim(0, horizon)
            axes.grid(axis="y", linewidth=.45, color=GRID)
            axes.tick_params(axis="both", length=2.6, pad=2.7)
        # set_*scale applies to shared axes; locators are set after scaling.
        if linear_to is not None:
            ax[0, 0].set_xscale("symlog", linthresh=linear_to)
        update_axis(ax[0, 0].xaxis, horizon, linear_to)
        if accuracy:
            ax[0, 0].set_ylim(-.015, 1.015)
            ax[0, 0].set_yticks([0, .5, 1], labels=["0%", "50%", "100%"])
            ax[0, 0].yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        else:
            ax[0, 0].set_ylim(bottom=0)
            ax[0, 0].yaxis.set_major_locator(MaxNLocator(nbins=4, steps=[1, 2, 5, 10]))
        xlabel = "Optimizer updates" if linear_to is None else f"Optimizer updates (symlog; linear to {linear_to:,})"
        fig.supxlabel(xlabel, y=.082, fontsize=10)
        fig.supylabel("Accuracy" if accuracy else "Mean cross-entropy", x=.017, fontsize=10)
        fig.legend([
            Line2D([0], [0], color=TRAIN, linewidth=1.1),
            Line2D([0], [0], color=HELD, linestyle="--", linewidth=1.1),
        ], ["Training pairs", "Held-out pairs"], loc="upper center", bbox_to_anchor=(.55, .985),
            ncol=2, frameon=False, columnspacing=2, handlelength=3)
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--traces", type=Path, required=True, help="trace root containing primary/")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--linear-to", type=int, help="use symlog updates, linear up to this many updates")
    args = parser.parse_args()
    spec, traces = load_primary(args.manifest, args.traces)
    args.output.mkdir(parents=True, exist_ok=True)
    for metric in ("accuracy", "loss"):
        fig = plot(spec, traces, metric, linear_to=args.linear_to)
        save_vector(fig, args.output / f"native_{metric}_traces.pdf")
        plt.close(fig)


if __name__ == "__main__":
    main()
