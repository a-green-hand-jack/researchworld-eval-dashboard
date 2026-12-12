"""Render stable-target design, task deletion, linked field and effort summaries."""

import argparse
from pathlib import Path

from control_exhibits import END, begin, counts, finish, keyed, read, segment
from primary_exhibits import COHORTS, PANELS, pp, read_keys

DESIGNS = {
    "margin-0p01pp": "Margin 0.01 pp", "margin-1pp": "Margin 1 pp",
    "mean-subject-eval-count-weighted": "Subject-size weighted mean",
    "mean-double-BBH-weight": "Double BBH weight in mean",
    "proportional-headroom": "Proportional headroom",
    "hub-available-only": "Require Hub availability",
    "include-flagged": "Include flagged", "one-per-model-name": "One per model name",
    "raw-score-scale": "Use six raw scores",
}


def comparison_rows(summary, key):
    cohorts = keyed(summary[key], lambda x: x["cohort"])
    if cohorts.keys() != COHORTS.keys():
        raise ValueError("missing or wrong frozen comparison cohorts")
    for rec in cohorts.values():
        n = rec["n_stable_targets"]
        transitions = rec["class_transitions"]
        if any(sum(rec[k].values()) != n for k in ("classes_base_stable", "classes_scenario_stable")):
            raise ValueError("stable class counts have the wrong denominator")
        if sum(r["n"] for r in transitions) != n:
            raise ValueError("transition counts do not partition stable targets")
        for field, keys in (
            ("n_scenario_targets", ("n_entered_from_reference_leaders", "n_entered_absent_from_reference_roster")),
            ("n_base_targets", ("n_exited_missing", "n_exited_leading")),
        ):
            if rec[field] - n != sum(rec[k] for k in keys):
                raise ValueError("transition membership counts do not reconcile")
    return cohorts


def design_table(index, cohort, out):
    rows = begin(r"@{}lrrrrrrr@{}", [r"& & & & & & \multicolumn{2}{c}{Reversals on common targets}" + END,
                                   r"\cmidrule(l){7-8}",
                                   "Scenario & Rivals & Targets & In & Out & Common & Original & Scenario" + END])
    for key, data in index.items():
        label = f"{PANELS[key]}, {COHORTS[cohort].lower()} targets"
        rows.extend(segment(rf"\textbf{{{label}}}", 8))
        for test in data["design"]:
            obj = comparison_rows(test, "comparison")[cohort]
            common = obj["n_stable_targets"]
            n0, n1 = (obj[k] for k in ("n_base_targets", "n_scenario_targets"))
            vs = (test["field_n"], n1, n1 - common, n0 - common, common,
                  obj["classes_base_stable"]["reversal"], obj["classes_scenario_stable"]["reversal"])
            rows.append(" & ".join((DESIGNS[test["scenario"]], *map(counts, vs))) + END)
    finish(rows, out)


def deletion_table(index, out):
    rows = begin(r"@{}llrrrr@{}", [r"& & & & \multicolumn{2}{c}{Reversals on common targets}" + END,
                                  r"\cmidrule(l){5-6}",
                                  "Panel & Cohort & Deletions & Common & Original & Deletion range" + END])
    for key, data in index.items():
        for k, d in data["leave_one_out_common_to_all"].items():
            arr = [v["reversal_n"] for v in d["per_deletion"]]
            limits = (min(arr), max(arr))
            if limits != (d["min_reversal_n"], d["max_reversal_n"]) or len(arr) != len(data["loo"]):
                raise ValueError("inconsistent deletion range")
            common = d["n_common_to_all_deletions"]
            if sum(d["original"].values()) != common:
                raise ValueError("leave-one-out reference denominator differs from scenario support")
            vals = (PANELS[key], COHORTS[k], counts(len(arr)), counts(common), counts(d["original"]["reversal"]),
                    counts(limits[0]) if limits[0] == limits[1] else "--".join(map(counts, limits)))
            rows.append(" & ".join(vals) + END)
    finish(rows, out)


