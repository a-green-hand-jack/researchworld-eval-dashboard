"""Regenerate report plots and tables offline from the published analysis results."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from appendix import add_paired_verifiers, print_tables
from render import export


def run(source, output, width, font):
    input_path = source / "render_input.json"
    sig = hashlib.sha256()
    for p in sorted(source.glob("*.csv")):
        sig.update(p.read_bytes())
    provenance = json.loads(input_path.read_text(encoding="utf-8"))["provenance"]
    if f"summaries SHA-256 prefix {sig.hexdigest()[:16]}" not in provenance:
        raise ValueError("render_input.json does not identify these CSV summaries; regenerate it with analysis/render_input.py")
    export(input_path, output, width, font, extend=lambda obj: add_paired_verifiers(obj, source),
           details=lambda out, stamp: print_tables(source, out, stamp))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--results", type=Path, default=Path("analysis/results"))
    ap.add_argument("--output", type=Path, default=Path("presentation"))
    ap.add_argument("--width-in", type=float, default=5.50)
    ap.add_argument("--font-pt", type=float, default=8.5)
    args = ap.parse_args()
    run(args.results, args.output, args.width_in, args.font_pt)


if __name__ == "__main__":
    main()
