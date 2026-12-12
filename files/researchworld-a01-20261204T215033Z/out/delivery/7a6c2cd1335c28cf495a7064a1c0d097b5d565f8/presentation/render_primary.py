#!/usr/bin/env python3
"""Render primary matched-cohort evidence from normalized certified case records."""

import argparse
import hashlib
import json
from itertools import combinations
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt

from evidence import PAIR_FIELDS, RULES, Board, Case, Primary

MAIN_CAPS = (2, 5, 10)
STYLE = {
    "mean": dict(color="#0072B2", linestyle="-", linewidth=2.15,
                 marker="o", markersize=5.5, markerfacecolor="none"),
    "median": dict(color="#B64800", linestyle=(0, (4, 2.5)), linewidth=1.6,
                   marker="s", markersize=3.8, markerfacecolor="none"),
    "borda": dict(color="#007A5A", linestyle=(0, (1, 1.8)), linewidth=1.35,
                  marker="D", markersize=2.1),
}


def load_primary(path):
    packet = json.loads(path.read_text(encoding="utf-8"))
    if packet.get("design") != "additive_display_full_roster_strict_first_matched":
        raise ValueError("wrong scenario: expected additive caps, display scores, full roster and strict first")
    return Primary((Board(**b) for b in packet["boards"]), packet["caps"],
                   (Case(**c) for c in packet["cases"]))


def budget_ticks(m):
    if m <= 6:
        return list(range(m + 1))
    step = 10 if m >= 30 else 1
    return [0, step * round(m / (3*step)), step * round(2*m / (3*step)), m]


def draw_reach(data, caps, path, *, width_tex_pt, min_type_tex_pt):
    """Draw a vector PDF at the final TeX width (72.27 TeX pt per inch)."""
    caps = tuple(caps)
    if not 1 <= len(caps) <= 3 or not set(caps) <= set(data.caps):
        raise ValueError(f"need one to three available caps, got {caps}")
    unknown = [(b.key, cap, rule) for b in data.boards for cap in caps for rule in RULES
               if data.curve(b, cap, rule)[1]]
    if unknown:
        raise ValueError(f"reachability asset requires fully resolved plotted cases: {unknown}")
    width = width_tex_pt / 72.27
    font = min_type_tex_pt * (72.0 / 72.27) + 0.25  # leave a margin for PDF placement rounding
    height = 0.50 + 1.45 * len(data.boards)
    left, right, gap = 0.58, 0.16, 0.22
    panel = (width - left - right - gap * (len(caps) - 1)) / len(caps)
    if panel * 72 < font * 8:
        raise ValueError("panels too narrow at the requested venue type size")
    with plt.rc_context({"font.family": "DejaVu Sans", "font.size": font,
                         "pdf.fonttype": 42, "pdf.use14corefonts": False,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.linewidth": 0.65, "axes.titlesize": font,
                         "xtick.labelsize": font, "ytick.labelsize": font,
                         "xtick.major.size": 2.2, "ytick.major.size": 2.2,
                         "xtick.major.pad": 2.2, "ytick.major.pad": 2.2}):
        fig = plt.figure(figsize=(width, height), layout=None)
        handles = {}
        bottom, panel_height = 0.42, 1.03
        middle = bottom + (panel_height + 1.45 * (len(data.boards) - 1)) / 2
        fig.text(0.105 / width, middle / height, "Sole first reachable (%)",
                 rotation=90, va="center", ha="center")
        for i, b in enumerate(data.boards):
            y = bottom + 1.45 * (len(data.boards) - i - 1)
            n = len(b.matched)
            fig.text((left + (width-left-right)/2) / width, (y-0.33) / height,
                     f"{b.title} (n = {n}): budget in {b.budget_unit}",
                     ha="center", va="center")
            for j, cap in enumerate(caps):
                x = left + j * (panel + gap)
                ax = fig.add_axes((x / width, y / height, panel / width, panel_height / height))
                if i == 0:
                    ax.set_title(f"{cap} score points", pad=4)
                ax.set_axisbelow(True)
                ax.grid(axis="y", color="#D7D7D7", linewidth=0.55)
                ax.set(xlim=(-0.032*b.tasks, 1.041*b.tasks), ylim=(-4.5, 105),
                       xticks=budget_ticks(b.tasks), yticks=[0, 50, 100])
                if j:
                    ax.tick_params(axis="y", labelleft=False, left=False)
                for rule in RULES:
                    counts, _ = data.curve(b, cap, rule)
                    (line,) = ax.step(range(b.tasks + 1), [100 * c / n for c in counts],
                                      where="post", label=rule.title(), markevery=[-1], **STYLE[rule])
                    handles[rule] = line
        fig.legend(handles=[handles[r] for r in RULES], loc="upper center", ncols=3,
                   frameon=False, borderaxespad=0.3, columnspacing=1.65)
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        box = fig.bbox
        for text in fig.findobj(matplotlib.text.Text):
            if not text.get_visible() or not text.get_text():
                continue
            bbox = text.get_window_extent(renderer)
            if bbox.x0 < box.x0 or bbox.x1 > box.x1 or bbox.y0 < box.y0 or bbox.y1 > box.y1:
                raise ValueError(f"label {text.get_text()!r} spills outside {path.name}")
        fig.savefig(path, metadata={"CreationDate": None, "ModDate": None,
                                    "Title": "Strict-first reachability by task budget"})
        plt.close(fig)


