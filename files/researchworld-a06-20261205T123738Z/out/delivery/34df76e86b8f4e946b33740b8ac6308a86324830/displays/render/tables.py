"""Native LaTeX table fragments; all numbers are formatting of source records."""

import math
from pathlib import Path


def number(value, digits=2, *, scale=1, boundary=None):
    """Format at readable precision without rounding a near-bound across its gate."""
    if value is None or math.isnan(value):
        return r"\textemdash"
    x = scale * value
    if not math.isfinite(x):
        raise ValueError("cannot display infinite table entry")
    references = (0,) if boundary is None else (0, boundary)
    for places in range(digits, 11):
        s = f"{x:,.{places}f}" if x else f"{0:,.{places}f}"
        rounded = float(s.replace(",", ""))
        obscured = [b for b in references if rounded == b and x != b]
        if not obscured:
            # Braces avoid extra inter-symbol spacing after a thousands separator.
            return "$" + s.replace(",", "{,}") + "$"
    ref = obscured[0]
    cmp = "<" if x < ref else ">"
    return f"${cmp}{ref:g}$"


def count(value):
    return f"{int(value):,}"


def table(path, layout, header, body):
    """Write a small ordinary booktabs tabular, with no float, scaling, or caption."""
    lines = [r"\begingroup", r"\small", rf"\begin{{tabular}}{{@{{}}{layout}@{{}}}}", r"\toprule"]
    lines += header + [r"\midrule"] + body + [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
    Path(path).write_text("\n".join(lines) + "\n")


def row(*cells):
    return " & ".join(cells) + r" \\"


def fixed_report(path, by_horizon):
    horizons = sorted(by_horizon)
    first = by_horizon[horizons[0]]
    header = [row("Report", "Reuse", *(f"Fresh {t}" for t in horizons))]
    body = []
    for name, metric in (("Accuracy error (pp)", "accuracy"), ("Gain error (pp)", "gain")):
        body.append(row(rf"\multicolumn{{{2 + len(horizons)}}}{{@{{}}l}}{{\emph{{{name}}}}}"))
        for label, field, digits in (("Mean signed error", "bias", 3), ("Mean absolute error", "mae", 2)):
            body.append(row(label, number(first[f"{metric}_reuse_{field}"], digits, scale=100),
                            *(number(by_horizon[t][f"{metric}_fresh_{field}"], digits, scale=100)
                              for t in horizons)))
    body.append(r"\addlinespace")
    for label, field, scale, reuse in (
        (r"Accuracy coverage (\%)", "fresh_accuracy_coverage", 100, r"\textemdash"),
        ("Accuracy CI width (pp)", "fresh_accuracy_width", 100, r"\textemdash"),
        ("Calls: accuracy only", "fresh_accuracy_calls", 1, "0"),
        ("Calls: score and gain", "fresh_paired_report_calls", 1, "0"),
    ):
        body.append(row(label, reuse, *(number(by_horizon[t][field], scale=scale) for t in horizons)))
    table(path, "l" + "r" * (1 + len(horizons)), header, body)


def efficiency_table(path, rows, *, margin, minimum_power):
    labels = {"audit": "Audit-only betting", "exact_group": "Exact group-look"}
    header = [row("", "", r"\multicolumn{2}{c}{$\Delta$ calls}",
                  r"\multicolumn{2}{c}{$\Delta$ power (pp)}", "Comparator", ""),
              r"\cmidrule(lr){3-4}\cmidrule(lr){5-6}",
              row("Setting", "Comparator policy", "Estimate", "Upper", "Estimate", "Lower",
                  r"Power lower (\%)", "Pass")]
    body = []
    for title, r in rows:
        body.append(row(title, labels[r["baseline"]],
                        number(r["mean_audit_calls_diff"]),
                        number(r["mean_audit_calls_diff_upper"], boundary=0),
                        number(r["power_diff"], scale=100),
                        number(r["power_diff_lower"], scale=100, boundary=-100 * margin),
                        number(r["comparator_power_lower"], scale=100, boundary=100 * minimum_power),
                        "Yes" if r["passes_gate"] else "No"))
    table(path, "llrrrrrc", header, body)


def reversals_tables(naive_path, nested_path, threshold_pairs, nested):
    header = [row("Margin (pp)", "Both adopt", "Search only", "Fresh only", "Neither", "Episodes")]
    body = [row(str(t), count(v[1, 1]), count(v[1, 0]), count(v[0, 1]), count(v[0, 0]), count(v.sum()))
            for t, v in threshold_pairs]
    table(naive_path, "lrrrrr", header, body)
    header = [row("", r"\multicolumn{2}{c}{Search}", r"\multicolumn{3}{c}{Fresh}", "", "", ""),
              r"\cmidrule(lr){2-3}\cmidrule(lr){4-6}",
              row("Menus", "Win", "Tie", "Loss", "Win", "Tie", "Joint", "Fresh change (pp)", "Cases")]
    body = [row(f'{count(r["K_small"])} to {count(r["K_large"])}', count(r["strictly_improves_search"]),
                count(r["search_ties"]), count(r["loses_fresh"]), count(r["wins_fresh"]),
                count(r["ties_fresh"]), count(r["joint_reversals"]), number(r["fresh_change"], scale=100),
                count(r["episode_count"])) for r in nested]
    table(nested_path, "lrrrrrrrr", header, body)


def credit_table(path, rows):
    header = [row("Setting", "Look", "Evidence", "Default", "Support", "Median log credit",
                  r"Credit above 1 (\%)")]
    body = [row(title, count(r["look"]), count(r["evidence_cases"]), count(r["known_default_cases"]),
                count(r["deterministic_support_cases"]), number(r["log_full_to_audit_p50"]),
                number(r["credit_over_one_fraction"], scale=100)) for title, r in rows]
    table(path, "lrrrrrr", header, body)


def controlled_stress_table(path, rows):
    labels = {"audit": "Audit only", "exact_group": "Group exact"}
    header = [row("Setting, $n$", "Alt. / all", "Comparator", r"$\Delta$ calls [95\%]",
                  r"$\Delta$ power (pp) [95\%]", "Lock log credit")]
    body = []
    for title, r, log_credit in rows:
        entries = []
        for metric, scale in (("mean_audit_calls_diff", 1), ("power_diff", 100)):
            center, lo, hi = (number(r[f"{metric}{suffix}"], scale=scale) for suffix in ("", "_lo", "_hi"))
            entries.append(f"{center} [{lo}, {hi}]")
        body.append(row(title, f'{count(r["oracle_alternative"])}/{count(r["episode_count"])}',
                        labels[r["baseline"]], *entries, number(log_credit, digits=3)))
    table(path, "lrlrrr", header, body)


def decision_counts_table(path, rows, labels):
    header = [row("Setting", "Policy", "False / all", "True / alt.", "Abstentions", "Mean calls")]
    body = [row(title, labels[r["method"]],
                f'{count(r["false_certificates"])}/{count(r["episode_count"])}',
                f'{count(r["true_certificates"])}/{count(r["oracle_alternative"])}'
                if r['oracle_alternative'] else r"\textemdash",
                count(r["abstentions"]), number(r["mean_audit_calls"])) for title, r in rows]
    table(path, "llrrrr", header, body)
