"""Render vector figures and appendix tables from checked analysis summaries."""
import argparse
import csv
import json
from math import isclose
from pathlib import Path

import mechanism
import public
from public import Estimate
from tables import LONG_METHOD_NAMES, ResultCase, ResultRow, _estimate, escape, number, write_block, write_results


PUBLIC = ("forest", "galaxies")
SYNTHETIC = ("perfect", "near_balanced", "near_one_way", "near_rare", "moderate",
             "uninformative", "reversed")
N_PUBLIC, N_SYNTHETIC = (16, 32, 64, 128), (16, 64, 128)
FIGURE_SYNTHETIC_N = 16  # Small-audit mechanism view, fixed before inspecting results.
PDF_OPTIONS = dict(width_in=5.5, min_type_pt=9.0)
DISPLAY_TO_ANALYSIS = {"priority": "priority", "centered": "centered",
                       "disagreement": "disagreement", "ppi": "ppi_raw"}


def read_csv(path, *key_fields):
    rows = {}
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if not set(key_fields) <= set(reader.fieldnames or ()):
            raise ValueError(f"Invalid CSV (check Git LFS checkout): {path}")
        for row in reader:
            keys = tuple(row[key] for key in key_fields)
            key = keys if len(keys) > 1 else keys[0]
            if key in rows:
                raise ValueError(f"Duplicate row {key}: {path}")
            rows[key] = row
    if not rows:
        raise ValueError(f"Empty CSV: {path}")
    return rows


def estimate(row, field):
    return Estimate(*(float(row[field + suffix]) for suffix in ("", "_lo", "_hi")))


def same_cell(cell, row):
    fields = ("cell_id", "cohort", "cohort_name", "study", "n", "M", "reps", "estimation")
    if any(row[key] != cell[key] for key in fields):
        raise ValueError(f"Joined mismatched cells: {cell['cell_id']} vs {row['cell_id']}")


