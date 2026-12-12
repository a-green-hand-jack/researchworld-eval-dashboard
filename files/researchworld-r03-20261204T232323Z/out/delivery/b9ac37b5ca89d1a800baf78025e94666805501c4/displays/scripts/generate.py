#!/usr/bin/env python3
"""Generate manuscript display assets from the experiment owner's canonical outputs."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from check_figure_type import audit
from style import MINIMUM_TEX_PT, TEXT_WIDTH_BP
from tables import table_body
from views import (
    BudgetPoint, Effect, draw_budget, draw_controlled_curves, draw_effects, draw_gain, format_nonzero_point,
    format_point,
)


COHORTS = {
    "mteb": ("Publisher blocked", "Publisher-blocked gain", 4),
    "oll": ("Reported-base group blocked", "Base-group-blocked gain", 2),
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def points(value):
    return float(value) * 100


def text_points(value):
    return format_nonzero_point(points(value))


def effect(label, value, bounds):
    lo, hi = map(points, bounds) if bounds is not None else (None, None)
    return Effect(label, points(value), lo, hi)


def estimate_interval(value, bounds):
    endpoint = f" [{', '.join(text_points(v) for v in bounds)}]" if bounds is not None else ""
    return text_points(value) + endpoint


def close(expected, actual, label):
    if not np.isclose(expected, actual, atol=1e-10, rtol=0):
        raise ValueError(f"{label}: canonical exports disagree ({expected!r} vs {actual!r})")


def verify_pdf(path, *labels):
    messages, violations = audit(path, 1, MINIMUM_TEX_PT, TEXT_WIDTH_BP, None, list(labels))
    if violations:
        raise ValueError(f"{' '.join(messages)}: {violations}")


def load_summary(root):
    summary = pd.read_csv(root / "summary.csv")
    key = ["scheme", "operational", "method", "k"]
    indexed = summary.set_index(key).sort_index()
    if not indexed.index.is_unique:
        raise ValueError("summary has nonunique scheme/protocol/method/budget keys")
    return indexed


def portability(which, source, dest, summary, primary):
    blocked_label, gain_label, k = COHORTS[which]
    ks = sorted(summary.loc[("row", False, "pooled"), :].index)
    if not ks or ks[0] != 0 or k not in ks:
        raise ValueError(f"{which}: missing locked budgets")
    absolute = {
        (scheme, selector): summary.loc[(scheme, False, selector), :].loc[ks]
        for scheme in ("row", "blocked") for selector in ("random", "pooled")
    }
    expected_rows = absolute["row", "pooled"][["groups", "rows"]]
    for arm, arm_rows in absolute.items():
        if not arm_rows[["groups", "rows"]].equals(expected_rows):
            raise ValueError(f"{which} {arm}: counted support differs across common-target arms")
        if int(arm_rows.loc[k, "groups"]) != primary["n_groups"]:
            raise ValueError(f"{which} {arm}: effect/absolute group counts differ")
    row = primary["h1_row"]
    blocked = primary["h1_blocked"]
    for scheme, value in (("row", row), ("blocked", blocked)):
        close(absolute[scheme, "random"].loc[k, "mae"] - absolute[scheme, "pooled"].loc[k, "mae"], value, scheme)
    close(row - blocked, primary["h1_interaction"], "interaction")
    fig = dest / "figures" / f"{which}-portability.pdf"
    effects = [
        effect("Row-held-out gain", row, primary["h1_row_ci"]),
        effect(gain_label, blocked, primary["h1_blocked_ci"]),
        effect("Row minus blocked gain", primary["h1_interaction"], primary["h1_ci"]),
    ]
    draw_effects(effects, fig, xlabel="Group-macro MAE difference (points)", practical_margin=1)
    verify_pdf(fig, "Group-macro MAE difference (points)", *(e.label for e in effects))
    curves = dest / "figures" / f"{which}-controlled-curves.pdf"
    draw_controlled_curves(ks, {arm: data.mae * 100 for arm, data in absolute.items()},
                           curves, blocked_label=blocked_label)
    verify_pdf(curves, "Random", "Pooled", "Attempted tasks, k", blocked_label, "Group-macro MAE (points)")
    rows = []
    for scheme, scheme_label in (("row", "Row held out"), ("blocked", blocked_label)):
        for selector in ("random", "pooled"):
            info = absolute[scheme, selector].loc[k]
            rows.append((scheme_label, selector.capitalize(), text_points(info.mae), format_point(info.returned)))
    table_body(dest / "tables" / f"{which}-portability-absolute.tex", "llrr",
               ("Outer split", "Panel", "MAE (points)", "Probes returned"), rows)

    # This is overlap in the proxy labels used in the fit, never verified siblings.
    overlap_path = source / "sibling_primary.json"
    if overlap_path.exists():
        overlap = read_json(overlap_path)
        table_body(dest / "tables" / f"{which}-proxy-overlap.tex", "lrrr",
                   ("Analysis set", "Rows", "Groups", "Interaction [interval]"), [
            ("All scored", str(int(expected_rows.loc[k, "rows"])), str(primary["n_groups"]),
             estimate_interval(primary["h1_interaction"], primary["h1_ci"])),
            ("Row-fit proxy overlap", str(overlap["proxy_sibling_rows"]), str(overlap["proxy_sibling_groups"]),
             estimate_interval(overlap["interaction"], overlap["ci"])),
        ])


def selectors(which, source, dest, summary, primary):
    k = COHORTS[which][2]
    q = summary.loc[("blocked", False), :]
    rows = []
    for method, budget, label in (
        ("pooled", 0, "No probes"), ("random", k, "Random"),
        ("pooled", k, "Pooled variance"), ("mean", k, "Group cross-fit (mean)"),
        ("tail", k, "Group cross-fit (tail-weighted)"),
    ):
        v = q.loc[(method, budget)]
        rows.append((label, text_points(v.mae), text_points(v.tail_mae), format_point(v.returned)))
    close(q.loc[("mean", k)].mae - q.loc[("tail", k)].mae,
          primary["h2_mean_minus_tail"], "mean minus tail macro MAE")
    close(q.loc[("mean", k)].tail_mae - q.loc[("tail", k)].tail_mae,
          primary["h2_absolute_tail_difference"], "mean minus tail absolute upper quartile")
    table_body(dest / "tables" / f"{which}-selector-loss.tex", "lrrr",
               ("Panel", "Macro MAE", "Worst-quarter MAE", "Probes returned"), rows)

    matched = read_json(source / "matched_primary.json")
    if matched["groups"] != primary["n_groups"]:
        raise ValueError(f"{which}: matched-group and primary contrasts have different support")
    table_body(dest / "tables" / f"{which}-selector-contrast.tex", "lrr",
               ("Historical selector contrast", "Macro MAE", "Worst-quarter MAE"), [
        ("Row minus group mean (matched)", estimate_interval(matched["row_minus_group"], matched["ci"]), "—"),
        ("Mean minus tail (group cross-fit)",
         estimate_interval(primary["h2_mean_minus_tail"], primary["h2_ci"]),
         estimate_interval(primary["h2_absolute_tail_difference"], primary["h2_absolute_tail_ci"])),
    ])


def comparator_group_losses(cases, arm):
    """Match the analysis comparator reducers; do not export per-group losses."""
    cells = cases.assign(ae=(cases.truth - cases.prediction).abs())
    if not np.isfinite(cells.ae).all():
        raise ValueError("nonfinite comparator case loss")
    row_keys = [arm, "group", "row"]
    rotation = cells.groupby(row_keys + ["rotation"], as_index=False).ae.mean()
    rows = rotation.groupby(row_keys, as_index=False).ae.mean()
    return rows.groupby([arm, "group"], as_index=False).ae.mean()


def selector_baselines(which, source, dest, summary, reconstructed):
    k = COHORTS[which][2]
    key = ["fold", "rotation", "row", "group", "task"]
    columns = key + ["truth"]
    cases = pd.read_parquet(reconstructed / "selector_cases.parquet", columns=columns + ["method", "prediction"])
    groups = comparator_group_losses(cases, "method") if which == "oll" else pd.read_csv(source / "selector_families.csv")
    reference = pd.read_parquet(reconstructed / "cases_blocked.parquet", columns=columns,
                                filters=[("operational", "=", False), ("method", "=", "pooled"), ("k", "=", k)])
    reference = reference.sort_values(key).reset_index(drop=True)
    q = summary.loc[("blocked", False), :]
    rows = [(label, text_points(q.loc[(method, budget), "mae"])) for method, budget, label in (
        ("pooled", 0, "No probes"), ("random", k, "Random"), ("pooled", k, "Pooled variance"),
    )]
    for method, label in (("centrality", "Correlation centrality"), ("correlation_cover", "Correlation coverage")):
        v = groups[groups.method == method]
        alt = cases.loc[cases.method == method, columns].sort_values(key).reset_index(drop=True)
        if not reference.equals(alt) or v.group.nunique() != len(v) or len(v) != q.loc[("pooled", k), "groups"]:
            raise ValueError(f"{which}: {method} comparator does not use the fixed scored cohort")
        rows.append((label, text_points(v.ae.mean())))
    table_body(dest / "tables" / f"{which}-selector-baselines.tex", "lr", ("Panel", "Macro MAE (points)"), rows)


def probe_ablation(source, dest):
    ablated = read_json(source / "probe_ablation.json")
    arms = ablated["family_macro_mae"]
    rows = [("All four probes returned", text_points(arms["full"]), "—")]
    for condition, label in (("random_two", "Keep two random positions"), ("drop_first_two", "Keep last two positions")):
        result = ablated[condition + "_minus_full"]
        close(arms[condition] - arms["full"], result["mean"], label)
        rows.append((label, text_points(arms[condition]), estimate_interval(result["mean"], result["ci"])))
    table_body(dest / "tables" / "mteb-probe-ablation.tex", "lrr",
               ("Input scores supplied", "Macro MAE", "Increase [interval]"), rows)


def gain(which, source, dest):
    groups = pd.read_csv(source / "gain_families.csv").set_index("group")
    if not groups.index.is_unique:
        raise ValueError("gain group labels must be unique")
    fields = ["fitted_gain", "observed_gain", "alignment", "cost"]
    a = groups[fields] * 100**2  # gain on the displayed score scale is in squared points
    if not np.isfinite(a.to_numpy()).all() or (a[["fitted_gain", "cost"]] < 0).any().any():
        raise ValueError("nonfinite gain or negative nonnegative component")
    if not np.allclose(a.observed_gain, a.alignment - a.cost, atol=1e-6, rtol=0):
        raise ValueError("realized gain identity failed in the published group summaries")
    fig = dest / "figures" / f"{which}-marginal-gain.pdf"
    draw_gain(a.fitted_gain, a.observed_gain, fig)
    verify_pdf(fig, "Realized gain (points²)", "Fitted variance reduction (points²)")
    v = a.mean()
    table_body(dest / "tables" / f"{which}-gain-components.tex", "rrrrr",
               ("Groups", "Fitted", "Realized", "Alignment", "Update cost"),
               [(str(len(a)), *(format_point(v[field]) for field in fields))])


def budget(which, source, dest, summary):
    q = summary.loc[("blocked", True, "tail"), :]
    band = pd.read_csv(source / "budget_band.csv").set_index("k").sort_index()
    lock = read_json(source / "budget_band.json")
    if not band.index.equals(q.index) or not q.groups.equals(band.families):
        raise ValueError(f"{which}: band and operational summary differ in tested budgets/support")
    if (lock["method"], lock["scheme"]) != ("tail", "blocked"):
        raise ValueError(f"{which}: unexpected policy for simultaneous band")
    for tolerance in (.02, .05):
        expected = next((int(k) for k, v in band.iterrows() if v.simultaneous_upper_95 <= tolerance), None)
        if expected != lock["crossings"][str(tolerance)]:
            raise ValueError(f"{which}: exported band and unrounded qualification differ at {tolerance}")
    residual = pd.read_csv(source / "residual_comparison_summary.csv").set_index("k").sort_index()
    if not residual.index.equals(q.index) or not residual[["groups", "rows"]].equals(q[["groups", "rows"]]):
        raise ValueError(f"{which}: matched no-query summary differs in tested budgets or scored rows/groups")
    xy = []
    reference_rows = []
    for k, v in q.iterrows():
        close(band.loc[k, "mae"], v.mae, f"operational MAE at {k}")
        panel = residual.loc[k, "actual_mae"]
        base = residual.loc[k, "zero_mae"]
        upper = band.loc[k, "simultaneous_upper_95"]
        close(panel, v.mae, f"operational matched-case MAE at {k}")
        xy.append(BudgetPoint(int(k), points(panel), points(upper), points(base)))
        reference_rows.append((str(k), text_points(panel), text_points(upper), text_points(base), text_points(base - panel)))
    fig = dest / "figures" / f"{which}-operational-budget.pdf"
    draw_budget(xy, fig, tolerances=(2., 5.))
    verify_pdf(fig, "Panel MAE", "Attempted tasks, k", "Group-macro MAE (points)", "Simultaneous upper bound",
               "No query, same targets")
    table_body(dest / "tables" / f"{which}-budget-reference.tex", "rrrrr",
               ("k", "Panel MAE", "Upper limit", "Matched no-query MAE", "No query minus panel"), reference_rows)
    case_source = source / "cases_blocked.parquet"
    case_key = ["k", "fold", "rotation", "row", "group", "task"]
    d = pd.read_parquet(case_source, filters=[("operational", "=", True), ("method", "=", "tail")], columns=case_key)
    joined = pd.read_parquet(source / "residual_comparison_cases.parquet", columns=case_key)
    if not d.sort_values(case_key).reset_index(drop=True).equals(joined.sort_values(case_key).reset_index(drop=True)):
        raise ValueError(f"{which}: the residual reference does not cover the exact operational case keys")
    cell = d.groupby("k", observed=True).agg(rows=("row", "nunique"), groups=("group", "nunique"),
                                           target_cells=("task", "size"), task_units=("task", "nunique"))
    rows = []
    for k, v in q.iterrows():
        obs = cell.loc[k]
        if (obs.rows != v.rows or obs.groups != v.groups or obs.target_cells != residual.loc[k, "cells"]
                or d[d.k == k].duplicated(["row", "task"]).any()):
            raise ValueError(f"{case_source}: k={k} case support disagrees with the summary")
        rows.append((str(k), text_points(v.mae), text_points(v.tail_mae), format_point(v.returned),
                     str(obs.task_units), f"{obs.target_cells:,}", str(obs.rows), str(obs.groups)))
    table_body(dest / "tables" / f"{which}-budget-support.tex", "rrrrrrrr",
               ("k", "Macro MAE", "Worst-quarter MAE", "Probes returned", "Tasks", "Cells", "Rows", "Groups"), rows)


OPERATIONAL_POLICIES = {
    "pooled": "Pooled variance", "random": "Random", "mean": "Group mean", "tail": "Group tail",
}


def operational_policy_paths(which, source, dest, summary):
    """Descriptive blocked paths alone: each row's own residual cells, no thresholds."""
    q = pd.read_csv(source / "operational_policy_summary.csv").set_index(["policy", "k"]).sort_index()
    expected = summary.loc[("blocked", True)].sort_index()
    if not q.index.is_unique or not q.index.equals(expected.index):
        raise ValueError(f"{which}: operational policy keys disagree with the canonical replay")
    if set(q.index.get_level_values("policy")) != set(OPERATIONAL_POLICIES):
        raise ValueError(f"{which}: unexpected operational policy roster")
    for field in ("mae", "returned", "rows", "groups"):
        if not np.allclose(q[field], expected[field], atol=1e-10, rtol=0):
            raise ValueError(f"{which}: operational policy {field} disagrees with the canonical replay")
    res = pd.read_csv(source / "residual_comparison_summary.csv").set_index("k").sort_index()
    tail = q.loc["tail"]
    for field, other in (("mae", "actual_mae"), ("zero_mae", "zero_mae"), ("mean_draw_cells", "cells")):
        if not tail.index.equals(res.index) or not np.allclose(tail[field], res[other], atol=1e-10, rtol=0):
            raise ValueError(f"{which}: operational tail {field} disagrees with exact-residual exports")
    task_support = pd.read_csv(source / "operational_policy_task_support.csv")
    counts = task_support.groupby(["policy", "k"]).mean_cells_per_draw.sum()
    if (task_support.duplicated(["policy", "k", "task"]).any() or not counts.index.equals(q.index)
            or not np.allclose(counts, q.mean_draw_cells, atol=1e-8, rtol=0)):
        raise ValueError(f"{which}: average per-draw task records do not sum to the policy support")

    def count_range(lo, hi):
        return f"{lo:,}" if lo == hi else f"{lo:,}–{hi:,}"

    zero = q.xs(0, level="k")
    if not np.allclose(zero.zero_mae, zero.mae.iloc[0]) or not np.allclose(zero.mae, zero.zero_mae):
        raise ValueError(f"{which}: zero-query references disagree at budget zero")
    if zero.nunique().gt(1).any():
        raise ValueError(f"{which}: budget-zero supports or summaries differ by policy")
    rows = []
    for policy, label in OPERATIONAL_POLICIES.items():
        for k, v in q.loc[policy].iterrows():
            if k == 0 and policy != "pooled":
                continue
            cells = f"{v.mean_draw_cells:,.1f}" if v.mean_draw_cells % 1 else f"{v.mean_draw_cells:,.0f}"
            rows.append(("All" if k == 0 else label, str(k), text_points(v.mae), text_points(v.zero_mae),
                         format_point(v.returned), cells, count_range(int(v.min_draw_rows), int(v.max_draw_rows)),
                         count_range(int(v.min_draw_groups), int(v.max_draw_groups))))
    table_body(dest / "tables" / f"{which}-operational-policy-paths.tex", "lrrrrrrr",
               ("Policy", "k", "Panel MAE", "No-query MAE", "Returned", "Cells", "Rows", "Groups"), rows)
    if which == "oll":
        oll_operational_task_composition(source, dest, q)