def escape_tex(text):
    special = dict(zip("\\&%$#_{}~^", [r"\textbackslash{}", r"\&", r"\%", r"\$", r"\#", r"\_",
                                      r"\{", r"\}", r"\textasciitilde{}", r"\textasciicircum{}"]))
    return "".join(special.get(char, char) for char in text)


def pair_tabular(data, caps, pair, *, board=None):
    """Booktabs fragment. Group labels denote feasibility at all available tasks."""
    a, c = pair
    cols = ["Cap", f"{a.title()} fewer", "Equal", f"{c.title()} fewer", f"{a.title()} only",
            f"{c.title()} only", "Neither"]
    boards = data.boards if board is None else (board,)
    show_unknown = any(data.pair(b, cap, a, c)["unresolved"] for b in boards for cap in caps)
    fields = PAIR_FIELDS if show_unknown else PAIR_FIELDS[:-1]
    if show_unknown:
        cols.append("Unresolved")
    out = [r"\begin{tabular}{@{}r" + "r" * len(fields) + "@{}}", r"\toprule",
           r" & \multicolumn{3}{c}{Both reachable} & \multicolumn{2}{c}{Only one reachable} & "
           + (" & " if show_unknown else "") + r"\\",
           r"\cmidrule(lr){2-4}\cmidrule(lr){5-6}", " & ".join(cols) + r" \\", r"\midrule"]
    for i, b in enumerate(boards):
        if i:
            out.append(r"\midrule")
        out.append(r"\multicolumn{" + str(len(cols)) + r"}{@{}l}{\textbf{" + escape_tex(b.title)
                   + f"}} ($n={len(b.matched)}$)" + r"} \\")
        for cap in caps:
            counts = data.pair(b, cap, a, c)
            out.append(" & ".join([str(cap)] + [str(counts[f]) for f in fields]) + r" \\")
    return "\n".join(out + [r"\bottomrule", r"\end{tabular}", ""])


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("packet", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--width-tex-pt", type=float, required=True)
    p.add_argument("--min-type-tex-pt", type=float, required=True)
    args = p.parse_args()
    data = load_primary(args.packet)
    if not set(MAIN_CAPS) <= set(data.caps):
        raise ValueError("missing main cap anchors")
    args.out.mkdir(parents=True, exist_ok=True)
    generated = []

    def destination(name):
        path = args.out / name
        generated.append(path)
        return path

    def draw(name, caps):
        draw_reach(data, caps, destination(name), width_tex_pt=args.width_tex_pt,
                   min_type_tex_pt=args.min_type_tex_pt)

    draw("reachability.pdf", MAIN_CAPS)
    for start in range(0, len(data.caps), 3):
        caps = data.caps[start:start+3]
        if caps != MAIN_CAPS:
            draw("reachability-caps-" + "-".join(map(str, caps)) + ".pdf", caps)
    destination("paired-main.tex").write_text(pair_tabular(data, MAIN_CAPS, ("mean", "median")),
                                             encoding="utf-8")
    for b in data.boards:
        if not b.key.replace("-", "").isalnum():
            raise ValueError(f"unsafe key for output naming: {b.key}")
        for a, c in combinations(RULES, 2):
            destination(f"paired-{b.key}-{a}-{c}.tex").write_text(
                pair_tabular(data, data.caps, (a, c), board=b), encoding="utf-8")
    destination("primary-counts.json").write_text(json.dumps(list(data.source_counts()), indent=2) + "\n",
                                                  encoding="utf-8")
    manifest = dict(input=dict(name=args.packet.name, sha256=sha256(args.packet)),
                    outputs={path.name: sha256(path) for path in generated},
                    width_tex_pt=args.width_tex_pt, min_type_tex_pt=args.min_type_tex_pt,
                    matplotlib=matplotlib.__version__)
    (args.out / "primary-render.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
