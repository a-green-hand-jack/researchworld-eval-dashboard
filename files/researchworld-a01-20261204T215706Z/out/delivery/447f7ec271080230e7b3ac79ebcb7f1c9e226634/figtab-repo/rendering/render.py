"""Generate paper-ready evidence displays from pinned analysis result files."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

from evidence_tables import (borda_bounds, perturbation, populations, reversal_modes, scope,
                             strata, targeting, witness_cases)
from paired_table import paired_table
from panels import STROKES, draw_reachability
from reversal_panels import plot_reversal_counts, reversal_handles
from study import BOARDS, MAIN_CAPS, Board, Results
from vector import ICML_FULL_WIDTH, TARGET_MIN_FONT_BP, icml_style, save_vector, tex_font_size
from witnesses import plot_witness


def draw_reversals(boards: list[Board], output: Path) -> None:
    mfont = TARGET_MIN_FONT_BP
    with plt.rc_context(icml_style(mfont)):
        fig = plt.figure(figsize=(ICML_FULL_WIDTH, 3.95), layout="constrained")
        try:
            fig.get_layout_engine().set(w_pad=0.055, h_pad=0.039)
            sections = fig.subfigures(2, 1, height_ratios=[1, 1.20], hspace=0.045)
            top, bottom = [section.subplots(1, 2) for section in sections]
            unresolved = False
            for ax, detail, board in zip(top, bottom, boards, strict=True):
                unresolved |= plot_reversal_counts(ax, board.comparison(), min_font_bp=mfont)
                plot_witness(detail, board, mfont)
            sections[0].supxlabel("Share of entrants reversing; cap ranges at left (points)",
                                   fontsize=tex_font_size(mfont + 1))
            keys = reversal_handles(unresolved)
            keys += [Line2D([], [], linewidth=STROKES[rule][3], color=STROKES[rule][0],
                            linestyle=STROKES[rule][1], label=rule.capitalize())
                     for rule in ("mean", "median")]
            fig.legend(handles=keys, loc="outside upper center", ncol=len(keys), frameon=False)
            save_vector(fig, output, "Same-entrant mean–median reversals")
        finally:
            plt.close(fig)


def digest(path: Path) -> str:
    with path.open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest()


def generate(results: Results, out: Path, *, main_only: bool) -> None:
    boards = [Board(results, b) for b in BOARDS]
    outputs = []

    def table(name: str, fragment: str):
        path = out / "tables" / f"{name}.tex"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(fragment, encoding="utf-8")
        outputs.append(path)

    def curves(name: str, caps: tuple[int, ...], group: str = "matched"):
        path = out / "figures" / f"{name}.pdf"
        titles = ["To ceiling" if d == 100 else "1 point" if d == 1 else f"{d} points"
                  for d in caps]
        population = {"matched": "Competitive entrants", "all": "All entrants"}[group]
        draw_reachability([b.row(caps, group) for b in boards], titles, path,
                          width_in=ICML_FULL_WIDTH, min_font_pt=TARGET_MIN_FONT_BP,
                          population=population)
        outputs.append(path)

    def pair(name: str, caps: tuple[int, ...]):
        table(name, paired_table([b.row(caps) for b in boards],
                                 ["To ceiling" if d == 100 else str(d) for d in caps]))

    curves("reachability", MAIN_CAPS)
    p = out / "figures/reversals.pdf"
    draw_reversals(boards, p)
    outputs.append(p)
    table("populations", populations(boards))
    pair("paired", MAIN_CAPS)
    table("scope", scope(results, boards))
    table("targeting", targeting(results, boards))
    if not main_only:
        curves("reachability-low", (0, 1, 2))
        curves("reachability-high", (10, 20, 30))
        curves("reachability-ceiling", (50, 100))
        curves("reachability-all", MAIN_CAPS, "all")
        pair("paired-low", (0, 1, 2))
        pair("paired-high", (10, 20, 30))
        pair("paired-ceiling", (50, 100))
        table("strata", strata(boards))
        table("reversal-modes", reversal_modes(boards))
        table("witnesses", witness_cases(boards))
        table("borda-bounds", borda_bounds(results, boards))
        table("rosters", perturbation(results, boards, "roster"))
        table("omissions", perturbation(results, boards, "omit_task"))
        for board in boards:
            table(f"response-{board.key}", scope(results, [board], full=True))
            table(f"design-{board.key}", scope(results, [board], full=True, secondary=True))
    manifest = {
        "python": platform.python_version(), "matplotlib": matplotlib.__version__,
        "figure_width_inches": ICML_FULL_WIDTH, "figure_font_floor_pdf_pt": TARGET_MIN_FONT_BP,
        "inputs_sha256_relative_to_results": {str(p.relative_to(results.root)): digest(p)
                                             for p in sorted(results.read)},
        "outputs_sha256_relative_to_presentation": {str(p.relative_to(out)): digest(p)
                                                  for p in sorted(outputs)},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=Path("analysis/results"))
    parser.add_argument("--out", type=Path, default=Path("presentation"))
    parser.add_argument("--main-only", action="store_true")
    args = parser.parse_args()
    generate(Results(args.results), args.out, main_only=args.main_only)


if __name__ == "__main__":
    main()