def oll_operational_task_composition(source, dest, q):
    tasks = pd.read_csv(source / "tasks.csv").task.tolist()
    picked = pd.read_csv(source / "operational_policy_panel_support.csv")
    if picked.duplicated(["policy", "k", "task_name"]).any() or not set(picked.task_name).issubset(tasks):
        raise ValueError("OLL composition has duplicate or unknown attempted tasks")
    rows = []
    for k in sorted({COHORTS["oll"][2], q.index.get_level_values("k").max()}):
        for policy, label in OPERATIONAL_POLICIES.items():
            v = picked[(picked.policy == policy) & (picked.k == k)].set_index("task_name")
            totals = v.fit_draws.unique()
            if len(totals) != 1 or v.selected_fit_draws.sum() != k * totals[0]:
                raise ValueError(f"{policy}, k={k}: attempted-task counts do not sum to the number of attempts")
            counts = v.selected_fit_draws.reindex(tasks, fill_value=0)
            if not counts.between(0, totals[0]).all():
                raise ValueError(f"{policy}, k={k}: invalid attempted-task frequency")
            rows.append((str(k), label, str(totals[0]), *(str(n) for n in counts)))
    table_body(dest / "tables" / "oll-operational-task-composition.tex", "rl" + "r" * (len(tasks) + 1),
               ("k", "Policy", "Instances", *tasks), rows)


