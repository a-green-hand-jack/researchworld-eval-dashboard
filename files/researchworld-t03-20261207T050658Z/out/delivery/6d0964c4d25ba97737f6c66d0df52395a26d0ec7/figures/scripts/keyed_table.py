#!/usr/bin/env python3
"""Format precomputed keyed cells as a booktabs fragment and rounding ledgers.

The input metric is already in reader-facing units. This layer owns formatting,
not inclusion sets, statistical contrasts, intervals or rank/verdict rules.
"""
import argparse
import csv
import json
import math
from pathlib import Path
import re
from string import Formatter


FIELDS = ("table", "row", "column", "unit", "status", "value", "used", "planned")
COUNT = re.compile(r"0|[1-9][0-9]*")
MISSING = {
    "censored": "Cens.",
    "failed": "Fail",
    "ineligible": "N/A",
    "not_attempted": "No run",
    "undefined": "--",
}
TEX = str.maketrans({"&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_",
                     "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
                     "\\": r"\textbackslash{}"})


def escape(text):
    return text.translate(TEX)


def cells_from(path):
    cells = {}
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, strict=True)
        if (not reader.fieldnames or len(reader.fieldnames) != len(set(reader.fieldnames))
                or not set(FIELDS) <= set(reader.fieldnames)):
            raise ValueError("cell source header must include each canonical field once")
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"source line {reader.line_num}: wrong number of columns")
            key = (row["table"], row["row"], row["column"])
            if not all(k.strip() for k in key) or key in cells:
                raise ValueError(f"blank or duplicate key {key!r}")
            if not row["unit"].strip() or not all(COUNT.fullmatch(row[k]) for k in ("used", "planned")):
                raise ValueError(f"{key}: missing unit or invalid count")
            if int(row["used"]) > int(row["planned"]):
                raise ValueError(f"{key}: used > planned")
            if row["status"] == "observed":
                if not row["value"] or not math.isfinite(float(row["value"])):
                    raise ValueError(f"{key}: observed value must be finite")
            elif row["status"] not in MISSING or row["value"]:
                raise ValueError(f"{key}: unavailable cell requires recognized status and no value")
            cells[key] = {k: row[k] for k in FIELDS}
    if not cells:
        raise ValueError("empty cell source")
    return cells


def number_token(cell, digits):
    """Return (TeX, fixed-decimal token checked by audit_cells.py)."""
    if cell["status"] != "observed":
        return MISSING[cell["status"]], ""
    value = float(cell["value"])
    text = format(value, f".{digits}f")
    if not float(text):
        text = text.removeprefix("-")
        if value:
            # A signed near-zero observation is not equal to zero. Interval
            # notation is explicit even for a negative rounded-away value.
            limit = format(10**-digits, f".{digits}f")
            span = f"(-{limit},0)" if value < 0 else f"(0,{limit})"
            return f"${span}$", text
    return f"${text}$", text


def component_text(template, table, row, source, seen, ledgers, fields):
    if isinstance(template, dict):
        # Otherwise this is usually an interval with values on both endpoints.
        # Display one typed missingness code if the entire composite is absent.
        form = template["format"]
        keys = [field for _, field, _, _ in Formatter().parse(form) if field is not None]
        if not keys:
            raise ValueError(f"{table}/{row}: composite has no source fields")
        text = component_text(form, table, row, source, seen, ledgers, fields)
        statuses = {source[table, row, k]["status"] for k in keys}
        if template.get("collapse_missing", False) and len(statuses) == 1 and "observed" not in statuses:
            return MISSING[statuses.pop()]
        return text
    merged = []
    for literal, key, format_spec, convert in Formatter().parse(template):
        merged.append(escape(literal))
        if key is None:
            continue
        if format_spec or convert or key not in fields:
            raise ValueError(f"{table}/{row}/{key}: missing registered field or illegal format modifier")
        full_key = (table, row, key)
        if full_key in seen:
            raise ValueError(f"{full_key}: already rendered")
        cell = source[full_key]
        schema = fields[key]
        if (cell["unit"] != schema["unit"] or type(schema["digits"]) is not int
                or not 0 <= schema["digits"] <= 12):
            raise ValueError(f"{full_key}: invalid precision or inconsistent unit")
        digits = schema["digits"]
        token, fixed = number_token(cell, digits)
        merged.append(token)
        seen.add(full_key)
        unrounded, rendered = ledgers.setdefault(digits, ([], []))
        unrounded.append(cell)
        rendered.append({**cell, "value": fixed, "tex_token": token})
    return "".join(merged)


