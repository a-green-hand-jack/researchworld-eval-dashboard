"""Keyed, conservatively formatted LaTeX table bodies (no floats or type scaling)."""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite


LATEX = dict(zip("&%$#_{}", [r"\&", r"\%", r"\$", r"\#", r"\_", r"\{", r"\}"]))
LATEX.update({"~": r"\textasciitilde{}", "^": r"\textasciicircum{}", "\\": r"\textbackslash{}"})
STATUSES = {
    "not_applicable": "N/A", "not_run": "Not run", "missing": "Missing",
    "timeout": "Timeout", "failed": "Failed", "undefined": "Undefined",
    "unattained": "Not reached", "unresolved": "Unresolved", "unbounded": "No finite bound",
}


def escape(text: str) -> str:
    return "".join(LATEX.get(c, c) for c in text)


def signed(s: str) -> str:
    return r"\ensuremath{-}" + s[1:] if s.startswith("-") else s


@dataclass(frozen=True)
class Column:
    field: str
    title: str
    fmt: str
    unit: str
    align: str = "r"
    group: str = ""
    precision: int | None = None


@dataclass(frozen=True)
class Cell:
    value: str | int | float | tuple | None
    source_key: str
    status: str = "measured"
    reason: str = ""


def finite(x):
    return type(x) in (int, float) and isfinite(x)


def display(cell: Cell, column: Column) -> str:
    if not cell.source_key.strip():
        raise ValueError(f"{column.field}: cell lacks source selector")
    if cell.status != "measured":
        if cell.value is not None or cell.status not in STATUSES or not cell.reason.strip():
            raise ValueError(f"{column.field}: unavailable cell needs a typed status/reason and no value")
        return STATUSES[cell.status]
    x, p = cell.value, column.precision
    if column.fmt == "text" and isinstance(x, str) and x.strip():
        return escape(x)
    if column.fmt == "stack" and isinstance(x, tuple) and x and all(isinstance(line, str) and line.strip() for line in x):
        return r"\shortstack[l]{" + r"\\".join("{" + escape(line) + "}" for line in x) + "}"
    if column.fmt == "count" and type(x) is int and x >= 0:
        return f"{x:,}"
    if column.fmt == "trial_counts" and isinstance(x, tuple) and len(x) == 3:
        d, u, n = x
        if all(type(k) is int and k >= 0 for k in x) and n > 0 and d + u <= n:
            return f"{d:,} / {u:,} / {n:,}"
    if column.fmt == "standalone_added" and isinstance(x, tuple) and len(x) == 2:
        standalone, added = x
        if type(standalone) is int and type(added) is int and 0 <= added <= standalone:
            return f"{standalone:,} (+{added:,})"
    if column.fmt == "fraction" and isinstance(x, tuple) and len(x) == 2:
        n, d = x
        if type(n) is int and type(d) is int and 0 <= n <= d and d > 0:
            return f"{n:,}/{d:,}"
    if column.fmt == "number" and finite(x) and type(p) is int and p >= 0:
        printed = f"{x:,.{p}f}"
        # Avoid misleading negative zero; honor the requested precision.
        return signed(printed.removeprefix("-") if float(printed.replace(",", "")) == 0 else printed)
    if column.fmt == "bracket" and isinstance(x, tuple) and len(x) == 2:
        lo, hi = x
        if (lo is None or type(lo) is int) and (hi is None or type(hi) is int) and (lo is None or hi is None or lo <= hi):
            if lo == hi and lo is not None:
                return signed(f"{lo:,}")
            left = r"(\ensuremath{-\infty}" if lo is None else "[" + signed(f"{lo:,}")
            right = r"\ensuremath{+\infty})" if hi is None else signed(f"{hi:,}") + "]"
            return left + ", " + right
    if column.fmt == "significant" and finite(x) and type(p) is int and p >= 1:
        printed = f"{x:.{p}g}"
        if "e" in printed:
            base, exp = printed.split("e")
            return r"\ensuremath{" + base + rf"\times 10^{{{int(exp)}}}" + "}"
        return signed(printed)
    if column.fmt == "interval" and isinstance(x, tuple) and len(x) == 2 and type(p) is int and p >= 0:
        a, b = x
        if finite(a) and finite(b) and a <= b:
            return "[" + ", ".join(signed(f"{v:,.{p}f}") for v in (a, b)) + "]"
    raise ValueError(f"{column.field}: incompatible value {x!r} for {column.fmt}")


def alignments(columns):
    return "@{}" + "".join(col.align for col in columns) + "@{}"


def contiguous_groups(columns):
    seen, groups = set(), []
    for i, column in enumerate(columns):
        if groups and groups[-1][0] == column.group:
            previous, start, _ = groups[-1]
            groups[-1] = (previous, start, i + 1)
            continue
        if column.group and column.group in seen:
            raise ValueError(f"noncontiguous header group {column.group!r}")
        seen.add(column.group)
        groups.append((column.group, i + 1, i + 1))
    return groups


def render(columns: tuple[Column, ...], expected_rows, input_rows):
    """Join exact row/field keys and emit booktabs body plus full-precision cell ledger.

    input_rows is an iterable of (row_key, {column.field: Cell}); display order is
    expected_rows. Ledger order is consequently also the printing order.
    """
    expected = list(expected_rows)
    ids = [c.field for c in columns]
    if not expected or len(set(expected)) != len(expected) or not ids or len(set(ids)) != len(ids):
        raise ValueError("expected rows and columns need nonempty, unique keys")
    if any(not c.title.strip() or not c.unit.strip() for c in columns):
        raise ValueError("every column requires a title and unit convention")
    rows = {}
    for key, cells in input_rows:
        if key in rows or key not in expected:
            raise ValueError(f"duplicate or unexpected row {key!r}")
        if set(cells) != set(ids):
            raise ValueError(f"row {key!r}: field mismatch; missing={set(ids) - set(cells)}, extra={set(cells) - set(ids)}")
        rows[key] = cells
    if missing := set(expected) - set(rows):
        raise ValueError(f"missing expected rows: {missing!r}")
    symbols = " & "
    endrow = r" \\"
    tex = [r"\begin{tabular}{" + alignments(columns) + "}", r"\toprule"]
    groups = contiguous_groups(columns)
    if any(name for name, _, _ in groups):
        tex.append(symbols.join(rf"\multicolumn{{{j-i+1}}}{{c}}{{{escape(name)}}}" for name, i, j in groups) + endrow)
        tex.append(" ".join(rf"\cmidrule(lr){{{i}-{j}}}" for name, i, j in groups if name))
    tex.append(symbols.join(escape(c.title) for c in columns) + endrow)
    tex.append(r"\midrule")
    ledger = []
    for key in expected:
        printed = []
        for column in columns:
            cell = rows[key][column.field]
            text = display(cell, column)
            printed.append(text)
            ledger.append(dict(row=key, field=column.field, header=[h for h in (column.group, column.title) if h],
                               unit=column.unit, source_key=cell.source_key, status=cell.status,
                               reason=cell.reason, value=cell.value, printed=text))
        # A leading '[' in the next row must not be parsed as an optional argument of '\\'.
        if printed[0].startswith("["):
            printed[0] = "{" + printed[0] + "}"
        tex.append(symbols.join(printed) + endrow)
    tex.extend([r"\bottomrule", r"\end{tabular}"])
    return "\n".join(tex) + "\n", ledger