def roster(which, source, dest):
    model = pd.read_csv(source / "rows.csv")
    task = pd.read_csv(source / "tasks.csv")
    if model.row.duplicated().any() or task.task.duplicated().any() or model.observed.sum() != task.observed.sum():
        raise ValueError(f"{which}: inconsistent row and task roster summaries")
    obs = int(model.observed.sum())
    n, t = len(model), len(task)
    table_body(dest / "tables" / f"{which}-retained-roster.tex", "rrrrr",
               ("Model rows", "Blocking groups", "Task units", "Observed cells", "Coverage"), [
        (str(n), str(model.group.nunique()), str(t), f"{obs:,}", f"{100 * obs / (n * t):.1f}%"),
    ])


def ridge(which, source, dest, summary, reconstructed):
    k = COHORTS[which][2]
    table_rows = []
    key = ["fold", "rotation", "row", "group", "task"]
    cols = key + ["returned", "truth"]
    ridge_cases = pd.read_parquet(reconstructed / "ridge_cases.parquet", columns=cols + ["panel", "prediction"])
    g = comparator_group_losses(ridge_cases, "panel") if which == "oll" else pd.read_csv(source / "ridge_families.csv")
    for method, label in (("pooled", "Pooled variance"), ("tail", "Group cross-fit (tail-weighted)")):
        fixed = pd.read_parquet(reconstructed / "cases_blocked.parquet", columns=cols,
                                filters=[("operational", "=", False), ("method", "=", method), ("k", "=", k)])
        alt = ridge_cases.loc[ridge_cases.panel == method, cols]
        # Verify identical scored-case keys, truths, and returned counts.
        if not fixed.sort_values(key).reset_index(drop=True).equals(alt.sort_values(key).reset_index(drop=True)):
            raise ValueError(f"{which}: ridge and covariance do not have identical {method} cases")
        arm = summary.loc[("blocked", False, method, k)]
        rg = g[g.panel == method]
        if rg.group.nunique() != len(rg) or len(rg) != arm.groups:
            raise ValueError(f"{which}: ridge group counts differ on the {method} panel")
        reg = rg.ae.mean()
        table_rows.append((label, text_points(arm.mae), text_points(reg), text_points(arm.mae - reg)))
    table_body(dest / "tables" / f"{which}-same-panel-decoders.tex", "lrrr",
               ("Fixed panel", "Covariance MAE", "Ridge MAE", "Cov. minus ridge"), table_rows)


