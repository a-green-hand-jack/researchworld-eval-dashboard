#!/usr/bin/env python3
"""Regenerate population, matched reachability, paired and reversal displays."""

import argparse
import json
import math
import platform
import re
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory

import matplotlib

matplotlib.use("Agg")
from evidence import RULES
from read_audit import BOARD_INFO, INF, read_primary, read_reversals
from render_full_roster import tabular as full_roster_tabular
from render_primary import MAIN_CAPS, draw_reach, escape_tex, pair_tabular, sha256
from render_reversals import (draw_reversals, examples_standalone, helm_pivot_tabular,
                              reversal_tabular, selected_witnesses, witnesses_tabular)
from verify_artwork import check_artwork

WIDTH_PT = 397.485
FIGURE_TYPE_PT = 9


def source_mean_errors(source, metadata):
    """Use the checks published by analysis; first packets store them in README."""
    field = "source_mean_max_abs_error"
    if all(field in metadata[k] for k in BOARD_INFO):
        return {key: metadata[key][field] for key in BOARD_INFO}, None
    report = source.parent / "README.md"
    checks = re.search(r"has maximum absolute error ([0-9.e+-]+) on HELM and ([0-9.e+-]+) on Open LLM on the 0–1 scale",
                       report.read_text(encoding="utf-8"))
    if checks is None:
        raise ValueError("analysis did not supply the pre-rounding source-mean check")
    return dict(zip(BOARD_INFO, checks.groups(), strict=True)), report


def population_tabular(data, metadata, errors):
    out = [r"\begin{tabular}{@{}lll@{}}", r"\toprule",
           " & " + " & ".join(escape_tex(b.title) for b in data.boards) + r" \\", r"\midrule"]
    columns = []
    for b in data.boards:
        _, _, version, date, task, identity = BOARD_INFO[b.key]
        m = metadata[b.key]
        # Provided by the analysis owner's pre-rounding source-average check.
        value = float(errors[b.key])
        if not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError(f"invalid source-average check for {b.key}")
        columns.append((f"{version} ({date})", f"{task} ({b.tasks})", identity,
                        f'{m["n"]:,}', f"{len(b.matched):,}", *[f"{n:,}" for n in m["rank1_counts"]],
                        rf"\texttt{{{value:.2e}}}"))
    rows = ("Snapshot (date)", "Task units (number)", "Entrant identity", "Full roster", "Matched entrants",
            "Mean rank 1", "Median rank 1", "Borda rank 1", "Max. source-mean error")
    for label, values in zip(rows, zip(*columns), strict=True):
        out.append(" & ".join([label, *values]) + r" \\")
    return "\n".join(out + [r"\bottomrule", r"\end{tabular}", ""])


def strata_tabular(records, caps):
    groups = sorted({row["group"] for row in records}, key=("all", "1–20", "21–100", "101–1000", "1001+").index)
    by_key = {(v["group"], v["rule"], v["cap"]): v for v in records}
    out = [r"\begin{tabular}{@{}lrl" + "r" * len(caps) + "@{}}", r"\toprule",
           r" & & & \multicolumn{" + str(len(caps)) + r"}{c}{Additive cap (score points)} \\",
           r"\cmidrule(lr){4-" + str(3+len(caps)) + "}",
           "Mean-rank stratum & $n$ & Rule & " + " & ".join(map(str, caps)) + r" \\", r"\midrule"]
    for j, group in enumerate(groups):
        if j:
            out.append(r"\addlinespace")
        for i, rule in enumerate(RULES):
            vals = [by_key[group, rule, c] for c in caps]
            n = str(vals[0]["denominator"]) if i == 0 else ""
            label = group.replace("–", "--") if i == 0 else ""
            cells = [str(x["reachable"]) + (f' ({x["unresolved"]}?)' if x["unresolved"] else "") for x in vals]
            out.append(" & ".join([label, n, rule.title(), *cells]) + r" \\")
    return "\n".join(out + [r"\bottomrule", r"\end{tabular}", ""])


