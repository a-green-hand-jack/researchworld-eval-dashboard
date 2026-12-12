#!/usr/bin/env python3
"""Render the paired diagnostic cells: rare coverage and a boundary-only intervention."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from choice import COUNTS, axis_info, draw_mark, numeric, plt, pp
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator

COVER = "D10-P03-N399-FAR"
BLIND = "D10-P03-N099-FAR"
LEVELS = {COVER: (("C_I", "C_B", "C_marginal"), ("P", "F20", "S")),
          BLIND: (("V_I", "V_B"), ("P", "S", "B"))}
EFFECTS = {(COVER, "S-P", "C_B"), (BLIND, "B-P", "V_B")}
STYLE = {"P": ("s", "#913900", "P"), "S": ("o", "#005c91", "S"),
         "F20": ("^", "#1b653b", "F20"), "B": ("D", "#393939", "B (diagnostic)"),
         "S-P": ("o", "#005c91", "S − P"), "B-P": ("D", "#393939", "B − P")}


def validate_rows(rows, keys, paired):
    result = {}
    for row in rows:
        key = tuple(row[k] for k in ("cell", "contrast", "metric"))
        if key not in keys or key in result:
            raise ValueError(f"Missing or duplicate registered key {key}")
        counts = [row[k] for k in COUNTS]
        if any(type(v) is not int or v < 0 for v in counts) or counts != sorted(counts, reverse=True):
            raise ValueError(f"Invalid block support {key}: {counts}")
        v = row["estimate"]
        if v is not None and not (numeric(v) and (-1 if paired else 0) <= v <= 1 and counts[-1] > 0):
            raise ValueError(f"Invalid rate or contrast {key}")
        lo, hi = row["lo"], row["hi"]
        kind = row["uncertainty"]
        if paired and row["family"] != "cover-blind-2":
            raise ValueError(f"Wrong paired interval family {key}")
        if kind == "none":
            if lo is not None or hi is not None or row["method"] != "none":
                raise ValueError(f"Uncertainty and endpoints/method disagree {key}")
        elif not (paired and kind in {"ci", "bound"} and v is not None and numeric(lo) and numeric(hi)
                  and lo < hi and row["method"].strip() not in ("", "none")):
            raise ValueError(f"Invalid, unregistered or degenerate interval {key}")
        if (v is None or counts[-1] != counts[0] or (paired and kind == "none")) and not row.get("note"):
            raise ValueError(f"Reduced, missing or unavailable support needs a note {key}")
        if not row.get("locator"):
            raise ValueError(f"Missing result locator {key}")
        result[key] = row
    if result.keys() != keys:
        raise ValueError(f"Missing registered rows: {sorted(keys - result.keys())}")
    return result


def read_input(doc, fixture):
    src = doc["source"]
    if not src.get("revision") or not src.get("locator"):
        raise ValueError("Missing result revision or locator")
    if src["stage"] != "production" and not (fixture and src["stage"] == "fixture"):
        raise ValueError("Only production results are eligible (use --fixture for a unit test)")
    levels = validate_rows(doc["levels"], {(c, a, m) for c, (ms, arms) in LEVELS.items()
                                          for a in arms for m in ms}, False)
    effects = validate_rows(doc["contrasts"], EFFECTS, True)
    identity = doc["interior_identity"]
    if identity["cell"] != BLIND or not identity.get("locator"):
        raise ValueError("Missing source for the boundary-only identity")
    for typ in ("outcome", "probe"):
        checked, mismatches = identity[f"{typ}_checked"], identity[f"{typ}_mismatches"]
        if not (type(checked) is int and checked > 0 and type(mismatches) is int and mismatches == 0):
            raise ValueError(f"Unverified exact interior {typ} membership agreement")
    return levels, effects, identity


def panel(ax, id_, marks, yunit="percentage points"):
    return dict(id=id_, axis=axis_info(ax, yunit), marks=marks,
                caption=[{k: v for k, v in m.items() if k not in ("x", "y", "lo", "hi")} for m in marks])


def render(doc, out, width, fontsize, fixture):
    levels, effects, identity = read_input(doc, fixture)
    empirical = doc.get("empirical_gain")
    if empirical is None and not fixture:
        raise ValueError("Missing paired empirical record for the near-ceiling diagnostic")
    if empirical is not None and not (0 <= empirical["at_least_99pp"] <= empirical["used"]
                                      == effects[BLIND, "B-P", "V_B"]["used"]):
        raise ValueError("Empirical diagnostic and paired interval use different block counts")
    out.mkdir(parents=True, exist_ok=True)
    options = {"font.family": "DejaVu Sans", "font.size": fontsize, "pdf.fonttype": 42,
               "axes.spines.top": False, "axes.spines.right": False}
    panels = []
    with plt.rc_context(options):
        fig, axs = plt.subplots(2, 2, figsize=(width, 3.86),
                                gridspec_kw={"left": .145, "right": .98, "top": .90,
                                             "bottom": .245, "wspace": .40, "hspace": .50})
        for col, (c, title, labels, ylabel) in enumerate([
            (COVER, "(a) Rare-face coverage", ("Interior", "Boundary", "Marginal"), "Coverage (%)"),
            (BLIND, "(b) Boundary-only change", ("Ambient", "Boundary"), "Size (%)"),
        ]):
            ax = axs[0, col]
            ax.set_title(title, loc="left", fontweight="bold", fontsize=fontsize)
            ax.set_ylabel(ylabel)
            ax.set_xlim(-.53, len(labels) - .47)
            ax.set_ylim(-4, 104)
            ax.set_yticks([0, 25, 50, 75, 100])
            ax.set_xticks(range(len(labels)), labels)
            if c == COVER:
                ax.axhline(90, color="#707070", lw=.9, ls=":", zorder=1)
            metrics, arms = LEVELS[c]
            marks = [draw_mark(ax, x + dx, levels[c, a, m], STYLE)
                     for x, m in enumerate(metrics) for dx, a in zip((-.19, 0, .19), arms)]
            panels.append(panel(ax, f"{c}/levels", marks, "percent"))
        span = [abs(pp(r[k])) for r in effects.values() for k in ("estimate", "lo", "hi") if r[k] is not None]
        extent = max([12.5, *(v * 1.12 for v in span)])
        for col, (c, legend, xlabels, reference, key) in enumerate([
            (COVER, "Coverage change (pp)", ("Boundary",), 5, (COVER, "S-P", "C_B")),
            (BLIND, "Size change (pp)", ("Ambient\n(exact)", "Boundary"), 10, (BLIND, "B-P", "V_B")),
        ]):
            ax = axs[1, col]
            ax.set_ylabel(legend)
            ax.set_xlim(-.53, len(xlabels) - .47)
            ax.set_ylim(-extent, extent)
            ax.yaxis.set_major_locator(MaxNLocator(nbins=5, symmetric=True))
            ax.set_xticks(range(len(xlabels)), xlabels)
            ax.axhline(0, color="#525252", lw=.8)
            ax.axhline(reference, color="#707070", lw=.9, ls=":")
            marks = [draw_mark(ax, col, effects[key], STYLE)]
            if c == BLIND:
                # The plotted zero follows from the analytic null-face identity, not a CI.
                # Exact agreement on the recorded memberships is separately audited above.
                analytic = dict(estimate=0, lo=None, hi=None, uncertainty="none", method="none",
                                **dict.fromkeys(COUNTS, 0), family="identity", cell=c, metric="V_I",
                                layer="analytic", contrast="B-P", locator=identity["locator"],
                                note="exact agreement on the relative interior; sample checks in identity ledger")
                marks.insert(0, draw_mark(ax, 0, analytic, STYLE))
                if empirical is not None:
                    ax.text(.99, .73, f'{empirical["at_least_99pp"]}/{empirical["used"]} changes\n≥ 99 pp',
                            ha="right", va="center", transform=ax.transAxes, fontsize=fontsize)
            panels.append(panel(ax, f"{c}/paired", marks))
        handles = [Line2D([], [], ls="none", marker=STYLE[a][0], color=STYLE[a][1], mfc="white",
                          ms=4.4, label=STYLE[a][2]) for a in ("P", "F20", "S", "B")]
        if any(r["uncertainty"] == "bound" for r in effects.values()):
            handles.append(Line2D([], [], ls="--", color="#525252", label="Bound"))
        if any(r["estimate"] is None for r in [*levels.values(), *effects.values()]):
            handles.append(Line2D([], [], marker="x", color="#525252", ls="none", label="No estimate"))
        fig.legend(handles=handles, ncols=4 if len(handles) == 4 else 3,
                   loc="lower center", bbox_to_anchor=(.5, .012),
                   frameon=False, columnspacing=.9, fontsize=fontsize)
        if fixture:
            fig.text(.99, .99, "TEST FIXTURE", ha="right", va="top")
        fig.savefig(out / "protection-and-blindness.pdf", metadata={"CreationDate": None, "ModDate": None})
        plt.close(fig)
    return dict(source=doc["source"], native_width_in=width, native_minimum_type_pt=fontsize,
                interior_identity=identity, empirical_gain=empirical, panels=panels)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--width", type=float, default=5.5)
    parser.add_argument("--fontsize", type=float, default=9.2)
    parser.add_argument("--fixture", action="store_true")
    args = parser.parse_args()
    if args.width <= 0 or args.fontsize <= 0:
        parser.error("positive width and type size required")
    raw = args.input.read_bytes()
    ledger = render(json.loads(raw), args.output, args.width, args.fontsize, args.fixture)
    ledger["input_sha256"] = hashlib.sha256(raw).hexdigest()
    (args.output / "diagnostic-panels-observed.json").write_text(json.dumps(ledger, indent=2) + "\n")


if __name__ == "__main__":
    main()
