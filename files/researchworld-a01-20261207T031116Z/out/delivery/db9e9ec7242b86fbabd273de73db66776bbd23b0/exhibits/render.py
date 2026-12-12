#!/usr/bin/env python3
"""Render the primary exhibit assets from a validated, normalized audit snapshot."""

import argparse
import csv
import hashlib
import json
import platform
from pathlib import Path

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np

from contract import (BOARDS, CAPS, DIRECTIONS, LIMITED_CAPS, MECHANISM, PAIRED,
                      RULES, Snapshot, board_decision)


FIELDS = ("panel", "series", "point", "snapshot", "status", "estimate", "lower", "upper",
          "interval", "scope", "level", "n_independent", "n_eligible", "n_evaluated", "n_events")
ORANGE = "#f5d1b7"
BLUE = "#bfdee9"
INK = "#20252b"
MUTE = "#505860"
F1_COLORS = ("#ffffff", "#d6ebf2", "#a3d0df", "#67a8be", "#337891", "#13475d", "#e6e3df")
F1_CUTS = (0, .01, .05, .2, .5)
F1_LABELS = ("0", "(0, 1]", "(1, 5]", "(5, 20]", "(20, 50]", "(50, 100]")
F2_LABELS = ("Median only", "Mean only", "Both", "Neither", "Unresolved")


def json_to(path, doc):
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


