"""Count differences between exact Borda costs and certificate diagnostics."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Mapping, Sequence

from .read_results import _records
from .tables import _row, _write, latex


FIELDS = ("exact", "leader_low", "leader_false_reach", "all_rival_low", "static_high", "static_false_failure")


def summarize(path: Path, *, ids: set[str], caps: set[int], task_count: int) -> dict[int, Counter]:
    rows: dict[int, Counter] = {cap: Counter() for cap in sorted(caps)}
    remaining = {(i, c) for i in ids for c in caps}
    for line_no, row in _records(path):
        if row["id"] not in ids or row["rule"] != "borda" or row["cap"] not in caps:
            continue
        try:
            remaining.remove((row["id"], row["cap"]))
            exact, incumbent, lower, upper = (row[k] for k in ("k", "incumbent", "lower", "upper"))
            for k in (exact, incumbent, lower, upper):
                if k is not None and (type(k) is not int or not 0 <= k <= task_count):
                    raise ValueError(f"invalid Borda budget {k!r}")
            result = rows[row["cap"]]
            if exact is None:
                if row["status"] != "unreachable" or lower is not None or upper is not None:
                    raise ValueError("unreachable budget has an unexpected status or finite all-rival bound")
                result["leader_false_reach"] += incumbent is not None
            else:
                if row["status"] != "optimal" or incumbent is None or lower is None:
                    raise ValueError("finite budget is missing a certificate diagnostic")
                if not incumbent <= lower <= exact or (upper is not None and upper < exact):
                    raise ValueError("Borda certificate bounds do not bracket the exact budget")
                result["exact"] += 1
                result["leader_low"] += incumbent < exact
                result["all_rival_low"] += lower < exact
                if upper is not None and upper > exact:
                    result["static_high"] += 1
                    extra = upper - exact
                    result["extra_low"] = min(result.get("extra_low", extra), extra)
                    result["extra_high"] = max(result.get("extra_high", extra), extra)
                result["static_false_failure"] += upper is None
        except (KeyError, ValueError) as exc:
            raise ValueError(f"{path}:{line_no}: {exc}") from exc
    if remaining:
        raise ValueError(f"{path}: missing {len(remaining)} Borda cases")
    return rows


def table(boards: Sequence[tuple[str, int, Mapping[int, Counter]]], output: Path) -> None:
    rows = [
        r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}} r r rr r rr @{}}",
        r"\toprule",
        _row("", "Exact", r"\multicolumn{2}{c}{Leader only}", "All-rival", r"\multicolumn{2}{c}{No displacement}"),
        r"\cmidrule(lr){3-4}\cmidrule(lr){6-7}",
        _row("Cap (pts)", "Reachable", "Too few", "False reach", "Too few", r"Too many ($\Delta$)", "False failure"),
        r"\midrule",
    ]
    for i, (name, n, cases) in enumerate(boards):
        if i:
            rows.append(r"\addlinespace")
        rows.append(r"\multicolumn{7}{@{}l}{\textbf{" + latex(name) + "} " + f"($n={n:,}$)" + r"} \\")
        for cap, counts in cases.items():
            cells = [counts[field] for field in FIELDS]
            if counts["static_high"]:
                low, high = counts["extra_low"], counts["extra_high"]
                span = str(low) if low == high else f"{low}--{high}"
                cells[FIELDS.index("static_high")] = f'{counts["static_high"]} ({span})'
            rows.append(_row(cap, *cells))
    rows.extend((r"\bottomrule", r"\end{tabular*}"))
    _write(output, rows)
