#!/usr/bin/env python3
"""Render aligned horizontal rate profiles from a prepared display spec.

This renderer is intentionally not an analysis selector. The selector supplies
all planned marks, original numeric values, and evidence/support metadata. It
must prepare an independent expected ledger for audit_panels.py.
"""
import argparse
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D


STYLE = {
    "joint": ("o", "#202020", True),
    "signed": ("s", "#00628b", False),
    "vector": ("^", "#964705", False),
    "decision": ("D", "#202020", True),
    "ungated": ("x", "#575757", False),
    "bound": ("|", "#575757", False),
}
META = ("planned", "eligible", "attempted", "used", "events", "unit",
        "series", "slice", "layer", "uncertainty", "method", "display", "note")


def unique(items, desc):
    result = {row["id"]: row for row in items}
    if len(result) != len(items) or not items:
        raise ValueError(f"expected nonempty set of unique {desc}")
    return result


def rate(value, name):
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError(f"{name}: not a proportion in [0, 1]: {value!r}")
    return value


def marker(style):
    shape, color, filled = STYLE[style]
    return dict(marker=shape, color=color, markeredgecolor=color,
                markerfacecolor=color if filled else "white", markersize=4.25,
                markeredgewidth=0.85, linestyle="none")


def visible_mark(ax, mark, slot, style):
    coords = {key: mark[key] for key in ("value", "lo", "hi")}
    meta = {key: mark.get(key, "") if key == "note" else mark[key] for key in META}
    planned, eligible, attempted, used, events = (meta[k] for k in META[:5])
    if (not all(type(i) is int for i in (planned, eligible, attempted, used))
            or not 0 <= used <= attempted <= eligible <= planned
            or (events is not None and (type(events) is not int or not 0 <= events <= used))):
        raise ValueError(f"{mark['id']}: inconsistent support")
    value, lo, hi = coords.values()
    observed = {**meta, "id": mark["id"], "x": slot, "y": None, "lo": None, "hi": None}
    if meta["display"] == "missing":
        if any(val is not None for val in (value, lo, hi)) or not meta["note"] or meta["uncertainty"] != "none":
            raise ValueError(f"{mark['id']}: missing mark requires note and no rate or bounds")
        # x is in axes coordinates; no numerical rate is implied by the glyph.
        art = ax.text(0.5, slot, "–", ha="center", va="center", color="#303030",
                      transform=ax.get_yaxis_transform())
        observed["x"] = art.get_position()[1]
        return observed
    if meta["display"] != "main":
        raise ValueError(f"{mark['id']}: unsupported disposition {meta['display']!r}")
    rate(value, mark["id"])
    if mark.get("interval_only") and (lo is None or value != lo):
        raise ValueError(f"{mark['id']}: interval-only ledger anchor must be an actual lower endpoint")
    if mark.get("identification") is not None:
        a, b = mark["identification"]
        if rate(a, mark["id"]) >= rate(b, mark["id"]) or meta["uncertainty"] != "ci" or not lo <= a <= b <= hi:
            raise ValueError(f"{mark['id']}: unidentified rate's bounds must lie in its uncertainty envelope")
        under, = ax.plot([a, b], [slot, slot], color="#737373", linewidth=3.2,
                         linestyle=(0, (1.5, 1.0)), zorder=2)
        observed["identification"] = under.get_xdata().tolist()
    if lo is not None or hi is not None:
        if (rate(lo, mark["id"]) > rate(hi, mark["id"])
                or meta["uncertainty"] == "none" or meta["method"] == "none"):
            raise ValueError(f"{mark['id']}: inconsistent bounds or interval method")
        bounds = meta["uncertainty"] == "bound"
        color = STYLE[style][1]
        line, = ax.plot([lo, hi], [slot, slot], color=color, linewidth=1.3 if bounds else 1.0,
                        linestyle="--" if bounds else "-", zorder=3)
        ax.plot([lo, hi], [slot, slot], marker="|", markersize=5, color=color,
                linestyle="none", zorder=3)
        observed["lo"], observed["hi"] = line.get_xdata().tolist()
    elif meta["uncertainty"] != "none" or meta["method"] != "none":
        raise ValueError(f"{mark['id']}: interval metadata without interval endpoints")
    if mark.get("interval_only"):
        observed["y"] = line.get_xdata().tolist()[0]
        observed["x"] = line.get_ydata().tolist()[0]
        observed["glyph"] = "interval only (ledger anchored at lower endpoint)"
    else:
        point, = ax.plot([value], [slot], **marker(style), zorder=4)
        observed["y"] = point.get_xdata().tolist()[0]
        observed["x"] = point.get_ydata().tolist()[0]
        observed["glyph"] = "point and interval" if lo is not None else "point"
    return observed