class Ledger:
    """Assemble the checker's record at the point where the display consumes counts."""

    def __init__(self, snapshot):
        self.snapshot = snapshot
        self.panels = {}
        self.rows = []

    def panel(self, key, *, unit, population, high):
        if key in self.panels:
            raise ValueError(f"Repeated render panel: {key}")
        self.panels[key] = {"unit": unit, "population": population,
                            "independent_unit": "distinct submission IDs counted once per cell; not IID draws",
                            "y_min": 0, "y_max": high, "series": {}}

    def point(self, panel, series, raw, count, *, rate=False, contrast="none"):
        key = f"c-{raw['cap']}-k-{raw['k']}"
        n = raw["n"]
        kind, scope = ("bound", "deterministic") if rate else ("none", "none")
        spec = self.panels[panel]["series"].setdefault(series, {
            "quantity": "rate" if rate else "estimate", "contrast": contrast,
            "points": [], "support": "fixed submission census (eligible n), including unresolved results",
            "interval": kind, "scope": scope, "level": None,
            "method": "certified count; upper adds unresolved submissions" if rate else "none",
        })
        spec["points"].append(key)
        row = dict(panel=panel, series=series, point=key, snapshot=self.snapshot,
                   status="measured" if n else "no_support", n_independent=n, n_eligible=n, n_evaluated=n)
        if n:
            row.update(estimate=count / n if rate else count, interval=kind, scope=scope)
            if rate:
                row.update(n_events=count, lower=count / n, upper=(count + raw["unresolved"]) / n)
        self.rows.append(row)
        return row.get("estimate")

    def export(self, directory):
        with (directory / "points.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, FIELDS)
            w.writeheader()
            w.writerows(self.rows)
        json_to(directory / "panels.json", {"snapshot": self.snapshot, "panels": self.panels})


def figure(width, height):
    # Exact standalone width in PDF/PostScript points; never bbox_inches='tight'.
    return plt.figure(figsize=(width / 72, height / 72), facecolor="white")


def at(fig, x, y, s, **kwargs):
    w, h = fig.get_size_inches() * 72
    return fig.text(x / w, y / h, s, color=kwargs.pop("color", INK), **kwargs)


def box(fig, x, y, w, h):
    fw, fh = fig.get_size_inches() * 72
    return fig.add_axes((x / fw, y / fh, w / fw, h / fh))


def save(fig, target):
    # A clean rerun with the same Python/Matplotlib/fonts is byte-comparable.
    fig.savefig(target, format="pdf", metadata={"CreationDate": None, "ModDate": None,
                                                "Creator": "exhibits/render.py"})
    plt.close(fig)


def successive_runs(mask):
    start = None
    for i, active in enumerate([*mask, False]):
        if active and start is None:
            start = i
        if not active and start is not None:
            yield start, i
            start = None


def f1(snapshot, cohort, width, font, ledger, target):
    common = cohort == "common-three"
    row_stride = (10.2 if common else 11.2) * font
    space = 5.6 * font
    heat_h = 7.3 * font
    height = space + row_stride + heat_h + 2.45 * font
    fig = figure(width, height)
    left, right, gap = 4.9 * font, 0.8 * font, 1.25 * font
    w = (width - left - right - 2 * gap) / 3
    show_unresolved = False
    show_no_support = False
    for i, b in enumerate(BOARDS):
        y = space + (1 - i) * row_stride
        n = snapshot.full[b.key, cohort, "mean", 0, 0]["n"]
        board_n = f"; n = {n:,}"
        at(fig, left, y + heat_h + (1.75 if not i or not common else .7) * font,
           f"{b.label}  ·  {b.d} {b.units}{board_n}",
           weight="bold", va="center")
        at(fig, left - 4.05 * font, y + heat_h / 2, "Cap (pp)", rotation=90,
           ha="center", va="center")
        for j, rule in enumerate(RULES):
            x = left + j * (w + gap)
            ax = box(fig, x, y, w, heat_h)
            n = snapshot.full[b.key, cohort, rule, 0, 0]["n"]
            if not i or not common:
                baseline = snapshot.full[b.key, cohort, rule, 0, 0]["already_first"]
                title = rule.capitalize() if common else f"{rule.capitalize()}  ·  K=0: {baseline}"
                at(fig, x + w / 2, y + heat_h + .65 * font, title, ha="center", va="center")
            panel = f"F1/{cohort}/{b.key}/{rule}"
            ledger.panel(panel, unit="certified share (color scale, fraction)", high=1,
                         population=f"{b.label}; {cohort} reporting cohort, {rule}; n={n}")
            colors = np.empty((len(CAPS), b.d + 1), dtype=int)
            unresolved = []
            for ic, cap in enumerate(CAPS):
                mask = []
                for k in range(b.d + 1):
                    cell = snapshot.full[b.key, cohort, rule, cap, k]
                    value = ledger.point(panel, "certified_reach", cell, cell["reach"], rate=True)
                    colors[ic, k] = 6 if value is None else np.digitize(value, F1_CUTS, right=True)
                    mask.append(cell["unresolved"] > 0)
                unresolved.extend((ic, a, z) for a, z in successive_runs(mask))
            for ic, codes in enumerate(colors):
                for index, fill in enumerate(F1_COLORS):
                    for a, z in successive_runs(codes == index):
                        ax.add_patch(Rectangle((a - .5, ic - .5), z - a, 1,
                                               linewidth=0, facecolor=fill))
            for ic, a, z in unresolved:
                ax.add_patch(Rectangle((a - .5, ic - .5), z - a, 1, hatch="////", edgecolor="#402237",
                                       linewidth=0, facecolor="none"))
            show_unresolved |= bool(unresolved)
            show_no_support |= not n
            ax.set_xticks((0, 20, 40, b.d) if b.key == "helm" else (0, 2, 4, b.d))
            ax.set_yticks(range(len(CAPS)), [str(c) for c in CAPS] if j == 0 else [""] * len(CAPS))
            ax.tick_params(axis="both", which="both", pad=2, length=2, colors=INK)
            ax.tick_params(axis="y", length=2 if j == 0 else 0)
            ax.set_xlim(-.5, b.d + .5)
            ax.set_ylim(-.5, len(CAPS) - .5)
            for spine in ax.spines.values():
                spine.set_color(MUTE)
                spine.set_linewidth(.5)
    at(fig, (left + width - right) / 2, 3.9 * font, "Budget k (task scores)", ha="center", va="center")
    scale_title = ("Certified to reach sole first (% of eligible submissions)" if common else
                   "Certified to become sole first with a change (% of full roster)")
    at(fig, width / 2, 2.8 * font, scale_title, ha="center", va="center")
    sw = box(fig, left, 1.15 * font, width - right - left, 1.2 * font)
    sw.set(xlim=(0, 6), ylim=(0, 1))
    sw.axis("off")
    for j, (color, label) in enumerate(zip(F1_COLORS, F1_LABELS)):
        sw.add_patch(Rectangle((j + .04, .18), .24, .64, facecolor=color, edgecolor=MUTE, linewidth=.4))
        sw.text(j + .32, .5, label, va="center", color=INK)
    note = "Discrete tested caps"
    if show_unresolved:
        note += "; hatched = unresolved cases"
    if show_no_support:
        note += "; gray = no cohort"
    at(fig, width / 2, .55 * font, note, ha="center", va="center", color=MUTE)
    save(fig, target)


def f2(snapshot, width, font, ledger, target, extras=None):
    unknown_by_cap = {x["cap"] for x in snapshot.paired.values() if x["unresolved"]}
    row_heights = {c: (3.18 if c in unknown_by_cap else 2.48) * font for c in LIMITED_CAPS}
    table_h = sum(row_heights.values())
    y = (2.6 if extras else 1.35) * font
    table_top = y + table_h
    height = table_top + 5.1 * font
    fig = figure(width, height)
    left, right, gap = 4.8 * font, 0.55 * font, 1.05 * font
    w = (width - left - right - gap) / 2
    at(fig, width / 2, height - .7 * font,
       "Top: Median only  |  Mean only     Next: Both  |  Neither", ha="center", va="center")
    at(fig, 0.1 * font, table_top + .35 * font, "Cap (pp)", va="center")
    for i, b in enumerate(BOARDS):
        nk = len(b.limited_k)
        n = snapshot.unions[b.key,]["n"]
        x = left + i * (w + gap)
        at(fig, x + w / 2, table_top + 3.4 * font, b.label,
           weight="bold", va="center", ha="center")
        at(fig, x + w / 2, table_top + 2.25 * font, f"n = {n:,} paired submissions",
           va="center", ha="center")
        at(fig, x + w / 2, table_top + 1.2 * font, f"Breadth k ({b.units})", va="center", ha="center")
        # Column counts differ because the signed limited grid removes duplicate k values.
        ax = box(fig, x, y, w, table_h)
        ax.set(xlim=(0, nk), ylim=(0, table_h))
        ax.axis("off")
        panel = f"F2/{b.key}"
        ledger.panel(panel, unit="submission count (numeric annotation)", high=max(1, n),
                     population=f"{b.label}; common mean–median sole-first challengers; n={n}")
        for j, k in enumerate(b.limited_k):
            ax.text(j + .5, table_h + .27 * font, str(k), ha="center", va="center", color=INK, weight="bold")
        yc = table_h
        for cap, row_h in row_heights.items():
            yc -= row_h  # Display ascending dose top to bottom.
            if not i:
                ax.text(-.27, yc + .5 * row_h, str(cap), ha="right", va="center", color=INK)
            for j, k in enumerate(b.limited_k):
                raw = snapshot.paired[b.key, cap, k]
                h = (.33 if cap in unknown_by_cap else .44) * row_h
                for idx, state in enumerate(PAIRED):
                    value = ledger.point(panel, state, raw, raw[state], contrast=(
                        "median reachable and mean not reachable" if idx == 0 else
                        "mean reachable and median not reachable" if idx == 1 else "none"))
                    if idx == 4:
                        if value:
                            ax.text(j + .5, yc + .14 * row_h, f"? {value:,}", color=MUTE,
                                    ha="center", va="center")
                        continue
                    x0, y0 = j + .03 + (idx % 2) * .475, yc + .94 * row_h - h * (1 + idx // 2)
                    fill = (BLUE if idx == 0 else ORANGE if idx == 1 else "#edf0f2") if value else "white"
                    tile_h = h - .04 * font
                    ax.add_patch(Rectangle((x0, y0), .465, tile_h, facecolor=fill, edgecolor="#aab0b4",
                                           linewidth=.4))
                    ax.text(x0 + .465 / 2, y0 + tile_h / 2, "–" if value is None else f"{value:,}",
                            ha="center", va="center", color=INK if value else MUTE,
                            weight="bold" if idx < 2 and value else "normal")
                if cap == 10 and k == (b.d + 3) // 4:
                    ax.add_patch(Rectangle((j + .012, yc + .025 * row_h), .975, .955 * row_h,
                                           facecolor="none", edgecolor=INK, linewidth=1))
    note = "Boxed: 10 pp and quarter breadth"
    note += "; ? gives unresolved count" if unknown_by_cap else "; no unresolved cells"
    at(fig, width / 2, (1.7 if extras else .45) * font, note, ha="center", va="center", color=MUTE)
    if extras:
        oll = next(p for p in extras["pairs"] if (p["board"], p["scope"], p["pair"]) == ("oll", "pair", "median_mean"))
        full = next(m for m in oll["magnitudes"] if m["dose"] == 20)
        limited = snapshot.paired["oll", 20, 3]
        if oll["n"] != limited["n"]:
            raise ValueError("F2 wider-breadth contrast does not use the registered OLL cohort")
        key = "F2/oll/wider_breadth"
        ledger.panel(key, unit="submission count (numeric annotation)", high=max(1, oll["n"]),
                     population=f"Open LLM Leaderboard v2 mean–median challengers; n={oll['n']}")
        raw = dict(cap=20, k=6, n=oll["n"])
        median = ledger.point(key, "median_only", raw, full["plus_only"], contrast="median reach; no mean reach")
        mean = ledger.point(key, "mean_only", raw, full["minus_only"], contrast="mean reach; no median reach")
        at(fig, width / 2, .5 * font,
           f"OLL at 20 pp: median-only / mean-only shifts from {limited['median_only']} / {limited['mean_only']} (k=3)"
           f" to {median} / {mean} (k=6)", ha="center", va="center")
    save(fig, target)


def tabular(path, columns, headers, rows, snapshot, *, pad=4):
    tab = [f"% Generated by exhibits/render.py; snapshot {snapshot}",
           r"\begingroup", rf"\setlength{{\tabcolsep}}{{{pad:g}pt}}",
           rf"\begin{{tabular}}{{@{{}}{columns}@{{}}}}", r"\toprule",
           " & ".join(headers) + r" \\", r"\midrule"]
    for row in rows:
        if row is None:
            tab.append(r"\midrule")
        else:
            if len(row) != len(headers):
                raise ValueError(f"{path}: wrong column count for {row}")
            tab.append(" & ".join(str(x) for x in row) + r" \\")
    tab.extend((r"\bottomrule", r"\end{tabular}", r"\endgroup"))
    path.write_text("\n".join(tab) + "\n", encoding="utf-8")


def stack(*lines):
    # Group each line: a leading bracket (e.g. [IQR]) after \\ is text,
    # not the optional vertical spacing argument to the LaTeX line break.
    return r"\shortstack{" + r" \\ ".join("{" + line + "}" for line in lines) + "}"


def count_range(bounds):
    lo, hi = bounds
    return f"{lo:,}" if lo == hi else f"{lo:,}--{hi:,}"


def t1(snapshot, out):
    rows = []
    for b in BOARDS:
        row = snapshot.unions[b.key,]
        decision, threshold = board_decision(row)
        n = row["n"]
        rows.append([b.short, f"{n:,}", f"{threshold:,}" if n else "--",
                     f"{100 / n:.3g}\\%" if n else "--",
                     *(count_range(row[s]) if n else "--" for s in (*DIRECTIONS, "both_directions")),
                     decision])
    tabular(out, "lrrrrrrl", ("Board", "$n$", stack("5\\%", "need"), stack("One ID", "(share)"),
                               stack("Median-only", "ever"), stack("Mean-only", "ever"), stack("Both", "dirs."),
                               stack("Both meet", "5\\%?")), rows, snapshot.name)


def t2(snapshot, out):
    rows = []
    for i, b in enumerate(BOARDS):
        if i:
            rows.append(None)
        for direction, title in zip(DIRECTIONS, F2_LABELS):
            vals = [snapshot.mechanism[b.key, direction, state] for state in MECHANISM]
            total = sum(v["cells"] for v in vals)
            rows.append([b.short if direction == DIRECTIONS[0] else "", title, f"{total:,}",
                         *(stack(f"{v['cells']:,}", f"({v['ids']:,})") for v in vals)])
    tabular(out, "llrrrrrr", ("Board", "Direction", stack("Total", "cells"), stack("Gain", "separates"),
                               stack("Gap", "separates"), stack("Both", "pass"), stack("Both", "fail"),
                               "Unresolved"), rows, snapshot.name)


def t_full_breadth(snapshot, cohort, out):
    # Values are exhaustive by rule and cap at k=d; print no implicit successes.
    rows = []
    for i, b in enumerate(BOARDS):
        if i:
            rows.append(None)
        for j, c in enumerate(CAPS):
            values = [snapshot.full[b.key, cohort, r, c, b.d] for r in RULES]
            fields = ("reach", "fail", "unresolved")
            if cohort == "all-eligible":
                fields = ("already_first", *fields)
            rows.append([f"{b.short} ({b.d})" if j == 0 else "", c,
                         *(" / ".join(f"{v[s]:,}" for s in fields) if v["n"] else "--" for v in values)])
    tabular(out, "lrrrr", (stack("Board", "($d$)"), "Cap (pp)", "Mean", "Median", "Borda"),
            rows, snapshot.name)


def tex_escape(value):
    chars = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#",
             "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
    return "".join(chars.get(c, c) for c in value)


def iq(m):
    q = m["q25_median_q75_linear"]
    if q is None:
        return "--"
    q25, med, q75 = (f"{v:+g}" if v else "0" for v in q)
    return f"${med}\\ [{q25}, {q75}]$"


PAIR_NAMES = {"median_mean": "Median--mean", "borda_mean": "Borda--mean", "borda_median": "Borda--median"}
SCOPE_NAMES = {"pair": "Pair", "joint_three_rule": "Common 3", "native_mean_top_decile": "Top decile"}


def magnitude_rows(pairs, *, summary):
    rows = []
    for p in pairs:
        require_exact = any(m["unresolved"] for m in p["magnitudes"])
        if require_exact:
            raise ValueError("Primary magnitude table expects exact minima; report unresolved separately")
        board = next(b.short for b in BOARDS if b.key == p["board"])
        for m in p["magnitudes"]:
            if summary and m["dose"] not in (10, 20):
                continue
            only_counts = [f"{m[k]:,}" for k in ("plus_only", "minus_only", "both", "neither")]
            signs = "/".join(f"{m[s]:,}" for s in ("negative", "zero", "positive"))
            rows.append([board, m["dose"], *only_counts, *([] if summary else [signs]), iq(m)])
    return rows


def extra_assets(extras, root, snap):
    targets = ["main/paired_magnitude.tex", "supplement/paired_magnitude.tex", "supplement/pair_cohorts.tex",
               "supplement/comparator_magnitude.tex", "supplement/provenance.tex", "supplement/baseline_leaders.tex",
               "supplement/worked_brackets.tex"]
    files = {k: root / k for k in targets}
    for file in files.values():
        file.parent.mkdir(parents=True, exist_ok=True)
    primary_pairs = [p for p in extras["pairs"] if p["pair"] == "median_mean" and p["scope"] == "pair"]
    magnitude_headers = ("Board", "Cap (pp)", stack("Median", "only"), stack("Mean", "only"), "Both", "Neither")
    tabular(files[targets[0]], "lrrrrrl", (*magnitude_headers, stack(r"Median $\Delta K$", "[IQR]")),
            magnitude_rows(primary_pairs, summary=True), snap)
    tabular(files[targets[1]], "lrrrrrll", (*magnitude_headers, r"$-/0/+\,$", stack(r"Median $\Delta K$", "[IQR]")),
            magnitude_rows(primary_pairs, summary=False), snap)

    unions, companions = [], []
    for b in BOARDS:
        if unions:
            unions.append(None)
            companions.append(None)
        for p in [p for p in extras["pairs"] if p["board"] == b.key]:
            pair, scope = PAIR_NAMES[p["pair"]], SCOPE_NAMES[p["scope"]]
            bounds = p["target_union"]
            unions.append([b.short, pair, scope, f"{p['n']:,}",
                           *(f"{bounds[k]:,}" for k in ("d_plus", "d_minus", "d_both"))])
            m = next(m for m in p["magnitudes"] if m["dose"] == 20)
            companions.append([b.short, pair, scope, *(f"{m[k]:,}" for k in ("plus_only", "minus_only", "both", "neither")), iq(m)])
    tabular(files[targets[2]], "lllrrrr", ("Board", "Rule pair", "Cohort", "$n$", "First ever", "Second ever", "Both dirs."),
            unions, snap)
    tabular(files[targets[3]], "lllrrrrl", ("Board", "Rule pair", "Cohort", stack("First", "only"), stack("Second", "only"),
                                          "Both", "Neither", stack(r"Median $\Delta K$", "[IQR]")), companions, snap)

    prov, leaders, brackets = [], [], []
    for b in BOARDS:
        p = extras["provenance"][b.key]
        prov.append([b.short, p["source_date"], *(f"{p[k]:,}" for k in ("source_rows", "complete")),
                     len(p["roster_exclusions"]), *(f"{p[k]:,}" for k in ("n", "common", "card"))])
        for r, winners in p["winners"].items():
            # Separate tied names rather than joining them in a tightly fixed line.
            for j, w in enumerate(winners):
                leaders.append([b.short, r.capitalize() if not j else "(tie)", tex_escape(w["fullname"] or w["target"])])
        for w in [w for w in extras["worked"] if w["board"] == b.key]:
            fail = "--" if w["last_fail"] is None else w["last_fail"]
            passed = "No pass" if w["first_pass"] is None else w["first_pass"]
            brackets.append([b.short, w["rule"].capitalize(), w["anchor"],
                             w["need"] if w["need"] is not None else "Unattainable", fail, passed])
    tabular(files[targets[4]], "llrrrrrr", ("Board", "Source date", "Source", "Complete", "Excluded", "Eligible",
                                           stack("Common", "3 rules"), stack("Common", "mean/med.")), prov, snap)
    tabular(files[targets[5]], "lll", ("Board", "Rule", "Initial rank-one submission"), leaders, snap)
    tabular(files[targets[6]], "llrrrr", ("Board", "Rule", "Anchor $k$", stack("Min. $k$", "at 10 pp"),
                                         stack("Last fail", "(pp)"), stack("First pass", "(pp)")), brackets, snap)
    return files


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("snapshot", type=Path)
    p.add_argument("assets", type=Path)
    p.add_argument("audit", type=Path)
    p.add_argument("--width-pt", type=float, required=True, help="physical target width in 1/72-inch points")
    p.add_argument("--font-pt", type=float, required=True, help="unscaled PDF text size in 1/72-inch points")
    args = p.parse_args()
    if not np.isfinite((args.width_pt, args.font_pt)).all() or not 8 <= args.font_pt <= args.width_pt / 37:
        p.error("geometry too narrow for the selected font; use a full-width layout")
    intake = json.loads(args.snapshot.read_text(encoding="utf-8"))
    snap = Snapshot.load(intake)
    for path in (args.assets, args.audit):
        path.mkdir(parents=True, exist_ok=True)
    mpl.rcParams.update({"font.family": "DejaVu Sans", "font.size": args.font_pt, "text.color": INK,
                         "pdf.fonttype": 42, "pdf.use14corefonts": False, "hatch.linewidth": .4,
                         "axes.unicode_minus": True, "savefig.bbox": None})
    ledger = Ledger(snap.name)
    assets = {k: args.assets / k for k in (
        "main/frontiers.pdf", "main/paired_cells.pdf", "main/paired_summary.tex", "main/crossed_gaps.tex",
        "supplement/all_eligible_grid.pdf", "supplement/full_breadth.tex",
        "supplement/all_eligible_full_breadth.tex",
    )}
    for path in assets.values():
        path.parent.mkdir(parents=True, exist_ok=True)
    f1(snap, "common-three", args.width_pt, args.font_pt, ledger, assets["main/frontiers.pdf"])
    f1(snap, "all-eligible", args.width_pt, args.font_pt, ledger, assets["supplement/all_eligible_grid.pdf"])
    f2(snap, args.width_pt, args.font_pt, ledger, assets["main/paired_cells.pdf"], intake.get("extras"))
    t1(snap, assets["main/paired_summary.tex"])
    t2(snap, assets["main/crossed_gaps.tex"])
    t_full_breadth(snap, "common-three", assets["supplement/full_breadth.tex"])
    t_full_breadth(snap, "all-eligible", assets["supplement/all_eligible_full_breadth.tex"])
    if "extras" in intake:
        assets.update(extra_assets(intake["extras"], args.assets, snap.name))
    ledger.export(args.audit)
    json_to(args.audit / "caption-facts.json", {
        "snapshot": snap.name,
        "full_breadth": [snap.full[b.key, cohort, r, cap, b.d] for b in BOARDS
                         for cohort in ("common-three", "all-eligible") for r in RULES for cap in CAPS],
        "paired_cells": list(snap.paired.values()),
        "paired_anchor_c10_kceilquarter": [snap.paired[b.key, 10, (b.d + 3) // 4] for b in BOARDS],
        "direction_unions": [{**r, "verdict": board_decision(r)[0], "need": board_decision(r)[1]}
                             for r in snap.unions.values()],
        "crossed_gaps": list(snap.mechanism.values()),
        "primary_companions": intake.get("extras"),
    })
    json_to(args.audit / "display-receipt.json", {
        "snapshot": snap.name, "normalized_input_sha256": digest(args.snapshot),
        "python": platform.python_version(), "matplotlib": mpl.__version__, "numpy": np.__version__,
        "width_pdf_pt": args.width_pt, "label_pdf_pt": args.font_pt,
        "assets_sha256": {k: digest(v) for k, v in assets.items()},
        "ledgers_sha256": {k: digest(args.audit / k)
                           for k in ("points.csv", "panels.json", "caption-facts.json")},
    })


if __name__ == "__main__":
    main()