def format_interval(row, field, digits=2):
    if not row[field]:
        return r"\textemdash{}"
    if not row[field + "_lo"]:
        return _estimate(float(row[field]), None, digits)
    return _estimate(float(row[field]), estimate(row, field), digits)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def generate(source: Path, out: Path, followup: Path) -> None:
    cells = read_csv(source / "cells.csv", "cell_id")
    methods = read_csv(source / "methods.csv", "cell_id", "method")
    paired = read_csv(source / "paired.csv", "cell_id", "method")
    arms = read_csv(source / "arms.csv", "cell_id", "method", "arm")
    rare = read_csv(source / "rare_counts.csv", "cell_id", "method", "rare_audit_count")
    public_ids = [f"{name}-n{n}" for name in PUBLIC for n in N_PUBLIC]
    synthetic_ids = [f"{name}-n{n}" for name in SYNTHETIC for n in N_SYNTHETIC]
    all_ids = public_ids + synthetic_ids
    core = set(LONG_METHOD_NAMES)
    require(set(cells) == set(all_ids), "Registered cohort/budget grid changed")
    require(set(methods) == {(cid, m) for cid in all_ids for m in core}, "Method grid changed")
    require(set(paired) == {(cid, m) for cid in all_ids for m in core - {"priority"}},
            "Paired reference grid changed")
    cases, public_views, mechanism_views = {}, [], []
    design_rows, clean_rows, arm_rows, rare_rows = [], [], [], []
    groups_recorded = set()

    for cid in all_ids:
        cell = cells[cid]
        cohort, name = cell["cohort"], cell["cohort_name"]
        M, n, R, clean = (int(cell[k]) for k in ("M", "n", "reps", "clean_count"))
        require(cell["estimation"] == "monte_carlo" and R == (8000 if cid in public_ids else 4000)
                and clean + int(cell["dirty_count"]) == R
                and isclose(clean / R, float(cell["clean_fraction"]), abs_tol=1e-12),
                f"Expected full registered repetitions and consistent counts: {cid}")
        name_tex = escape(name)
        if cohort not in groups_recorded:
            groups_recorded.add(cohort)
            design_rows.append((name_tex, str(M), cell["M0"], cell["M1"], cell["FN"], cell["FP"],
                                number(100 * float(cell["truth"])),
                                number(100 * float(cell["disagreement_fraction"]))))

        results, coverage, gain = [], {}, {}
        for method in LONG_METHOD_NAMES:
            row = methods[cid, method]
            same_cell(cell, row)
            expected = {"C)": "exact_conditional", "M)": "exact_marginal", "A)": "wald"}
            require(row["validity_class"] == expected[LONG_METHOD_NAMES[method][-2:]],
                    f"Validity class mismatch: {cid}, {method}")
            cov = coverage[method] = estimate(row, "coverage")
            require(isclose(cov.value, int(row["covered_count"]) / R, abs_tol=1e-12),
                    f"Coverage and denominator disagree: {cid}, {method}")
            pair = None
            width = float(row["mean_width"])
            if method != "priority":
                pr = paired[cid, method]
                same_cell(cell, pr)
                pair = gain[method] = estimate(pr, "gain")
                require(pr["priority_method"] == "priority" and isclose(
                    width - float(methods[cid, "priority"]["mean_width"]), pair.value, abs_tol=1e-12),
                    f"Invalid comparison or sign: {cid}, {method}")
            results.append(ResultRow(method, width, cov.value, cov,
                                     pair.value if pair else None, pair,
                                     int(row["zero_width_count"]), int(row["fallback_count"])))
        cases[cid] = ResultCase(name, M, n, R, results)

        a, b = (arms[cid, "centered", arm] for arm in ("clean", "dirty"))
        for row, count in ((a, clean), (b, R - clean)):
            same_cell(cell, row)
            require(int(row["arm_count"]) == count, f"Arm denominator mismatch: {cid}")
        clean_term, dirty_term = (float(row["contribution"]) for row in (a, b))
        total = gain["centered"]
        view = mechanism.Decomposition(name, n, clean / R, clean_term, dirty_term, total.value, total)
        if cid in public_ids:
            public_views.append(public.AuditCell(name, M, n, R, clean,
                {k: coverage[v] for k, v in DISPLAY_TO_ANALYSIS.items()},
                {k: gain[DISPLAY_TO_ANALYSIS[k]] for k in public.COMPARATORS}))
        elif n == FIGURE_SYNTHETIC_N:
            mechanism_views.append(view)

        expected = float(cell["clean_probability_exact"])
        clean_exact = r"\(<0.001\)" if 0 < expected < .00001 else number(100 * expected, 3)
        clean_rows.append((name_tex, str(n), f"{clean:,} / {R:,}",
                           format_interval(cell, "clean_fraction"), clean_exact))
        arm_rows.append((name_tex, str(n), format_interval(a, "contribution"),
                         format_interval(b, "contribution"), _estimate(total.value, total, 2)))
        zero_priority, zero_centered = (rare[cid, tag, "0"] for tag in ("priority", "centered"))
        k = int(cell["rare_unaudited_count"])
        for row in (zero_priority, zero_centered):
            same_cell(cell, row)
            require(int(row["group_count"]) == k and row["rare_stratum"] == cell["rare_stratum"],
                    f"Unaudited-stratum denominator mismatch: {cid}")
        sign = {"hard_positive": "+", "hard_negative": "-"}[cell["rare_stratum"]]
        rare_rows.append((name_tex, str(n), rf"\({sign}\) / {cell['rare_stratum_size']}",
                          f"{k:,} / {R:,}", format_interval(zero_priority, "coverage"),
                          format_interval(zero_centered, "coverage")))

    for file, render, views in (("public.pdf", public.render, public_views),
                                ("synthetic.pdf", mechanism.render, mechanism_views)):
        smallest = render(views, out / file, **PDF_OPTIONS)
        print(f"{file}: minimum text {smallest:.2f} PDF pt at 5.5 in")

    write_results([cases[cid] for cid in public_ids], out / "public-results.tex",
                  title="Full public-cohort comparisons", label="tab:public-results")
    write_results([cases[cid] for cid in synthetic_ids], out / "synthetic-results.tex",
                  title="Full synthetic-cohort comparisons", label="tab:synthetic-results")
    title = "Fixed cohort composition"
    write_block(out / "cohorts.tex", title, "tab:cohorts",
                title + ". Hard predictions form two strata (sizes $M_0,M_1$). FN and FP count "
                "false negatives and false positives in the whole cohort, used for evaluation only.",
                ["Cohort", "$M$", "$M_0$", "$M_1$", "FN", "FP", "Truth (\\%)", "Error (\\%)"], design_rows)
    title = "Clean audits by cohort and budget"
    write_block(out / "clean-counts.tex", title, "tab:clean-counts",
                title + ". Observed frequencies have pointwise binomial 95\\% Monte Carlo intervals. "
                "The exact column uses the zero-disagreement probability under simple random sampling "
                "without replacement (no Monte Carlo error).",
                ["Cohort", "$n$", "Clean / total", "Observed (\\%)", "Exact (\\%)"], clean_rows)
    title = "Decomposition against centered exact"
    write_block(out / "arm-results.tex", title, "tab:arm-results",
                title + ". Entries are unconditional outcome-weighted width differences in prevalence "
                "percentage points (reference minus priority), with pointwise paired 95\\% Monte Carlo "
                "intervals. Clean and dirty contributions sum to the total before rounding. An empty arm "
                "contributes zero to the sampled contrast, not necessarily zero in the population of audits.",
                ["Cohort", "$n$", "Clean", "Dirty", "Total"], arm_rows)
    title = "Audits missing the smaller prediction stratum"
    write_block(out / "rare-zero.tex", title, "tab:rare-zero",
                title + ". Prediction sign ($+$ or $-$) and size identify the smaller stratum "
                "(negative in ties). Coverage is the observed percentage among these audits with pointwise "
                "95\\% binomial Monte Carlo intervals; a dash denotes no such draws. Full realized audit "
                r"counts and all methods are in \texttt{analysis/results/rare\_counts.csv}.",
                ["Cohort", "$n$", "Stratum", "Missing / total", "Priority cov.", "Centered cov."], rare_rows)

    v = json.loads((source / "validation.json").read_text())
    title = "Clean width at proportional realized audit sizes"
    scaling_rows = [(str(x["M"]), str(x["n"]), number(100 * x["sample_fraction"], 3),
                     number(x["priority_n_width"], 3), number(x["disagreement_n_width"], 3))
                    for x in v["scaling"]["sequence"]]
    write_block(out / "scaling.tex", title, "tab:clean-scaling",
                title + ". Deterministic check, not a Monte Carlo estimate. The cohort is balanced, "
                "$M=n^2$, $M_0=M_1=M/2$, and $m_0=m_1=n/2$. Both products approach $2\\log 20$. ",
                ["$M$", "$n$", "Audit fraction (\\%)", "$n$ times priority width", "$n$ times disagreement width"],
                scaling_rows)

    followup_rows = read_csv(followup, "cell_id", "method")
    fs = []
    for cid in all_ids:
        priority = followup_rows[cid, "priority"]
        ref = followup_rows[cid, "conditional_disagreement"]
        require(all(r["phase"] == "2" and all(r[k] == cells[cid][k] for k in ("n", "M", "reps"))
                    for r in (priority, ref)), f"Not a matched phase-2 follow-up: {cid}")
        fs.append((escape(cases[cid].cohort), str(cases[cid].n), format_interval(priority, "coverage"),
                   format_interval(ref, "coverage"), format_interval(ref, "gain_vs_priority", 3)))
    title = "Post-registration same-floor comparator"
    write_block(out / "same-floor.tex", title, "tab:same-floor",
                title + ". Fresh paired audits of the same fixed cohorts and budgets, separate from "
                "the registered run (8,000 draws per public cell, 4,000 per synthetic cell). "
                "Coverage in percent. Width difference is conditional disagreement minus clean priority "
                "in prevalence percentage points. Brackets give pointwise 95\\% Monte Carlo intervals.",
                ["Cohort", "$n$", "Priority cov.", "Cond. disag. cov.", "$\\Delta$ width"], fs)
    order = ("cohorts", "clean-counts", "public-results", "synthetic-results", "arm-results",
             "rare-zero", "same-floor", "scaling")
    (out / "tables.tex").write_text("% Main manuscript appendix include; run from repository root.\n" +
                                   "".join(rf"\input{{exhibits/{name}}}" + "\n" for name in order))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("analysis/results"))
    parser.add_argument("--followup", type=Path, default=Path("analysis/followup_results/followup.csv"))
    parser.add_argument("--out", type=Path, default=Path("exhibits"))
    args = parser.parse_args()
    generate(args.source, args.out, args.followup)


if __name__ == "__main__":
    main()
