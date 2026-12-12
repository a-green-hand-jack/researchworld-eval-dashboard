"""Generate compact appendix tables alongside the full analysis-owned numeric records."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import tempfile

from audit_main import run
from build_exhibits import BLIND, COVER, REAL_NS
from joins import Results, finite
from tables import Cells, END, METHODS
from transport import FAR, NEAR

OVERLAP = "D10-P03-N1599-OVERLAP"
UNIT = {"C_I": "Interior coverage", "C_B": "Boundary coverage", "C_all": "Marginal coverage",
        "V_I": "Ambient size", "V_B": "Boundary size"}


def block_title(n, text):
    return rf"\multicolumn{{{n}}}{{@{{}}l}}{{\textit{{{text}}}}}" + END


def tab(spec, head):
    return [rf"\begin{{tabular}}{{@{{}}{spec}@{{}}}}", r"\toprule", head + END, r"\midrule"]


def entry(lines, *cells):
    lines.append(" & ".join(map(str, cells)) + END)


def num(c, key, col, r, kind="rate", col_in=None):
    source = r.table()
    if col_in is not None:
        v = finite(r.data[col_in])
        source.update(value=v, status="observed" if v is not None else "undefined")
        if v is None and not source["note"]:
            source["note"] = "interval not available"
    return c.put(key, col, source, kind)


def number_count(c, key, col, value, locator, unit="independent blocks"):
    return c.put(key, col, dict(value=int(value), planned=1, used=1, status="observed", locator=locator,
                                count_unit=unit), "count")


def interval(c, key, col, result, kind, *, stack=False):
    p = num(c, key, col, result, kind)
    interval_kind = kind if kind == "delta" else "ci-percent"
    lo = num(c, key, f"{col}.lower", result, interval_kind, "lower")
    hi = num(c, key, f"{col}.upper", result, interval_kind, "upper")
    s = "no CI" if lo == "---" or hi == "---" else f"[{lo}, {hi}]"
    # Protect the literal CI bracket: \\[ would otherwise be read by TeX as
    # an optional inter-row length (e.g. [-5.04, 2.11] is not a dimension).
    return rf"\shortstack{{{p}\\{{{s}}}}}" if stack else (p, s)


def choice_intervals(r):
    name = "choice-intervals"
    c = Cells(name)
    lines = tab("llrr", "Quantity & Method or contrast & Estimate & Family-wise component CI")
    for cell, arms, tag in ((FAR, ("HX-F", "HX-S"), "Dominant excluded (FAR)"),
                            (OVERLAP, ("HX-F", "HX-P", "HX-S"), "Matched score laws (OVERLAP)")):
        lines.append(block_title(4, tag))
        for m in arms:
            for ep in ("C_I", "C_B"):
                result = r.get(cell, "C-CHOICE", ep, m)
                key = f"{cell}/{m}/{ep}"
                entry(lines, UNIT[ep] + r" (\%)", METHODS[m], *interval(c, key, "percent", result, "rate"))
        for m in (arm for arm in arms if arm != "HX-S"):
            for ep in UNIT:
                if ep == "C_all":
                    continue
                result = r.get(cell, "C-CHOICE", ep, "HX-S", m)
                key = f"{cell}/HX-S-{m}/{ep}"
                entry(lines, UNIT[ep] + " (pp)", f"S$-${METHODS[m]}", *interval(c, key, "diff", result, "delta"))
        if cell == FAR:
            lines.append(r"\midrule")
    return name, c, lines


def synthetic_exact(r):
    name = "exact-support-synthetic"
    c = Cells(name)
    lines = tab("rrrrrrr", r"$k$ & Outcomes & P & F20 & S & S$-$F20 (pp) & S$-$P (pp)")
    for cell, tag in ((FAR, "Dominant excluded (FAR)"), (OVERLAP, "Matched score laws (OVERLAP)")):
        witness = r.get(cell, "descriptive", "C_k1", "HX-S")
        n = number_count(c, cell, "blocks", witness.used, witness.locator)
        lines.append(block_title(7, f"{tag}: {n} blocks per entry"))
        for k in range(1, 10):
            ep = f"C_k{k}"
            key = f"{cell}/{ep}"
            records = [r.get(cell, "descriptive", ep, m) for m in METHODS]
            den = {a.data["denominator"] for a in records}
            if len(den) != 1:
                raise ValueError(f"Exact-support outcomes have different denominators {key}")
            count = number_count(c, key, "outcomes", den.pop(), records[0].locator, "outcomes")
            effects = [r.get(cell, "descriptive", ep, "HX-S", m) for m in ("HX-F", "HX-P")]
            if any(rec.used != witness.used for rec in records + effects):
                raise ValueError(f"Support blocks changed in {key}; use per-row counts")
            vals = [num(c, key, arm, rec) for arm, rec in zip(METHODS.values(), records)]
            pairs = [interval(c, key, f"S-{METHODS[m]}", effect, "delta", stack=True)
                     for m, effect in zip(("HX-F", "HX-P"), effects)]
            entry(lines, k, count, *vals, *pairs)
        if cell == FAR:
            lines.append(r"\midrule")
    return name, c, lines


def real_exact(r, ns):
    name = f"cifar10h-exact-k-{ns[0]}-{ns[-1]}"
    c = Cells(name)
    lines = [r"\begin{tabular}{@{}rrrrrrrr@{}}", r"\toprule",
             rf"& & \multicolumn{{3}}{{c}}{{$n={ns[0]}$}} & \multicolumn{{3}}{{c}}{{$n={ns[1]}$}}" + END,
             r"\cmidrule(lr){3-5}\cmidrule(lr){6-8}", r"$k$ & Images & P & F20 & S & P & F20 & S" + END,
             r"\midrule"]
    for k in range(1, 11):
        ep = f"C_k{k}"
        records = [(n, m, r.get(f"CIFAR10H-N{n:03d}", "C-REAL", ep, m, dataset="CIFAR10H"))
                   for n in ns for m in METHODS]
        den = {x.data["denominator"] for _, _, x in records}
        if len(den) != 1:
            raise ValueError(f"Exact support has different fixed image denominators: {ep}")
        count = number_count(c, ep, "images", den.pop(), records[0][2].locator, "images")
        vals = [num(c, ep, f"{n}/{m}", src) for n, m, src in records]
        entry(lines, k, count, *vals)
    return name, c, lines


def real_pairs(r, size):
    name = "cifar10h-size-pairs" if size else "cifar10h-coverage-pairs"
    c = Cells(name)
    headers = r"Contrast & Ambient & Boundary" if size else r"Contrast & All & $k=1$ & $k=2$--$3$ & $k\geq4$"
    lines = tab("lrr" if size else "lrrrr", headers)
    endpoints = ("V_I", "V_B") if size else ("C_all", "C_g1", "C_g23", "C_g4plus")
    for n in REAL_NS:
        cell = f"CIFAR10H-N{n:03d}"
        lines.append(block_title(len(endpoints) + 1, f"Calibration $n={n}$"))
        for m in ("HX-P", "HX-F"):
            key = f"{cell}/{m}"
            vals = [interval(c, key, ep, r.get(cell, "C-REAL", ep, "HX-S", m, dataset="CIFAR10H"),
                             "delta", stack=True) for ep in endpoints]
            entry(lines, f"S$-${METHODS[m]}", *vals)
        if n != REAL_NS[-1]:
            lines.append(r"\addlinespace[3pt]")
    return name, c, lines


def probe_sizes(r):
    name = "probe-components"
    c = Cells(name)
    lines = tab("rrrrr", r"$k$ & P & F20 & S & B (diagnostic)")
    for cell, title in ((BLIND, "N099 FAR: boundary-only intervention"),
                        (FAR, "N1599 FAR: dominant excluded"), (OVERLAP, "N1599 OVERLAP: matched scores")):
        lines.append(block_title(5, title))
        for k in range(1, 11):
            ep = f"V_k{k}"
            key = f"{cell}/{ep}"
            vals = [num(c, key, m, r.get(cell, "descriptive", ep, m))
                    for m in (*METHODS, "HX-B") if m != "HX-B" or cell == BLIND]
            entry(lines, k, *vals, *("---",) if cell != BLIND else ())
        if cell != OVERLAP:
            lines.append(r"\midrule")
    return name, c, lines


def shrinkage(r):
    name = "shrinkage"
    c = Cells(name)
    lines = tab("lrr", r"Quantity & F2$-$F20 (pp) & Paired 95\% CI")
    for cell, label in ((FAR, "Dominant excluded (FAR)"), (OVERLAP, "Matched score laws (OVERLAP)")):
        lines.append(block_title(3, label))
        for ep, desc in UNIT.items():
            if ep == "C_all":
                continue
            src = r.get(cell, "C-SHRINK", ep, "HX-F2", "HX-F")
            entry(lines, desc, *interval(c, f"{cell}/{ep}", "difference", src, "delta"))
        if cell == FAR:
            lines.append(r"\midrule")
    return name, c, lines


def direct_checks(r):
    name = "transport-checks"
    c = Cells(name)
    lines = tab("lrr", r"Method & Direct$-$reweighted (pp) & Paired 95\% CI")
    for cell, label in ((BLIND, "FAR, $n=99$"), (COVER, "FAR, $n=399$"),
                        (FAR, "FAR, $n=1599$"), (OVERLAP, "OVERLAP, $n=1599$")):
        lines.append(block_title(3, label))
        for m, label in METHODS.items():
            src = r.get(cell, "C-TRANSPORT", "D_direct_vs_affine", m)
            entry(lines, label, *interval(c, f"{cell}/{m}", "difference", src, "delta"))
        if cell != OVERLAP:
            lines.append(r"\midrule")
    return name, c, lines


def cutoff_summary(r):
    name = "cutoff-summary"
    c = Cells(name)
    rows = {(v["cell"], v["method"], v["key"]): v for v in r.csv("cutoff_summary.csv") if v["phase"] == r.phase}
    lines = tab("llrrrrrr", r"Method & Cutoff & Blocks & Cal. labels & Overflow & At max & Multi-tie & Exact full")
    for cell, label in ((BLIND, "FAR, $n=99$"), (COVER, "FAR, $n=399$"), (FAR, "FAR, $n=1599$"),
                        (OVERLAP, "OVERLAP, $n=1599$")):
        lines.append(block_title(8, label))
        arms = [("HX-S", "1", "S"), ("HX-F", "pool", "F20")]
        if cell in (FAR, OVERLAP):
            arms.append(("HX-F2", "pool", "F2"))
        if cell == BLIND:
            arms.append(("HX-B", "1", "B"))
        for m, g, label in arms:
            v = rows[cell, m, g]
            key = f"{cell}/{m}/{g}"
            loc = f"results/cutoff_summary.csv#{r.phase}/{key}"
            def put(k):
                unit = "calibration outcomes" if k.endswith("_cal_n") else "independent blocks"
                return number_count(c, key, k, v[k], loc, unit)
            entry(lines, label, "Boundary" if g == "1" else "Pooled", put("n_blocks"),
                  f'{put("min_cal_n")}--{put("max_cal_n")}', put("overflow"), put("finite_at_cal_max"),
                  put("finite_multitie"), put("finite_q1_exact_full"))
        if cell != OVERLAP:
            lines.append(r"\midrule")
    return name, c, lines


def overflow_components(r):
    name = "overflow-components"
    c = Cells(name)
    source = r.csv("decomposition.csv")
    lines = tab("llrrr", r"State & Method & Blocks & Conditional size (\%) & Contribution (\%)")
    for cell, title, methods in ((BLIND, "N099 FAR", ("HX-B", "HX-S")),
                                 (COVER, "N399 FAR", ("HX-S",)),
                                 (FAR, "N1599 FAR", ("HX-F", "HX-S")),
                                 (OVERLAP, "N1599 OVERLAP", ("HX-F", "HX-S"))):
        lines.append(block_title(5, title))
        for m in methods:
            rr = [v for v in source if (v["phase"], v["cell"], v["method"], v["endpoint"]) ==
                  (r.phase, cell, m, "V_B")]
            n = {int(x["n_total"]) for x in rr}
            if len(n) != 1 or sum(int(x["n_blocks"]) for x in rr) not in n:
                raise ValueError(f"Incomplete overflow partition {cell}/{m}")
            total = r.get(cell, "descriptive", "V_B", m)
            if abs(sum(float(x["contribution"]) for x in rr) - total.point) > 5e-12:
                raise ValueError(f"Overflow contributions do not recover the all-block mean {cell}/{m}")
            aliases = {"finite": "Finite", "overflow": "Overflow", "finite-saturated-q1": "Finite, $q=1$"}
            for v in rr:
                key = f'{cell}/{m}/{v["state"]}'
                loc = f"results/decomposition.csv#{r.phase}/{key}/V_B"
                count = number_count(c, key, "blocks", v["n_blocks"], loc)
                out = []
                for col in ("conditional_mean", "contribution"):
                    rate = finite(v[col]); status = "undefined" if rate is None else "observed"
                    n_used = int(v["n_defined"]) if col == "conditional_mean" else int(v["n_total"])
                    n_plan = int(v["n_blocks"]) if col == "conditional_mean" else n_used
                    row = dict(value=rate, status=status, locator=loc, used=n_used, planned=n_plan,
                               note="no contributing blocks in class" if rate is None else "")
                    out.append(c.put(key, col, row, "rate"))
                entry(lines, aliases[v["state"]], METHODS.get(m, "B"), count, *out)
        if cell != OVERLAP:
            lines.append(r"\midrule")
    return name, c, lines


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--results", type=Path, required=True)
    p.add_argument("--revision", required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--skills", type=Path, help="run bundled numeric checker if supplied")
    args = p.parse_args()
    r = Results(args.results, args.revision)
    exports = [choice_intervals(r), synthetic_exact(r), real_exact(r, REAL_NS[:2]), real_exact(r, REAL_NS[2:]),
               real_pairs(r, False), real_pairs(r, True), probe_sizes(r), shrinkage(r), direct_checks(r), cutoff_summary(r),
               overflow_components(r)]
    out = args.out / "tables"
    out.mkdir(parents=True, exist_ok=True)
    checks = {}
    with tempfile.TemporaryDirectory() as tmp:
        for name, cells, lines in exports:
            tex = "\n".join(lines + [r"\bottomrule", r"\end{tabular}"]) + "\n"
            (out / f"{name}.tex").write_text(tex)
            cells.write(out)
            if args.skills:
                for digits, source in cells.canonical.items():
                    if not source:
                        continue
                    q = Path(tmp) / "expected.csv"
                    with q.open("w", encoding="utf-8", newline="") as f:
                        writer = csv.DictWriter(f, fieldnames=list(source[0]))
                        writer.writeheader()
                        writer.writerows(source)
                    script = args.skills / "figtab-table-and-release/scripts/audit_cells.py"
                    checks[f"{name}/{digits}"] = run(script, q, out / f"{name}-cells-{digits}.csv", "--digits", digits)
    ledger = args.out / "ledgers"
    ledger.mkdir(parents=True, exist_ok=True)
    (ledger / "appendix-audit.json").write_text(json.dumps(dict(source=r.source(), checks=checks), indent=2) + "\n")


if __name__ == "__main__":
    main()