def linkage_contrasts(index, root, out):
    comparisons = keyed(index["hf"]["linked"], lambda r: r["scenario"])
    six, bbh = (comparisons[k] for k in ("linked-six", "linked-bbh"))
    def eligible_ids(tag):
        ledger = read_keys(root / f"sensitivity/hf-linked/{tag}-membership.jsonl.gz")
        return {k for k, row in ledger.items() if row["eligible"]}

    six_ids, bbh_ids = (eligible_ids(r["scenario"]) for r in (six, bbh))
    if six_ids != bbh_ids or len(six_ids) != six["field_n"] or len(bbh_ids) != bbh["field_n"]:
        raise ValueError("linked contrast changed the eligible rivalry roster")
    rows = begin(r"@{}lrrrrrrr@{}", [r"& & & & & & \multicolumn{2}{c}{Reversals on common targets}" + END,
                                   r"\cmidrule(l){7-8}",
                                   "Cohort & From & To & In & Out & Common & From & To" + END])
    groups = (
        (f"Six tasks: full field to linked field ({counts(six['field_n'])} configurations)",
         comparison_rows(six, "comparison")),
        ("Linked field: six adjusted tasks to 24 BBH leaves", comparison_rows(bbh, "vs_linked_six")),
    )
    for title, comparison in groups:
        rows.extend(segment(rf"\textbf{{{title}}}", 8))
        for co, vals in comparison.items():
            common = vals["n_stable_targets"]
            a, b = (vals[x] for x in ("n_base_targets", "n_scenario_targets"))
            data = (a, b, b - common, a - common, common,
                    vals["classes_base_stable"]["reversal"], vals["classes_scenario_stable"]["reversal"])
            rows.append(" & ".join((COHORTS[co], *map(counts, data))) + END)
    finish(rows, out)


def signed(raw):
    return ("$-$" if raw < 0 else "") + pp(str(abs(raw)))


def effort_table(root, out):
    summary = read(root / "primary/effort-extrema.json")
    if summary["endpoint"] != "margin" or summary["margin_aggregate_pp"] != 0.1:
        raise ValueError("effort table expects the primary margin-qualified endpoint")
    rows = begin(r"@{}lrrrrrrr@{}", [r"& & \multicolumn{3}{c}{Least cap at full width (pp)} & "
                                   r"\multicolumn{3}{c}{Least width at 100 pp}" + END,
                                   r"\cmidrule(lr){3-5}\cmidrule(l){6-8}",
                                   r"Cohort & $n$ & Mean & Median & Paired diff. & Mean & Median & Paired diff." + END])
    for key, recs in summary["panels"].items():
        rows.extend(segment(rf"\textbf{{{PANELS[key]}}}", 8))
        for co, row in recs.items():
            if row["n"] != row["both_attainable_n"]:
                raise ValueError("extrema table needs split supports for globally unattainable cases")
            cols = [COHORTS[co], counts(row["n"])]
            for metric, diff in (("min_cap_pp_at_full_width", "min_cap_at_full_width_pp"),
                                 ("min_k_at_cap_100pp", "min_width_at_cap_100pp")):
                for rule in ("mean", "median"):
                    v = row["per_rule"][rule][metric]
                    if v["n"] != row["n"]:
                        raise ValueError("reported paired effort and marginal supports differ")
                    cols.append(pp(str(v["median"])))
                d = row["paired_mean_minus_median"][diff]
                cols.append(signed(d["values"]["median"]))
            rows.append(" & ".join(cols) + END)
    finish(rows, out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--results", type=Path, default=Path("analysis/results"))
    p.add_argument("--out", type=Path, default=Path("exhibits"))
    args = p.parse_args()
    out = args.out / "tables"
    index = read(args.results / "sensitivity/index.json")
    for name in COHORTS:
        design_table(index, name, out / f"design-{name.replace('_','-')}.tex")
    deletion_table(index, out / "task-deletion.tex")
    linkage_contrasts(index, args.results, out / "linked-contrasts.tex")
    effort_table(args.results, out / "effort-extrema.tex")


if __name__ == "__main__":
    main()