def bounds_tabular(boards, bounds, caps):
    out = [r"\begin{tabular}{@{}rrrrrr@{}}", r"\toprule",
           r"Cap & Reachable & $K>L$ & $K=U$ & $K<U<\infty$ & $K<U=\infty$ \\", r"\midrule"]
    for j, b in enumerate(boards):
        if j:
            out.append(r"\midrule")
        out.append(r"\multicolumn{6}{@{}l}{\textbf{" + escape_tex(b.title)
                   + f"}} ($n={len(b.matched)}$)" + r"} \\")
        for cap in caps:
            cases = bounds[b.key][cap]
            if len(cases) != len(b.matched):
                raise ValueError(f"unresolved Borda case in displayed bounds: {b.key} cap={cap}")
            finite = [(lo, k, hi) for lo, k, hi in cases if k != INF]
            vals = [cap, len(finite), sum(k > lo for lo, k, _ in finite), sum(k == hi for _, k, hi in finite),
                    sum(k < hi < INF for _, k, hi in finite), sum(hi == INF for _, _, hi in finite)]
            out.append(" & ".join(map(str, vals)) + r" \\")
    return "\n".join(out + [r"\bottomrule", r"\end{tabular}", ""])


def render_primary(source, out):
    metadata_file = source / "metadata.json"
    metadata = json.loads(metadata_file.read_text(encoding="utf-8"))
    data, ids, strata, bounds = read_primary(source, metadata)
    errors, source_check_report = source_mean_errors(source, metadata)
    counts, rev_records, frontiers, witnesses = read_reversals(source, data, ids)
    examples = list(selected_witnesses(data.boards, rev_records, frontiers, witnesses))
    # Validate and render in a staging directory; stale inputs cannot overwrite shipped output.
    with TemporaryDirectory() as stage_path:
        stage = Path(stage_path)

        def text(name, content):
            (stage / name).write_text(content, encoding="utf-8")

        def payload(name, serializable):
            text(name, json.dumps(serializable, indent=2, ensure_ascii=False) + "\n")

        def reach(name, caps):
            draw_reach(data, caps, stage / name, width_tex_pt=WIDTH_PT, min_type_tex_pt=FIGURE_TYPE_PT)

        text("full-roster-20.tex", full_roster_tabular(metadata, source))
        text("populations.tex", population_tabular(data, metadata, errors))
        reach("reachability.pdf", MAIN_CAPS)
        supplementary = [cap for cap in data.caps if cap not in MAIN_CAPS]
        for i in range(0, len(supplementary), 3):
            caps = supplementary[i:i+3]
            reach("reachability-caps-" + "-".join(map(str, caps)) + ".pdf", caps)
        text("paired-main.tex", pair_tabular(data, MAIN_CAPS, ("mean", "median")))
        text("borda-bounds.tex", bounds_tabular(data.boards, bounds, MAIN_CAPS))
        for b in data.boards:
            text(f"reachability-strata-{b.key}.tex", strata_tabular(strata[b.key], data.caps))
            for a, c in combinations(RULES, 2):
                text(f"paired-{b.key}-{a}-{c}.tex", pair_tabular(data, data.caps, (a, c), board=b))
        text("reversal-counts.tex", reversal_tabular(data.boards, counts))
        text("reversal-witnesses.tex", witnesses_tabular(examples))
        text("reversal-witnesses.md", examples_standalone(examples))
        helm = next(b for b in data.boards if b.key == "helm")
        text("reversal-pivots-helm.tex", helm_pivot_tabular(helm, frontiers))
        draw_reversals(data.boards, counts, examples, frontiers, stage / "reversals.pdf",
                       width_tex_pt=WIDTH_PT, min_type_tex_pt=FIGURE_TYPE_PT)
        # The detailed per-case source records remain in analysis/results; only aggregations here.
        payload("primary-counts.json", list(data.source_counts()))
        payload("reversal-display.json", dict(counts=counts, examples=examples))
        files = sorted(stage.iterdir())
        assets = {p.name: round(check_artwork(p, 396, 8), 3) for p in files if p.suffix == ".pdf"}
        source_names = [f"{b.key}_{suffix}.csv" for b in data.boards
                        for suffix in ("cases", "entrants", "paired", "inverse", "reversal_class")]
        input_hashes = {name: sha256(source / name) for name in [metadata_file.name, *source_names]}
        if source_check_report is not None:
            input_hashes["../README.md"] = sha256(source_check_report)
        payload("primary-render.json", dict(
            inputs=input_hashes,
            outputs={p.name: sha256(p) for p in files},
            min_label_bp_at_5_5_in=assets, target_width_tex_pt=WIDTH_PT, matplotlib=matplotlib.__version__,
            python=platform.python_version()))
        out.mkdir(parents=True, exist_ok=True)
        for p in stage.iterdir():
            (out / p.name).write_bytes(p.read_bytes())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("analysis_results", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    render_primary(args.analysis_results, args.out)


if __name__ == "__main__":
    main()
