"""Generate paper displays from the audited analysis CSVs; no refitting or resampling.

From the delivery root: python3 -m presentation.build --results analysis/results
"""

import argparse
import csv
from hashlib import sha256
from pathlib import Path

from .blocked_table import AbsoluteRow, Estimate, PairedRow, _label, render_blocked_table
from .budget import BudgetPoint, ModelRetentionGate, render_budget
from .gain import GainTrace, render_gain
from .portability import CommonCurve, render_portability


POINTS = "score_points_0_to_100"


def num(row, key):
    v = row[key]
    return float(v) if v != "" else None


def count(row, key):
    n = num(row, key)
    if n is None or n < 0 or n != int(n):
        raise ValueError(f"expected whole nonnegative {key}: {row}")
    return int(n)


def subset(rows, **key):
    return [r for r in rows if all(r[k] == str(v) for k, v in key.items())]


def one(rows, **key):
    match = subset(rows, **key)
    if len(match) != 1:
        raise ValueError(f"expected one row for {key}, got {len(match)}")
    return match[0]


def require_unit(row, unit):
    if row["units"] != unit:
        raise ValueError(f"unrecognized units {row['units']!r}, expected {unit!r}")


def estimate(row, keys=("estimate", "lo", "hi"), *, descriptive=False):
    value, low, high = (num(row, k) for k in keys)
    if descriptive:
        return Estimate(value, descriptive=value is not None)
    return Estimate(value, low, high)


POLICIES = (
    ("mean", "cov", "No probes"), ("median", "median", "Task median"),
    ("random", "cov", "Random"), ("pooled", "cov", "Pooled"),
    ("singleton", "cov", "Singleton"), ("diverse", "cov", "Diversified"),
    ("row_mean", "cov", "Row-mean"), ("family_mean", "cov", "Family-mean"),
    ("family_tail", "cov", "Family-tail"),
    *((p, d, label) for p, label in (("pooled", "Pooled"), ("family_tail", "Family-tail"))
      for d in ("rank1", "factor", "ridge")),
)
DECODERS = {"cov": "Covariance", "median": "Median", "rank1": "Rank one", "factor": "Low rank", "ridge": "Ridge"}
MAIN_LEVELS = (0, 1, 2, 3, 6, 7, 8, 11, 14)

CONTRASTS = (
    ("P_empty_vs_tail", "No probes vs. family-tail"),
    ("P_median_vs_tail", "Task median vs. family-tail"),
    ("P_random_vs_tail", "Random vs. family-tail"),
    ("P_pooled_vs_tail", "Pooled vs. family-tail"),
    ("H2_validation", "Row-mean vs. family-mean"),
    ("H2_tail", "Family-mean vs. family-tail"),
    ("C_pooled_cov_vs_ridge", "Pooled: covariance vs. ridge"),
    ("C_family_tail_cov_vs_ridge", "Family-tail: covariance vs. ridge"),
)
EXTRA_CONTRASTS = tuple(
    (f"C_{p}_cov_vs_{d}", f"{name}: covariance vs. {DECODERS[d].lower()}")
    for d in ("rank1", "factor") for p, name in (("pooled", "Pooled"), ("family_tail", "Family-tail"))
) + tuple((f"C_pooled_vs_tail_{d}", f"Pooled vs. family-tail ({DECODERS[d].lower()})")
          for d in ("rank1", "factor", "ridge"))


def contrast_row(con, ds, k, label, metric="mae", scope="all"):
    r = one(con, dataset=ds, k=k, contrast=label, scope=scope, metric=metric)
    if r["status"] != "no_cases":
        require_unit(r, POINTS)
    return r


def contrast_value(r):
    return estimate(r, descriptive=r["status"] == "descriptive_small_tail")


def absolute(curves, ds, k, panel, dec, label):
    budget = 0 if panel in {"mean", "median"} else k
    row = one(curves, dataset=ds, protocol="common", regime="blocked", policy=panel, decoder=dec, k=budget)
    require_unit(row, POINTS)
    tail = estimate(row, ("absolute_tail_mae", "absolute_tail_lo", "absolute_tail_hi"),
                    descriptive=row["tail_status"] == "descriptive_small_tail")
    return AbsoluteRow(label, DECODERS[dec], budget, estimate(row, ("mae", "mae_lo", "mae_hi")), tail,
                       count(row, "family_n"))