def render(spec, asset):
    rows = unique(spec["rows"], "row keys")
    panels = unique(spec["panels"], "panel keys")
    row_slots = {key: i for i, key in enumerate(rows)}
    styles = spec["series"]
    width = 72 * spec.get("width_in", 5.5)
    font = spec.get("font_pt", 9.5)
    row_pitch = spec.get("row_pitch_pt", 16)
    if row_pitch < font + 2:
        raise ValueError("row pitch is too small for the selected font")
    left, right, gap = spec.get("left_pt", 108), 9, 9
    panel_width = (width - left - right - gap * (len(panels) - 1)) / len(panels)
    if panel_width < 5.0 * font:
        raise ValueError("panels too narrow; split the view rather than shrink labels")
    legend = spec.get("legend", [])
    above = max(len(p["title"].splitlines()) for p in panels.values()) * font * 1.2 + 7
    below = 2.5 * font + (1.8 * font if legend else 0)
    inner = len(rows) * row_pitch
    height = above + inner + below
    axis_ledger = []
    artists_to_check = []
    with plt.rc_context({"font.size": font, "font.family": "DejaVu Sans", "pdf.fonttype": 42,
                         "figure.facecolor": "white", "savefig.bbox": None,
                         "axes.titlesize": font, "xtick.labelsize": font}):
        fig = plt.figure(figsize=(width / 72, height / 72))
        groups = [r.get("group") for r in rows.values()]
        separators = [i - 0.5 for i in range(1, len(groups)) if groups[i] != groups[i - 1]]
        for i, (key, panel) in enumerate(panels.items()):
            x = left + i * (panel_width + gap)
            ax = fig.add_axes([x / width, below / height, panel_width / width, inner / height])
            ax.set_gid(key)
            ax.set_ylim(len(rows) - 0.5, -0.5)
            lo, hi = panel.get("limits", [-0.06, 1.06])
            ax.set_xlim(lo, hi)  # clearance for endpoint marks
            ax.set_yticks([])
            ticks = panel.get("ticks", [0, 0.5, 1])
            ax.set_xticks(ticks, [f"{100*t:g}" for t in ticks])
            ax.set_title(panel["title"], linespacing=1.05, pad=4)
            ax.grid(axis="x", color="#dbdbdb", linewidth=0.5)
            ax.tick_params(axis="x", length=0, pad=3)
            for side, spine in ax.spines.items():
                spine.set_visible(side == "bottom")
                spine.set_linewidth(0.5)
                spine.set_color("#777777")
            for y in separators:
                ax.axhline(y, color="#a8a8a8", linewidth=0.55)
            if "guide" in panel:
                ax.axvline(rate(panel["guide"], key + " guide"), color="#575757",
                           linestyle=(0, (2.5, 2.5)), linewidth=0.8, zorder=1)
            observed = []
            rendered_keys = set()
            for mark in unique(panel["marks"], f"{key} mark keys").values():
                pair = (mark["row"], mark["series"])
                if pair in rendered_keys:
                    raise ValueError(f"{key}: multiple marks for {pair!r}")
                rendered_keys.add(pair)
                series = styles[mark["series"]]
                lane = series.get("lane", 0)
                if not -0.36 <= lane <= 0.36:
                    raise ValueError(f"{key}: lane {lane} crosses the row boundary")
                if any(not lo < mark[k] < hi for k in ("value", "lo", "hi") if mark[k] is not None):
                    raise ValueError(f"{key}/{mark['id']}: coordinates clipped by axis limits")
                observed.append(visible_mark(ax, mark, row_slots[mark["row"]] + lane, series["style"]))
            if panel.get("series") is not None:
                scheduled_keys = {(row, series) for row in rows for series in panel["series"]}
                if rendered_keys != scheduled_keys:
                    raise ValueError(f"{key}: missing or unexpected row/series {rendered_keys ^ scheduled_keys!r}")
            # Logical axes: x is row/lane, y is rate. The physical graphic is transposed.
            y0, y1 = sorted(ax.get_ylim())
            r0, r1 = ax.get_xlim()
            axis_ledger.append({"id": key, "axis": {
                "x": {"scale": "linear", "min": y0, "max": y1, "unit": "row slot"},
                "y": {"scale": "linear", "min": r0, "max": r1, "unit": "proportion"}},
                "marks": observed,
                "caption": [{k: a[k] for k in ("id", *META)} for a in observed]})
            artists_to_check.extend([ax.title, *ax.get_xticklabels()])

        row_pairs = []
        for n, row in enumerate(rows.values()):
            y = (below + (len(rows) - n - 0.5) * row_pitch) / height
            row_artist = fig.text(3 / width, y, row["label"], ha="left", va="center")
            support_artist = fig.text((left - 5) / width, y, row.get("support", ""), ha="right", va="center")
            row_pairs.append((row["id"], row_artist, support_artist))
            artists_to_check.extend([row_artist, support_artist])
        if spec.get("support_title"):
            support_head = fig.text((left - 5) / width, (below + inner + 4.5) / height,
                                    spec["support_title"], ha="right", va="bottom")
            artists_to_check.append(support_head)
        units = fig.text((left + (width - left - right) / 2) / width,
                         (below - 1.8 * font) / height, spec.get("xlabel", "Rate (%)"), ha="center", va="center")
        artists_to_check.append(units)
        if legend:
            handles = [Line2D([], [], label=styles[key]["label"], **marker(styles[key]["style"])) for key in legend]
            artists_to_check.append(fig.legend(handles=handles, ncol=len(handles), frameon=False,
                                               loc="lower center", bbox_to_anchor=(0.5, 0), borderaxespad=0.25,
                                               handletextpad=0.4, handlelength=1.05, columnspacing=1.05))
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        # Check artboard overflow and collisions between row labels and printed support.
        # These are source checks, not a substitute for placed PDF review.
        for artist in artists_to_check:
            if not artist.get_visible():
                continue
            box = artist.get_window_extent(renderer)
            if (box.x0 < -0.5 or box.y0 < -0.5 or box.x1 > fig.bbox.x1 + 0.5 or box.y1 > fig.bbox.y1 + 0.5):
                raise ValueError(f"artist extends past the artboard: {artist}")
        for row_id, label, support in row_pairs:
            label_end = label.get_window_extent(renderer).x1
            support_start = support.get_window_extent(renderer).x0
            if label_end + 3 > support_start:
                raise ValueError(f"{row_id}: label overlaps its support; shorten or rebalance the label column")
        for left_ax, right_ax in zip(fig.axes, fig.axes[1:]):
            left_box = left_ax.title.get_window_extent(renderer)
            right_box = right_ax.title.get_window_extent(renderer)
            if left_box.x1 + 2 > right_box.x0:
                raise ValueError(f"{left_ax.get_gid()}/{right_ax.get_gid()}: neighboring panel titles overlap")
        asset.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(asset, format="pdf", metadata={"CreationDate": None, "ModDate": None})
        plt.close(fig)
    return {"panels": axis_ledger, "width_in": width / 72,
            "height_in": height / 72, "font_pt": font, "physical_orientation": "transposed"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    parser.add_argument("asset", type=Path)
    parser.add_argument("audit", type=Path)
    args = parser.parse_args()
    ledger = render(json.loads(args.spec.read_text(encoding="utf-8")), args.asset)
    args.audit.parent.mkdir(parents=True, exist_ok=True)
    args.audit.write_text(json.dumps(ledger, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
