#!/usr/bin/env python3
"""Generate paper assets from locked reproduction/summary CSVs; no analysis is run."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import pymupdf

from presentation import assets, budgets, check_pdf, controls, figures, panels

WIDTH_IN = 6.75
MIN_BP = 9.0

# Exact final input file hashes and output checks are written to the manifest.
DISPLAYS = {
    "primary": ("primary-contrasts.pdf", ("primary.csv",), ("reproduction/scorestats.py:primary_inference",)),
    "same-core": ("same-core-risk.pdf", ("mechanism.csv",), ("reproduction/run.py:score_mechanism",
                                                         "reproduction/summarize.py:mechanism_rows")),
    "full-budget": ("full-budget.tex", ("metrics.csv",), ("reproduction/summarize.py:metrics",
                                                         "reproduction/summarize.py:macro_rows")),
    "matched-controls": ("matched-controls.tex", ("control_contrasts.csv", "control_intervals.csv", "allocation.csv",
                                                  "allocation_effects.csv"),
                         ("reproduction/summarize.py:main", "reproduction/summarize.py:control_intervals",
                          "reproduction/summarize.py:allocations", "reproduction/allocation_stats.py:allocation_effects")),
    "same-core-panels": ("same-core-panels.pdf", ("mechanism_panels.csv",),
                         ("reproduction/panel_mechanism.py:panel_mechanisms", "reproduction/summarize.py:mechanism_rows")),
    "appendix": ("appendix.tex", ("metrics.csv", "coverage.csv", "primary.csv", "primary.json", "mechanism.csv",
                                  "allocation.csv", "allocation_effects.csv", "identity_sensitivity.csv",
                                  "sibling_contrasts.csv", "comparisons.csv", "control_contrasts.csv"),
                 ("reproduction/summarize.py:metrics", "reproduction/summarize.py:coverage_rows",
                  "reproduction/scorestats.py:primary_inference", "reproduction/summarize.py:mechanism_rows",
                  "reproduction/summarize.py:allocations", "reproduction/summarize.py:identity_sensitivity",
                  "reproduction/summarize.py:sibling_comparison", "reproduction/summarize.py:conditional_comparisons",
                  "reproduction/allocation_stats.py:allocation_effects", "reproduction/summarize.py:main")),
    **{f"budget-{regime}-{endpoint}": (f"budget-{regime}-{endpoint}.pdf", ("metrics.csv",),
                                     ("reproduction/summarize.py:metrics",))
       for regime in assets.REGIMES for endpoint in budgets.ENDPOINTS},
}


def digest(path: Path) -> dict:
    return {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "bytes": path.stat().st_size}


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.suffix == ".json" else assets.read_csv(path)


def render(display: str, tables: dict, target: Path) -> dict:
    details = {}
    if display == "primary":
        figures.primary_figure(assets.primary_view(tables["primary.csv"]), target,
                               width_in=WIDTH_IN, min_pt=MIN_BP)
    elif display == "same-core":
        details["axis_scales"] = figures.risk_figure(assets.risk_view(tables["mechanism.csv"]), target,
                                                    width_in=WIDTH_IN, min_pt=MIN_BP)
    elif display == "same-core-panels":
        details["axis_scales"] = panels.panel_figure(tables["mechanism_panels.csv"], target,
                                                     width_in=WIDTH_IN, min_pt=MIN_BP)
    elif display == "full-budget":
        target.write_text(assets.main_comparison(assets.metric_index(tables["metrics.csv"])), encoding="utf-8")
    elif display == "matched-controls":
        text = controls.main_controls(tables["control_contrasts.csv"], tables["control_intervals.csv"],
                                      tables["allocation.csv"], tables["allocation_effects.csv"])
        target.write_text(text, encoding="utf-8")
    elif display == "appendix":
        keyed = assets.metric_index(tables["metrics.csv"])
        text = "\n".join([
            assets.metrics_appendix(keyed, tables["coverage.csv"]),
            assets.primary_appendix(tables["primary.csv"]),
            assets.influence_appendix(tables["primary.json"]),
            assets.comparators_appendix(tables["comparisons.csv"]),
            assets.identity_appendix(tables["identity_sensitivity.csv"]),
            assets.sibling_appendix(tables["sibling_contrasts.csv"]),
            assets.risk_appendix(tables["mechanism.csv"]),
            controls.paired_controls_appendix(tables["control_contrasts.csv"]),
            controls.allocation_appendix(tables["allocation.csv"]),
            controls.changed_counts_appendix(tables["allocation.csv"]),
            controls.allocation_effects_appendix(tables["allocation_effects.csv"]),
            panels.panel_appendix(),
            budgets.budget_appendix(),
        ])
        target.write_text(text, encoding="utf-8")
    elif display.startswith("budget-"):
        _, regime, endpoint = display.split("-")
        budgets.budget_figure(assets.metric_index(tables["metrics.csv"]), regime, endpoint, target,
                              width_in=WIDTH_IN, min_pt=MIN_BP)
    else:
        raise ValueError(f"Unknown display {display!r}")
    if target.suffix == ".pdf":
        with pymupdf.open(target) as document:
            if len(document) != 1 or abs(document[0].rect.width - 72 * WIDTH_IN) > .01:
                raise ValueError(f"Invalid page count or width for {target}")
            report = check_pdf.check_page(document[0], WIDTH_IN, MIN_BP, require_type1=True)
            if not report["ok"]:
                raise ValueError(f"PDF type or font check failed: {report}")
            details["pdf_check"] = report
    return details


def main() -> None:
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary-dir", type=Path, default=here.parent / "reproduction" / "summary")
    parser.add_argument("--output-dir", type=Path, default=here)
    parser.add_argument("--display", action="append", choices=DISPLAYS, help="repeat to select only some displays")
    args = parser.parse_args()
    chosen = list(dict.fromkeys(args.display or DISPLAYS))
    if "appendix" in chosen:
        chosen.extend(key for key in DISPLAYS if (key.startswith("budget-") or key == "same-core-panels") and key not in chosen)
    sources = sorted({name for key in chosen for name in DISPLAYS[key][1]})
    tables = {name: load(args.summary_dir / name) for name in sources}
    evidence = {name: digest(args.summary_dir / name) for name in sources}
    args.output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = args.output_dir / "regeneration.json"
    previous = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    # Validate all selected outputs before replacing any previously observed displays.
    with tempfile.TemporaryDirectory(dir=args.output_dir, prefix=".render-") as tmp:
        outputs = []
        for key in chosen:
            filename, inputs, computed_by = DISPLAYS[key]
            target = Path(tmp) / filename
            details = render(key, tables, target)
            previous[filename] = {
                **digest(target),
                "generator": "figures/generate.py",
                "display_arg": key,
                "inputs": {f"reproduction/summary/{name}": evidence[name] for name in inputs},
                "analysis_source": computed_by,
                **details,
            }
            outputs.append(target)
        manifest = Path(tmp) / manifest_path.name
        manifest.write_text(json.dumps(previous, sort_keys=True, indent=2, allow_nan=False) + "\n")
        for target in (*outputs, manifest):
            target.replace(args.output_dir / target.name)


if __name__ == "__main__":
    main()