def metric_audit(source, dest):
    signatures = pd.read_csv(source / "metric_audit_summary.csv", keep_default_na=False)
    task = pd.read_csv(source / "tasks.csv").set_index("task").observed
    observed = signatures.groupby("task").n.sum().sort_index()
    if not observed.index.equals(task.sort_index().index) or not np.array_equal(observed, task.sort_index()):
        raise ValueError("audited metric signatures do not cover exactly the retained tasks and observed cells")
    inventory = pd.read_csv(source / "task_inventory.csv", keep_default_na=False).set_index("task").sort_index()
    if not inventory.index.is_unique or not inventory.n.equals(observed):
        raise ValueError("task inventory does not match the retained observation counts")
    metrics = {"ndcg_at_10": "nDCG@10", "v_measure": "V-measure", "accuracy": "Accuracy", "f1": "F1",
               "cosine_spearman": "Cosine-based Spearman"}
    counts = {}
    for task_id, entries in signatures.groupby("task"):
        common = set.intersection(*(set(item.split("|")) - {""} for item in entries.matching_numeric_keys))
        inv = inventory.loc[task_id]
        if sorted(common) != sorted(set(inv.numeric_key_common_to_all.split("|")) - {""}):
            raise ValueError(f"{task_id}: inventory and raw signatures disagree on the common key")
        label = ", ".join(metrics.get(k, k) for k in sorted(common)) if common else "No common key"
        versions = len(set(inv.evaluator_versions.split("|")) - {""})
        languages = len(set(inv.languages_seen.split("|")) - {""})
        counts.setdefault(label, []).append((int(inv.n), versions, languages))

    def count_range(values):
        low, high = min(values), max(values)
        return str(low) if low == high else f"{low}–{high}"

    rows = []
    for key, entries in sorted(counts.items(), key=lambda item: (-len(item[1]), item[0])):
        cells, versions, languages = zip(*entries, strict=True)
        rows.append((key, str(len(entries)), f"{sum(cells):,}", count_range(versions), count_range(languages)))
    table_body(dest / "tables" / "mteb-metric-signatures.tex", "lrrrr",
               ("Common numeric key", "Task units", "Observed cells", "Version tags/unit", "Language tags/unit"), rows)


