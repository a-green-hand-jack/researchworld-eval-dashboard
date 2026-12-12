"""Render checked ordinal and random-selection controls plus linkage coverage."""

import argparse
from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path

from budget_table import anchor_keys
from primary_exhibits import COHORTS, PANELS, pp

END = r" \\"


def counts(value):
    return f"{value:,}"


def begin(spec, header):
    return [r"% Requires booktabs. Center without resizing.", r"\begingroup\small\setlength{\tabcolsep}{3pt}",
            r"\begin{tabular}{" + spec + "}", r"\toprule", *header]


def segment(heading, width):
    return [r"\midrule", rf"\multicolumn{{{width}}}{{@{{}}l}}{{{heading}}}" + END]


def finish(lines, out):
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join([*lines, r"\bottomrule", r"\end{tabular}%", r"\endgroup", ""]), encoding="utf-8")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def keyed(records, key):
    out = {}
    for row in records:
        k = key(row)
        if k in out:
            raise ValueError(f"duplicate key {k}")
        out[k] = row
    return out


def borda_table(results, out):
    codes = ["".join(c) for c in product("WL", repeat=3)]
    rows = begin(r"@{}rrrrrrrrrrr@{}", ["$k$ & $c$ (pp) & " + " & ".join(codes) + " & U" + END])
    for panel, label in PANELS.items():
        source = read(results / f"controls/{panel}-borda.json")
        n = source["paired_n"]
        if n != source["top20_union_n"] - source["baseline_tied_or_first_excluded_n"]:
            raise ValueError(f"{panel}: Borda target cohort counts mismatch")
        rows.extend(segment(rf"\textbf{{{label}}}, {counts(n)} paired targets, {counts(source['field_n'])} eligible", 11))
        recs = keyed(source["grid"], lambda r: (r["k"], F(str(r["cap_pp"]))))
        for k, c in anchor_keys(source["m"]):
            row = recs[k, c]
            ct = row["counts"]
            if n != row["n"] or sum(ct.values()) != n or not all(code in codes or "U" in code for code in ct):
                raise ValueError(f"{panel}: joint Borda counts do not partition the paired cohort")
            line = [k, c, *(ct.get(code, 0) for code in codes), sum(v for s, v in ct.items() if "U" in s)]
            rows.append(" & ".join(map(counts, line)) + END)
    finish(rows, out)


def random_table(results, out):
    rows = begin(r"@{}rrrrrr@{}", [r"& & \multicolumn{2}{c}{Mean} & \multicolumn{2}{c}{Median}" + END,
                                  r"\cmidrule(lr){3-4}\cmidrule(l){5-6}",
                                  r"$k$ & $c$ (pp) & Opt. wins & Uniform (\%) & Opt. wins & Uniform (\%)" + END])
    for panel, label in PANELS.items():
        source = read(results / f"controls/{panel}-random.json")
        summary = read(results / f"primary/{panel}-summary.json")
        if (source["endpoint"], source["margin_pp"]) != ("margin", summary["margin_pp"]):
            raise ValueError(f"{panel}: unexpected random-selection endpoint")
        recs = keyed(source["results"], lambda r: (r["cohort"], r["k"], F(str(r["cap_pp"])), r["rule"]))
        for cohort, shown in COHORTS.items():
            sub, = [v for v in summary["subsets"] if v["cohort"] == cohort]
            n = sub["n"]
            rows.extend(segment(rf"\textbf{{{label}}}, {shown.lower()} ($n$={counts(n)})", 6))
            for k, c in anchor_keys(summary["m"])[1:]:
                budget, = [v for v in sub["grid"] if (v["k"], v["cap_pp"], v["endpoint"]) == (k, c, "margin")]
                row = [counts(k), counts(c)]
                for key in ("mean", "median"):
                    val = recs[cohort, k, c, key]
                    p = F(val["uniform_rate_exact"])
                    if n != val["n"] or val["optimized_n"] != budget["counts"]["both"] + budget["counts"][f"{key}_only"]:
                        raise ValueError(f"{panel}: random/optimized and primary cohorts/endpoints disagree")
                    if not 0 <= p <= F(val["optimized_n"], n):
                        raise ValueError(f"{panel}: invalid random control probability")
                    shown = pp(str(100 * p))
                    mc = val["mc_census_mean_hoeffding_ci_95"]
                    if mc is not None:
                        shown += " [" + ", ".join(pp(str(F(str(v)) * 100)) for v in mc) + "]"
                    row.extend((counts(val["optimized_n"]), shown))
                rows.append(" & ".join(row) + END)
    finish(rows, out)


def linkage_table(results, out):
    source = read(results / "linkage/hf-bbh-linkage.json")
    records = source["rank_strata"]
    if sum(r["n"] for r in records) != source["eligible_full_n"] or sum(r["linked_n"] for r in records) != source["matched_n"]:
        raise ValueError("bad linkage coverage partition")
    rows = begin(r"@{}lrrr@{}", [r"Original macro-mean rank & Eligible & Linked & Linked (\%)" + END, r"\midrule"])
    for row in records:
        band = f"{row['lo']:,}--{row['hi']:,}"
        n, linked = row["n"], row["linked_n"]
        cells = (band, counts(n), counts(linked), pp(str(F(100 * linked, n))))
        rows.append(" & ".join(cells) + END)
    n, linked = source["eligible_full_n"], source["matched_n"]
    rows.extend([r"\midrule", " & ".join(("All eligible", counts(n), counts(linked), pp(str(F(100 * linked, n))))) + END,
                 r"\midrule", "Original leaders & Eligible & Linked & " + END])
    for rule, leaders in source["full_leaders"].items():
        rows.append(" & ".join((rule.capitalize(), counts(len(leaders)), counts(sum(r["linked"] for r in leaders)), "")) + END)
    finish(rows, out)


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--results", type=Path, default=Path("analysis/results"))
    a.add_argument("--out", type=Path, default=Path("exhibits"))
    args = a.parse_args()
    out = args.out / "tables"
    borda_table(args.results, out / "borda-control.tex")
    random_table(args.results, out / "random-control.tex")
    linkage_table(args.results, out / "linkage-coverage.tex")


if __name__ == "__main__":
    main()