def comparison(curves, con, ds, k, *, full=False):
    spec = POLICIES if full else [POLICIES[i] for i in MAIN_LEVELS]
    levels = [absolute(curves, ds, k, *row) for row in spec]
    labels = CONTRASTS + EXTRA_CONTRASTS if full else CONTRASTS
    pairs = []
    for key, name in labels:
        m = contrast_row(con, ds, k, key)
        t = contrast_row(con, ds, k, key, "absolute_tail_mae")
        n = count(m, "family_n")
        if n != count(t, "family_n"):
            raise ValueError(f"mismatched mean/tail family count for {key}")
        pairs.append(PairedRow(name, contrast_value(m), contrast_value(t), n))
    return levels, pairs


def portability(curves, con, dest):
    common = subset(curves, dataset="mteb", protocol="common", regime="blocked", decoder="cov")
    zero = one(common, policy="mean", k=0)
    ks = [0] + sorted(count(r, "k") for r in subset(common, policy="pooled"))
    cs = []
    for policy, pretty in (("random", "Random"), ("pooled", "Pooled"),
                           ("family_tail", "Family-tail"), ("diverse", "Diversified")):
        chosen = [zero] + [one(common, policy=policy, k=k) for k in ks[1:]]
        if any(r["target_cell_events"] != zero["target_cell_events"] for r in chosen):
            raise ValueError("common-target curve denominator differs from k=0")
        for r in chosen:
            require_unit(r, POINTS)
        cs.append(CommonCurve(pretty, [num(r, "mae") for r in chosen]))
    gain = [contrast_value(contrast_row(con, "mteb", 4, "H1_" + key))
            for key in ("row", "blocked", "interaction")]
    render_portability(ks, cs, locked_k=4, matched_row_gain=gain[0], blocked_gain=gain[1],
                       interaction=gain[2], output=dest)


def operational(bdata, composition, ds):
    selected = sorted(subset(bdata, dataset=ds, protocol="budget", regime="blocked", policy="family_tail", decoder="cov"),
                      key=lambda r: count(r, "k"))
    if not selected:
        raise ValueError(f"missing operational evidence for {ds}")
    points = []
    for r in selected:
        require_unit(r, POINTS)
        k = count(r, "k")
        task_rows = subset(composition, dataset=ds, regime="blocked", k=k)
        if not task_rows or len({t["task"] for t in task_rows}) != len(task_rows):
            raise ValueError(f"missing or duplicated task composition at {ds} k={k}")
        events = sum(count(t, "target_cell_events") for t in task_rows)
        if events != count(r, "target_cell_events"):
            raise ValueError(f"composition and operational target counts do not reconcile at {ds} k={k}")
        tasks = sum(count(t, "target_cell_events") > 0 for t in task_rows)
        points.append(BudgetPoint(k, num(r, "mae"), num(r, "matched_empty_mae"), num(r, "simultaneous_upper_95"),
                                  events, count(r, "scorable_rows"), count(r, "family_n"), tasks))
    return selected, points