def render(spec, source):
    table, fields = spec["id"], spec["fields"]
    cols = spec["columns"]
    if not cols or any(c["align"] not in "lcr" or len(c["align"]) != 1 for c in cols):
        raise ValueError("expected >=1 column with alignment l, c or r")
    align = "".join(c["align"] for c in cols)
    table_cells = {key for key in source if key[0] == table}
    seen, rows_seen, ledgers = set(), set(), {}
    sep = spec.get("column_sep_pt")
    if sep is not None and (type(sep) not in (int, float) or not 3 <= sep <= 6):
        raise ValueError("local tabcolsep must be between 3 and 6 pt; do not shrink type")
    texts = [] if sep is None else [r"\begingroup", rf"\setlength{{\tabcolsep}}{{{sep:g}pt}}"]
    texts.extend([r"\begin{tabular}{@{}" + align + r"@{}}", r"\toprule"])
    if "header_groups" in spec:
        spans = spec["header_groups"]
        if not all(type(g["span"]) is int and g["span"] >= 1 for g in spans) or sum(g["span"] for g in spans) != len(cols):
            raise ValueError("header spans must cover the column grid exactly")
        heads, rules, i = [], [], 1
        for group in spans:
            n = group["span"]
            heads.append(rf"\multicolumn{{{n}}}{{c}}{{{escape(group['label'])}}}")
            if n > 1 and group["label"]:
                rules.append(rf"\cmidrule(lr){{{i}-{i + n - 1}}}")
            i += n
        texts.extend([" & ".join(heads) + r" \\", " ".join(rules)])
    texts.extend([" & ".join(escape(c["label"]) for c in cols) + r" \\", r"\midrule"])
    last_group = None
    for row in spec["rows"]:
        rid, group = row["id"], row.get("group")
        if rid in rows_seen or len(row["cells"]) != len(cols):
            raise ValueError(f"{rid}: duplicate row or incorrect width")
        if rows_seen and group != last_group:
            texts.append(r"\addlinespace")
        rows_seen.add(rid)
        last_group = group
        parts = [component_text(text, table, rid, source, seen, ledgers, fields) for text in row["cells"]]
        texts.append(" & ".join(parts) + r" \\")
    if not table_cells or seen != table_cells:
        raise ValueError(f"{table}: source keys do not match emitted keys: {table_cells ^ seen!r}")
    texts.extend([r"\bottomrule", r"\end{tabular}"])
    if sep is not None:
        texts.append(r"\endgroup")
    return "\n".join(texts) + "\n", ledgers


def write_cells(path, rows, header):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=header)
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layout", type=Path)
    parser.add_argument("source_cells", type=Path)
    parser.add_argument("table_tex", type=Path)
    parser.add_argument("audit_dir", type=Path)
    args = parser.parse_args()
    spec = json.loads(args.layout.read_text(encoding="utf-8"))
    tex, ledgers = render(spec, cells_from(args.source_cells))
    args.table_tex.parent.mkdir(parents=True, exist_ok=True)
    args.audit_dir.mkdir(parents=True, exist_ok=True)
    args.table_tex.write_text(tex, encoding="utf-8")
    for digits, (source, formatted) in sorted(ledgers.items()):
        write_cells(args.audit_dir / f"unrounded-{digits}.csv", source, FIELDS)
        write_cells(args.audit_dir / f"formatted-{digits}.csv", formatted, FIELDS + ("tex_token",))


if __name__ == "__main__":
    main()
