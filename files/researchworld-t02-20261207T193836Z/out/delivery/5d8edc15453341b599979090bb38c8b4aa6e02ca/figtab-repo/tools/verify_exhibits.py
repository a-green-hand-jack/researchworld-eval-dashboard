#!/usr/bin/env python3
"""Reconcile shipped assets and a fresh regeneration with one display receipt.

Does not inspect a TeX source, caption or placed proof. Run the separate proof
checks after inspecting the system-built PDF. The `fresh` directory, if given,
must come from the clean renderer invocation, not from copying shipped assets.
"""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sys

from .display_input import sha


RECEIPT = Path("figures/generation/evidence/source-receipt.json")
REQUIRED = frozenset({"native-clocks.pdf", "fit-triggered-width.pdf", "primary-contrasts.tex",
                      "clock-context.tex", "transition-duration.tex", "primary-contrast-ledger.json",
                      "points.csv", "panels.json", "caption-facts.json"})
OPTIONAL = frozenset({"readout-scope.pdf", "scope-checks.tex"})
LABEL_ASSET = {
    "fig:native-clocks": "native-clocks.pdf", "fig:fit-triggered-width": "fit-triggered-width.pdf",
    "tab:primary-contrasts": "primary-contrasts.tex", "tab:clock-context": "clock-context.tex",
    "tab:transition-duration": "transition-duration.tex", "tab:scope-checks": "scope-checks.tex",
    "fig:readout-scope": "readout-scope.pdf",
}
INPUTS = frozenset({"analysis/plans/confirmation.json", "analysis/results/summary.json",
                    "analysis/results/contrast_display.json", "analysis/results/secondary.json",
                    "analysis/results/primary_blocks.csv", "analysis/results/coverage_blocks.csv"})


def expected_path(name):
    return Path("figures", name) if name.endswith((".pdf", ".tex")) else RECEIPT.parent / name


def verify(root, fresh=None):
    receipt_path = root / RECEIPT
    receipt_bytes = receipt_path.read_bytes()
    doc = json.loads(receipt_bytes)
    sources, outputs = doc["inputs"], doc["output_sha256"]
    findings = []
    missing = REQUIRED - outputs.keys()
    extras = outputs.keys() - (REQUIRED | OPTIONAL)
    if missing or extras:
        findings.append(f"unexpected output inventory: missing={sorted(missing)}, extra={sorted(extras)}")
    absent_inputs = INPUTS - sources.keys()
    if absent_inputs:
        findings.append(f"missing receipt inputs: {sorted(absent_inputs)}")
    if sources.get("analysis/results/summary.json") != doc["snapshot"]:
        findings.append("summary hash is not the recorded snapshot")
    if sources.get("analysis/plans/confirmation.json") != doc["plan_sha256"]:
        findings.append("plan hash disagrees with the bound snapshot")
    if doc["native_width_bp"] != 396:
        findings.append("native display width mismatch")
    with_assets = {label: str(expected_path(name)) for label, name in LABEL_ASSET.items() if name in outputs}
    if doc["exhibit_assets"] != with_assets:
        findings.append("exhibit label-to-asset inventory mismatch")

    def check(path, expected, label):
        if not isinstance(expected, str) or not re.fullmatch(r"[a-f0-9]{64}", expected):
            findings.append(f"not a SHA-256: {label}")
        elif not path.is_file():
            findings.append(f"missing {label}")
        elif sha(path) != expected:
            findings.append(f"hash mismatch: {label}")

    for name, expected in sources.items():
        rel = PurePosixPath(name)
        if not rel.parts or rel.parts[0] != "analysis" or ".." in rel.parts:
            findings.append(f"bad receipt input path: {name}")
        else:
            check(root / rel, expected, name)
    for name, expected in outputs.items():
        if name in REQUIRED | OPTIONAL:
            rel = expected_path(name)
            check(root / rel, expected, str(rel))
            if fresh is not None:
                check(fresh / name, expected, f"fresh/{name}")
    placed = {p.name for p in (root / "figures").iterdir() if p.is_file() and p.suffix in {".pdf", ".tex"}}
    if untracked := placed - outputs.keys():
        findings.append(f"top-level exhibit files not in receipt: {sorted(untracked)}")
    if fresh is not None:
        fresh_names = {p.name for p in fresh.iterdir() if p.is_file()}
        if fresh_names != (set(outputs) | {RECEIPT.name}):
            findings.append("fresh output inventory disagrees with receipt")
        check(fresh / RECEIPT.name, hashlib.sha256(receipt_bytes).hexdigest(), "fresh/source-receipt.json")
    return dict(snapshot=doc["snapshot"], source_receipt_sha256=hashlib.sha256(receipt_bytes).hexdigest(),
                mode="shipped vs clean regeneration" if fresh is not None else "shipped hash reconciliation only",
                n_outputs=len(outputs), findings=findings)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--fresh", type=Path)
    args = parser.parse_args()
    try:
        result = verify(args.root, args.fresh)
    except (OSError, KeyError, ValueError, TypeError) as error:
        print(f"exhibit verification: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return int(bool(result["findings"]))


if __name__ == "__main__":
    raise SystemExit(main())