def sensitivity(which, source, dest):
    link = read_json(source / "linked_primary.json")
    linked_cases = pd.read_parquet(source / "linked_cases.parquet", columns=["row"])
    scopes = [
        ("Linked model subset", linked_cases.row.nunique(), link["all"]),
        ("Row-fit linked overlap", link["sibling_available_rows"], link["sibling_available"]),
    ]
    rows = [(label, f"{n:,}", f"{v['groups']:,}", estimate_interval(v["interaction"], v["ci"]))
            for label, n, v in scopes]
    if which == "mteb":
        version = read_json(source / "version_primary.json")
        version_cases = pd.read_parquet(source / "version_cases.parquet", columns=["row"])
        rows.append((f"Evaluator tag {version['version']}", f"{version_cases.row.nunique():,}",
                     str(version["paired_groups"]), estimate_interval(version["interaction"], version["ci"])))
    table_body(dest / "tables" / f"{which}-split-sensitivity.tex", "lrrr",
               ("Analysis set", "Scored rows", "Groups", "Interaction [interval]"), rows)


def mteb_acquisition(source, dest, summary, primary):
    g = read_json(source / "paired_gain_contrast.json")
    q = summary.loc[("blocked", False), "mae"]
    k = COHORTS["mteb"][2]
    acquire = q.loc[("pooled", 0)] - q.loc[("random", k)]
    select = q.loc[("random", k)] - q.loc[("pooled", k)]
    if g["groups"] != primary["n_groups"]:
        raise ValueError("acquisition and primary split contrasts disagree on the support")
    close(acquire, g["zero_minus_random"]["mean"], "acquisition gain")
    close(select, g["random_minus_pooled"]["mean"], "selection gain")
    close(acquire - select, g["difference"]["mean"], "acquisition minus selection gain")
    rows = [(label, estimate_interval(g[key]["mean"], g[key]["ci"])) for key, label in (
        ("zero_minus_random", "No queries minus random"),
        ("random_minus_pooled", "Random minus pooled"),
        ("difference", "Acquisition gain minus selection gain"),
    )]
    table_body(dest / "tables" / "mteb-acquisition-contrasts.tex", "lr",
               ("Blocked common-target contrast", "MAE difference [interval]"), rows)
    sources = [("20261204 (primary)", primary)]
    sources.extend((p.parent.name.split("_", 1)[1], read_json(p)) for p in sorted(source.glob("seed_*/primary.json")))
    rows = [(label, str(v["n_groups"]), text_points(v["h1_row"]), text_points(v["h1_blocked"]),
             estimate_interval(v["h1_interaction"], v["h1_ci"])) for label, v in sources]
    table_body(dest / "tables" / "mteb-seed-sensitivity.tex", "lrrrr",
               ("Split/partition seed", "Groups", "Row gain", "Blocked gain", "Interaction [interval]"), rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment-root", type=Path, default=Path("experiments"))
    parser.add_argument("--display-root", type=Path, default=Path("displays"))
    parser.add_argument("--oll-reconstructed", type=Path, help="private OLL case directory from reconstruct_oll.py")
    parser.add_argument("--operational-only", action="store_true", help="render just the descriptive full-roster tables")
    parser.add_argument("cohort", choices=COHORTS, nargs="+", help="separate pinned cohorts to render")
    args = parser.parse_args()
    if not args.operational_only and "oll" in args.cohort and not (
        args.oll_reconstructed and args.oll_reconstructed.is_dir()
    ):
        parser.error("OLL comparator tables need --oll-reconstructed; see displays/README.md")
    for which in args.cohort:
        source = args.experiment_root / "outputs" / which
        reconstructed = args.oll_reconstructed if which == "oll" else source
        summary = load_summary(source)
        operational_policy_paths(which, source, args.display_root, summary)
        if args.operational_only:
            continue
        primary = read_json(source / "primary.json")
        portability(which, source, args.display_root, summary, primary)
        selectors(which, source, args.display_root, summary, primary)
        selector_baselines(which, source, args.display_root, summary, reconstructed)
        budget(which, source, args.display_root, summary)
        roster(which, source, args.display_root)
        if which == "mteb":
            gain(which, source, args.display_root)
        ridge(which, source, args.display_root, summary, reconstructed)
        if which == "mteb" and (source / "metric_audit_summary.csv").exists():
            metric_audit(source, args.display_root)
            probe_ablation(source, args.display_root)
        sensitivity(which, source, args.display_root)
        if which == "mteb":
            mteb_acquisition(source, args.display_root, summary, primary)


if __name__ == "__main__":
    main()