def table(dest, headers, rows, *, spec):
    """Plain generated 9 pt booktabs tabular. Cells are already escaped/formatted."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    content = [r"\begingroup\small", r"\begin{tabular}{@{}" + spec + r"@{}}", r"\toprule",
               " & ".join(headers) + r" \\", r"\midrule"]
    for row in rows:
        if len(row) != len(headers):
            raise ValueError(f"ragged row in {dest}: {row}")
        content.append(" & ".join(map(str, row)) + r" \\")
    content += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
    dest.write_text("\n".join(content) + "\n", encoding="utf-8")


def cell(value):
    return Estimate(value).latex()


def operational_table(rows, points, dest, *, descriptive=False):
    if descriptive:
        table(dest, ("$k$", "Panel MAE", "No-probe MAE", "Tail MAE", "Target events", "Tasks", "Groups"),
              ((p.k, cell(p.mae), cell(p.matched_no_query_mae), cell(num(r, "absolute_tail_mae")),
                f"{p.scored_cells:,}", p.scored_tasks, p.scored_families) for r, p in zip(rows, points, strict=True)),
              spec="rrrrrrr")
        return
    table(dest, ("$k$", "Target events", "Tasks", "Groups", "Model events", "Probes returned", "Tail MAE"),
          ((p.k, f"{p.scored_cells:,}", p.scored_tasks, p.scored_families,
            f"{count(r, 'scorable_row_events')}/{count(r, 'eligible_row_events')}",
            cell(num(r, "returned_mean")), cell(num(r, "absolute_tail_mae")))
           for r, p in zip(rows, points, strict=True)), spec="rrrrrrr")


def gain_display(gdata, fig, tab):
    # Match the main diagnostic scope: pooled 3 -> 4, both fit regimes, same complete-return cases within a regime.
    result = []
    audit = []
    for scheme, label in (("row", "Matched row"), ("blocked", "Lineage-blocked")):
        keys = ("predicted_gain", "realized_gain", "alignment", "update_cost", "forecast_minus_realized")
        selected = [one(gdata, dataset="mteb", regime=scheme, k=4, metric=key) for key in keys]
        for r in selected:
            require_unit(r, "score_points_squared")
        result.append(GainTrace(label, *(estimate(r) for r in selected[:4])))
        r = selected[-1]
        audit.append((_label(label), estimate(r).latex(signed=True), count(r, "family_n"), count(r, "row_n"),
                      f"{count(r, 'target_cell_events'):,}", count(r, "families_negative_realized")))
    render_gain(result, k=4, unit="score-points-squared", output=fig)
    table(tab, ("Fit", "Fitted minus realized", "Groups", "Models", "Target events", "Negative groups"), audit, spec="lrrrrr")


def cohort_table(data, dest):
    c = lambda ds, scope, key: count(one(data, dataset=ds, scope=scope, quantity=key), "count")
    def both(label, key):
        return (label, *(f"{c(ds, 'scoring_cohort', key):,}" for ds in ("mteb", "oll")))
    dash = r"\textemdash{}"
    rows = [
        ("Archive model directories", f"{c('mteb', 'catalogue', 'catalogue_model_directories'):,}", dash),
        ("Archive model/version pairs", f"{c('mteb', 'catalogue', 'catalogue_model_revisions'):,}", dash),
        ("Source leaderboard rows", dash, f"{c('oll', 'catalogue', 'source_rows'):,}"),
        ("Named English v2 endpoints", c("mteb", "catalogue", "prespecified_tasks"), dash),
        ("Matching files for those endpoints", f"{c('mteb', 'catalogue', 'roster_files'):,}", dash),
        ("Valid files before model/version resolution", f"{c('mteb', 'catalogue', 'valid_cells'):,}", dash),
        ("Excluded: merge or opaque merged root", dash, f"{c('oll', 'row_audit', 'merge_or_opaque_merge_lineage'):,}"),
        ("Excluded: unresolved root", dash, f"{c('oll', 'row_audit', 'unresolved_root'):,}"),
        ("Excluded: duplicate name or revision", dash, f"{c('oll', 'row_audit', 'duplicate_model_or_checkpoint'):,}"),
        *[both(label, key) for label, key in (("Retained models", "rows"), ("Retained endpoints", "tasks"),
          ("Blocking groups", "families"), ("Observed model--task cells", "observed_cells"),
          ("Possible model--task cells", "possible_cells"), ("Largest blocking group (models)", "largest_group_rows"),
          ("Fewest recorded endpoints per model", "min_labels_per_row"))],
        ("Direct evidence rows (MTEB only)", c("mteb", "scoring_cohort", "verified_rows"), dash),
        ("Proxy evidence rows (MTEB only)", c("mteb", "scoring_cohort", "proxy_rows"), dash),
    ]
    table(dest, ("Quantity", "MTEB English", "OLL v2"), rows, spec="lrr")


def h1_audit(support, con, dest, sens):
    rows = []
    for scope, name in (("all", "Full cohort"), ("row_fit_verified_sibling", "Sibling slice")):
        for regime, pretty in (("row", "row"), ("blocked", "blocked")):
            for method in ("random", "pooled"):
                r = one(support, dataset="mteb", k=4, scope=scope, regime=regime, policy=method)
                rows.append((_label(f"{name}, {pretty}, {method}"), count(r, "families"), count(r, "rows"),
                            f"{count(r, 'target_cell_events'):,}", f"{100*num(r, 'verified_sibling_row_event_fraction'):.1f}",
                            cell(num(r, "available_probes")), cell(num(r, "pair_support_attempted"))))
    table(dest, ("Regime and panel", "Groups", "Models", "Target events", r"Sibling \%", "Returned", "Pair support"),
          rows, spec="lrrrrrr")
    grid = (
        ("mteb", "all", "MTEB primary"), ("mteb", "row_fit_verified_sibling", "Row fit has exact sibling"),
        ("mteb_verified", "all", "Direct-evidence rows"), ("mteb_broad", "all", "Broader blocks"),
        ("mteb_unknown_block", "all", "One joint unknown block"), ("mteb_logged_version", "all", "Version logged"),
        ("mteb_related_tasks", "all", "Related tasks partitioned together"), ("mteb_dense", "all", "Dense subset"),
        ("oll", "all", "OLL known-root cohort"), ("oll_broad", "all", "OLL broader blocks"),
    )
    rows = []
    for ds, scope, name in grid:
        k = 2 if ds.startswith("oll") else 4
        r = contrast_row(con, ds, k, "H1_interaction", scope=scope)
        rows.append((_label(name), k, contrast_value(r).latex(signed=True), count(r, "family_n"), count(r, "row_n")))
    table(sens, ("Scoring population", "$k$", "Row minus blocked gain", "Groups", "Models"), rows, spec="lrrrr")


def dense_table(curves, dest):
    entries = (("common", "All returned"), ("dense_independent", "Independent removal"),
               ("dense_structured", "Task-ordered removal"))
    rows = []
    for protocol, name in entries:
        for panel, label in (("pooled", "Pooled"), ("family_tail", "Family-tail")):
            r = one(curves, dataset="mteb_dense", protocol=protocol, regime="blocked", policy=panel, decoder="cov", k=4)
            require_unit(r, POINTS)
            rows.append((_label(name), label, estimate(r, ("mae", "mae_lo", "mae_hi")).latex(),
                         cell(num(r, "returned_mean")), f"{count(r, 'target_cell_events'):,}"))
    if len({row[-1] for row in rows}) != 1:
        raise ValueError("dense dropout comparison must score the same targets")
    table(dest, ("Probe returns", "Panel", "MAE", "Probes returned", "Target events"), rows, spec="llrrr")


def synthetic_table(data, dest):
    entries = (("stationary", "Stationary"), ("last_probe_direction_reversal", "Direction reversal"))
    rows = []
    for scenario, label in entries:
        rr = {k: one(data, distribution=scenario, avail="all", metric=k)
              for k in ("forecast_gain", "realized_gain", "signed_alignment", "squared_cost")}
        g = rr["realized_gain"]
        if any(count(r, "reps") != count(g, "reps") for r in rr.values()):
            raise ValueError("synthetic gain terms have mismatched replication support")
        rows.append((label, count(g, "reps"), cell(num(rr["forecast_gain"], "estimate")),
                     estimate(g, ("estimate", "replication_p025", "replication_p975")).latex(signed=True),
                     cell(num(rr["signed_alignment"], "estimate")), cell(num(rr["squared_cost"], "estimate"))))
    table(dest, ("Simulated setting", "Runs", "Fitted gain", "Held-out gain", "Alignment", "Update cost"),
          rows, spec="lrrrrr")


def overlap_table(data, dest):
    rows = []
    for ds, name, k in (("mteb", "MTEB", 4), ("oll", "OLL v2", 2)):
        for ref, label in (("pooled", "pooled"), ("family_mean", "family-mean")):
            r = one(data, dataset=ds, protocol="common", regime="blocked", diagnostic="post_lock_panel_overlap",
                    k=k, reference=ref, proposal="family_tail", decoder="cov")
            attempted = f"{count(r, 'identical_attempted_sets')}/{count(r, 'fit_rotation_events')}"
            changed = f"{100*num(r, 'q_changed_returned'):.1f}"
            diff = estimate(r, ("changed_subset_signed_points", "changed_subset_signed_lo", "changed_subset_signed_hi"))
            absolute = estimate(r, ("changed_subset_mean_abs_points", "changed_subset_mean_abs_lo", "changed_subset_mean_abs_hi"))
            rows.append((_label(f"{name}: {label}"), k, attempted, changed, diff.latex(signed=True), absolute.latex()))
    table(dest, ("Cohort: reference", "$k$", r"\shortstack{Same attempted\\sets}", r"\shortstack{Changed\\input (\%)}",
                 r"\shortstack{Signed\\change}", r"\shortstack{Absolute\\change}"), rows, spec="lrrrrr")


def generate(results, out):
    digests = {}

    def load(name, index="dataset"):
        path = results / (name + ".csv")
        with path.open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        if not rows or not rows[0].get(index):
            raise ValueError(f"missing tabular evidence in {path}; hydrate LFS if applicable")
        digests[path.name] = sha256(path.read_bytes()).hexdigest()
        return rows

    figs, tabs = out / "figures", out / "tables"
    curves, con = load("curves"), load("contrasts")
    portability(curves, con, figs / "portability.pdf")
    for name, ds, k, full in (("blocked-comparison", "mteb", 4, False),
                               ("blocked-comparison-full", "mteb", 4, True), ("oll-scope", "oll", 2, False)):
        levels, comparisons = comparison(curves, con, ds, k, full=full)
        if ds == "oll":
            for key, title in (("row", "Random vs. pooled (row)"), ("blocked", "Random vs. pooled (blocked)"),
                               ("interaction", "Row minus blocked gain")):
                r = contrast_row(con, ds, k, "H1_" + key)
                comparisons.append(PairedRow(title, contrast_value(r), Estimate(None), count(r, "family_n")))
        render_blocked_table(levels, comparisons, tabs / (name + ".tex"))

    bdata, composition = load("budget"), load("budget_task_composition")
    rows, points = operational(bdata, composition, "mteb")
    if any(r["budget_role"] != "prespecified_MTEB" for r in rows):
        raise ValueError("F3 must use the prespecified MTEB operational panel")
    threshold, = {num(r, "min_scorable_row_fraction") for r in rows}
    for r in rows:
        numer, denom = count(r, "scorable_row_events"), count(r, "eligible_row_events")
        if not denom or abs(numer/denom - num(r, "scorable_row_fraction")) > 1e-9:
            raise ValueError(f"inconsistent model-event coverage at k={r['k']}")
    gate = ModelRetentionGate([num(r, "scorable_row_fraction") for r in rows], threshold)
    thresholds = load("budget_thresholds")
    decisions = [one(thresholds, dataset="mteb", tolerance_points=eps) for eps in (2, 5)]
    passing = [count(d, "qualifying_tested_k") for d in decisions if d["qualifying_tested_k"]]
    render_budget(points, figs / "operational-budget.pdf", model_gate=gate, qualifying_budgets=passing)
    operational_table(rows, points, tabs / "operational-support.tex")
    rows, points = operational(bdata, composition, "oll")
    operational_table(rows, points, tabs / "oll-operational.tex", descriptive=True)
    gain_display(load("gain"), figs / "gain-diagnostic.pdf", tabs / "gain-audit.tex")
    cohort_table(load("data_audit"), tabs / "cohorts.tex")
    h1_audit(load("h1_support"), con, tabs / "portability-support.tex", tabs / "portability-sensitivity.tex")
    dense_table(curves, tabs / "dense-mask-audit.tex")
    synthetic_table(load("synthetic", index="distribution"), tabs / "synthetic-controls.tex")
    overlap_table(load("panel_overlap"), tabs / "panel-overlap.tex")
    (out / "input-sha256.txt").write_text("".join(f"{h}  {name}\n" for name, h in sorted(digests.items())), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=Path("analysis/results"))
    parser.add_argument("--output", type=Path, default=Path("presentation"))
    a = parser.parse_args()
    generate(a.results, a.output)


if __name__ == "__main__":
    main()
