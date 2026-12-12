#!/usr/bin/env python3
"""Select the fixed-predictor/reference panel table from held-out v1 outputs."""
import argparse
from pathlib import Path

from heldout_displays import DATASET, MODEL, digest, load_source, write
from keyed_table import FIELDS, render, write_cells


ORACLE = {"analytic": "Additive", "tree": "TreeSHAP", "enum": "Enumeration"}


def assemble(src):
    setup = {(r["dataset"], r["model"]): r for r in src.summary["setup"]}
    if set(setup) != set(src.cells) or len(setup) != len(src.summary["setup"]):
        raise ValueError("setup table must have exactly one row per locked predictor")
    fields = {k: {"unit": unit, "digits": d} for k, unit, d in
              (("p", "original attribute", 0), ("encoded", "encoded column", 0),
               ("auc", "AUROC proportion", 3), ("known", "case group", 0), ("n", "case group", 0))}
    spec = {"id": "panel-reference", "fields": fields, "rows": [],
            "columns": [{"label": lbl, "align": align} for lbl, align in
                        (("Dataset", "l"), ("Fit", "l"), ("Attributes", "r"), ("Encoded", "r"),
                         ("AUROC", "r"), ("Reference", "l"), ("Known / n", "r"))]}
    source = {}
    for d, m in src.cells:
        row = setup[d, m]
        key = f"{d}/{m}"
        n, known, p, encoded = (row[k] for k in ("n", "oracle_known", "p", "encoded_p"))
        if (n != src.n[d, m] or not all(type(x) is int for x in (n, known, p, encoded))
                or not 0 <= known <= n or not p >= 1 or not encoded >= 1):
            raise ValueError(f"invalid setup counts: {key}")
        auc = row["auc"]
        if auc is not None and not 0 <= auc <= 1:
            raise ValueError(f"{key}: AUROC must lie in [0,1]")
        spec["rows"].append({"id": key, "group": d, "cells": [DATASET[d], MODEL[m], "{p}", "{encoded}",
                                                               "{auc}", ORACLE[row["oracle"]], "{known}/{n}"]})
        for field, value, used, planned in (("p", p, 1, 1), ("encoded", encoded, 1, 1),
                                             ("auc", auc, n if auc is not None else 0, n),
                                             ("known", known, n, n), ("n", n, n, n)):
            src_key = (spec["id"], key, field)
            source[src_key] = dict(zip(FIELDS, (*src_key, fields[field]["unit"],
                                               "undefined" if value is None else "observed", "" if value is None else str(value),
                                               str(used), str(planned))))
    return spec, source


def generate(run, out):
    source = load_source(run)
    spec, cells = assemble(source)
    tex, ledgers = render(spec, cells)
    audit = out / "provenance" / "panel-reference"
    audit.mkdir(parents=True, exist_ok=True)
    (out / "panel_reference.tex").write_text(tex, encoding="utf-8")
    write(audit / "layout.json", spec)
    write(audit / "input.json", {"fingerprint": source.summary["fingerprint"],
                                  "inputs": {str(p.relative_to(run)): digest(p) for p in source.paths},
                                  "selector": "setup keyed on dataset / model"})
    for digits, (unrounded, formatted) in sorted(ledgers.items()):
        write_cells(audit / f"unrounded-{digits}.csv", unrounded, FIELDS)
        write_cells(audit / f"formatted-{digits}.csv", formatted, (*FIELDS, "tex_token"))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    generate(args.run, args.out)


if __name__ == "__main__":
    main()
