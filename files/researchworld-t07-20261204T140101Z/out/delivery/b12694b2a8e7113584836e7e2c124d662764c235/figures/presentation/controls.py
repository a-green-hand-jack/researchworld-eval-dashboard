"""Matched-control and allocation readouts from the experiment summaries."""
from __future__ import annotations

import json

from .assets import (OPEN, PRIMARY_BUDGET, _table, cell, count, fmt, index, integer, interval, line, numeric,
                     tabular, tex)


# Use the sign from each estimator contrast as implemented in summarize.CONTROLS.
CONTROLS = {
    "core_calibration_cost": ("Paid core vs no core (both corrected)", "audit_core_prop_lambda1", "audit_nocore_source_mean"),
    "nocore_rectification": ("No-core correction vs no-core raw", "audit_nocore_source_mean", "stratified"),
    "estimation_same_acquisitions": ("Tuned audit vs same-item p-IRT", "audit_joint", "pirt_same_items"),
    "power_tuned_vs_0": ("Tuned vs zero power, same items", "audit_joint", "audit_lambda0"),
    "power_tuned_vs_1": ("Tuned vs unit power, same items", "audit_joint", "audit_lambda1"),
    "fine_joint_vs_score": ("Joint vs score-only counts (fine)", "audit_joint", "audit_score"),
    "fine_joint_vs_proportional": ("Joint vs proportional counts (fine)", "audit_joint", "audit_prop"),
    "coarse_joint_vs_score": ("Joint vs score-only counts (coarse)", "audit_coarse_joint", "audit_coarse_score"),
    "coarse_joint_vs_proportional": ("Joint vs proportional counts (coarse)", "audit_coarse_joint", "audit_coarse_prop"),
    "shared_vs_independent": ("Shared vs independent audit draws", "audit_joint", "audit_independent"),
}


def _match_methods(row: dict, contrast: str) -> None:
    _, a, b = CONTROLS[contrast]
    if (row["method_a"], row["method_b"]) != (a, b):
        raise ValueError(f"Mismatched or reversed methods for {contrast}: {row}")


def _range(rows: list[dict], field: str) -> str:
    values = [count(r, field) for r in rows]
    mn, mx = min(values), max(values)
    return str(mn) if mn == mx else f"{mn}--{mx}"


def _slots(records: list[dict], contrast: str, *, budget: int = PRIMARY_BUDGET) -> tuple[str, str]:
    resolution = contrast.partition("_")[0]
    if resolution not in ("fine", "coarse"):
        return (r"\textemdash{}", r"\textemdash{}")
    moved = "moved_joint_score" if contrast.endswith("_score") else "moved_joint_prop"
    selected = [r for r in records if r["regime"] == "publisher" and count(r, "budget") == budget
                and r["resolution"] == resolution]
    if not selected or set(r["benchmark"] for r in selected) != set(OPEN):
        raise ValueError(f"Missing panel allocation data for {contrast}/{budget}")
    index(selected, "benchmark", "fold")
    return _range(selected, moved), _range(selected, "free_slots")


def _selected(records: list[dict], budget: int) -> list[dict]:
    return [r for r in records if r["regime"] == "publisher" and count(r, "budget") == budget]


def exact_gap_panel(effects: list[dict], rmse: dict, near: dict) -> str:
    """Prespecified allocation effect on all eligible cases, including unchanged counts."""
    selected = [r for r in _selected(effects, PRIMARY_BUDGET) if r["resolution"] == "fine"
                and r["method_a"] == "audit_joint" and r["method_b"] == "audit_score" and r["population"] == "all"]
    keyed = index(selected, "benchmark")
    ps = keyed[("MACRO",)]
    if count(near, "n_pairs") != count(ps, "n_pairs"):
        raise ValueError("the focal exact allocation effect and near-order contrast are not on common support")
    nmat = sum(count(keyed[(bm,)], "n_changed_pairs") > 0 for bm in OPEN)
    rows = [line(["Fine joint minus score-only", "Difference", "Group interval", "MC half-width"]), r"\midrule"]
    rows.append(line([r"Exact near-gap variance (pp\texttwosuperior{})", fmt(numeric(ps, "delta_gap_var_pp2"), 4, signed=True),
                      interval(ps, "lo_gap_var_pp2", "hi_gap_var_pp2", 4), "None (exact)"]))
    for r, name, digits in ((rmse, "Score RMSE (pp)", 5), (near, "Near-tie order error (pp)", 3)):
        rows.append(line([name, fmt(numeric(r, "estimate_pp"), digits, signed=True),
                          interval(r, "lo_pp", "hi_pp", digits), cell(r, "mc_half_pp", digits)]))
    support = (f"Counts changed in {integer(ps, 'n_changed_panels')}/{integer(ps, 'n_panels')} panels, "
               f"covering {integer(ps, 'n_changed_pairs')}/{integer(ps, 'n_pairs')} eligible pairs in "
               f"{nmat}/{len(OPEN)} matrices.")
    if count(ps, "n_pairs") == 0:
        support += " No eligible near pairs."
    elif count(ps, "n_changed_pairs") == 0:
        support += " No implemented allocation contrast on eligible pairs."
    return tabular("lrrr", rows, padding=4) + "\n\\par\\small " + support + "\\par\n"


def main_controls(points: list[dict], intervals: list[dict], allocation: list[dict], effects: list[dict]) -> str:
    p = index([r for r in _selected(points, PRIMARY_BUDGET) if r["benchmark"] == "MACRO"], "contrast")
    iv = index([r for r in _selected(intervals, PRIMARY_BUDGET) if r["benchmark"] == "MACRO"],
               "contrast", "endpoint")
    rows = [line(["Matched contrast (first minus second)", r"$\Delta$ RMSE", r"$\Delta$ near error",
                  r"$\Delta$ gap var.", "Moved", "Free"]), r"\midrule"]
    for key, (label, _, _) in CONTROLS.items():
        r = p[(key,)]
        _match_methods(r, key)
        rows.append(line([tex(label), *(fmt(numeric(r, k), 3 if k == "delta_gap_var_pp2" else 2, signed=True)
                       for k in ("delta_rmse_pp", "delta_near_error_pp", "delta_gap_var_pp2")),
                          *_slots(allocation, key)]))
    a, b = iv[("fine_joint_vs_score", "rmse")], iv[("fine_joint_vs_score", "near_order_error")]
    for r in (a, b):
        _match_methods(r, "fine_joint_vs_score")
    return tabular("lrrrrr", rows, padding=4) + "\n\\par\\medskip\n" + exact_gap_panel(effects, a, b)


def allocation_appendix(records: list[dict]) -> str:
    out = []
    for budget in (16, 32):
        selected = _selected(records, budget)
        keyed = index(selected, "benchmark", "resolution", "fold")
        rows = [line(["Matrix", "Strata", "Free slots", "Moved vs score", "Panels changed", "Moved vs prop.",
                      "Panels changed"]), r"\midrule"]
        for res in ("fine", "coarse"):
            rows.append(line([rf"\multicolumn{{7}}{{l}}{{\textit{{{res.title()} strata}}}} "]))
            for bm, label in OPEN.items():
                local = [r for (name, resolution, _), r in keyed.items() if name == bm and resolution == res]
                if not local:
                    raise ValueError(f"Missing allocation rows for {bm}/{res}/{budget}")
                row = [tex(label), _range(local, "h"), _range(local, "free_slots")]
                for field in ("moved_joint_score", "moved_joint_prop"):
                    changed = sum(count(r, field) > 0 for r in local)
                    row += [_range(local, field), f"{changed}/{len(local)}"]
                rows.append(line(row))
        out.append(_table(f"allocation-{budget}", f"Observed allocation changes, publisher holdout, {budget} items. "
                          "Strata, free slots after minimum allocations, and moved slots are ranges across fitted panels. "
                          "Panels changed counts every panel, whether or not it has eligible near ties. "
                          "Moved slots are half the sum of absolute differences of stratum counts.",
                          tabular("lrrrrrr", rows, padding=5)))
    return "\n".join(out)


def changed_counts_appendix(records: list[dict]) -> str:
    """Show the exact fine/coarse count vectors where joint deviated from score-only."""
    rows = [line(["Resolution", "Matrix", "Fold", "Joint counts", "Score-only counts", "Proportional counts"]), r"\midrule"]
    selected = [r for r in _selected(records, PRIMARY_BUDGET) if count(r, "moved_joint_score")]
    for res in ("fine", "coarse"):
        for bm, label in OPEN.items():
            for r in sorted((r for r in selected if r["resolution"] == res and r["benchmark"] == bm),
                            key=lambda row: count(row, "fold")):
                vectors = [json.loads(r[key]) for key in ("counts_joint", "counts_score", "counts_prop")]
                if any(len(v) != count(r, "h") or any(type(n) is not int or n <= 0 for n in v) for v in vectors):
                    raise ValueError(f"Invalid saved stratum counts {r}")
                cells = [", ".join(str(n) for n in v) for v in vectors]
                rows.append(line([res.title(), tex(label), integer(r, "fold"), *cells]))
    if not selected:
        rows.append(line([r"\multicolumn{6}{l}{No changed joint and score-only count vectors.}"]))
    return _table("changed-counts", "Fine and coarse 32-item count vectors for exactly those publisher-held-out panels "
                  "where joint and score-only allocations differ. Each vector is ordered from lowest to highest source "
                  "success rate. Unchanged panels remain in the full effect estimate. Fold indices are zero-based.",
                  tabular("llrlll", rows, padding=4))


def paired_controls_appendix(records: list[dict]) -> str:
    names = {
        "core_calibration_cost": "Paid core vs no core",
        "nocore_rectification": "Correction vs no core raw",
        "estimation_same_acquisitions": "Audit vs same-item p-IRT",
        "shared_vs_independent": "Shared vs independent",
    }
    keyed = index(_selected(records, PRIMARY_BUDGET), "benchmark", "contrast")
    rows = [line(["", *(rf"\multicolumn{{2}}{{c}}{{{label}}}" for label in names.values())]),
            r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}\cmidrule(lr){6-7}\cmidrule(l){8-9}",
            line(["Matrix", *(["RMSE", "Near"] * 4)]), r"\midrule"]
    for bm, label in (*OPEN.items(), ("MACRO", "Equal-weight mean")):
        row = [tex(label)]
        if bm == "MACRO":
            rows.append(r"\midrule")
        for key in names:
            r = keyed[(bm, key)]
            _match_methods(r, key)
            row.extend(fmt(numeric(r, field), signed=True) for field in ("delta_rmse_pp", "delta_near_error_pp"))
        rows.append(line(row))
    return _table("paired-controls", "Matched-estimation, calibration and sharing differences, publisher holdout at 32 items. "
                  "First minus second in percentage points. Paid core vs no core uses correction in both arms at unit power. "
                  "No-core rectification uses identical responses to the raw stratified estimate. Audit vs same-item p-IRT "
                  "and shared vs independent contrasts follow the settings in the main text.", tabular("l" + "r" * 8, rows, padding=3))


def allocation_effects_appendix(records: list[dict]) -> str:
    out = []
    for budget in (16, 32):
        pops = {"all": "All panels", "changed_only": "Only changed counts"}
        if budget == PRIMARY_BUDGET:
            pops["delete_largest"] = "Largest publisher removed"
        rows = [line(["Counts / support", "Near pairs", "Changed pairs", "Gap variance", "Group interval",
                      "RMSE", "Near error"])]
        selected = [r for r in _selected(records, budget) if r["benchmark"] == "MACRO"]
        keyed = index(selected, "resolution", "method_b", "population")
        for res, prefix in (("fine", "audit_"), ("coarse", "audit_coarse_")):
            for alternative, label in (("score", "score-only"), ("prop", "proportional")):
                rows += [r"\midrule", line([rf"\multicolumn{{7}}{{l}}{{\textit{{{res.title()} joint minus {label}}}}}"])]
                for population, name in pops.items():
                    r = keyed[(res, prefix + alternative, population)]
                    if r["method_a"] != prefix + "joint":
                        raise ValueError(f"Unexpected leading allocation {r}")
                    rows.append(line([name, integer(r, "n_pairs"), integer(r, "n_changed_pairs"),
                                      fmt(numeric(r, "delta_gap_var_pp2"), 4, signed=True),
                                      interval(r, "lo_gap_var_pp2", "hi_gap_var_pp2", 4),
                                      fmt(numeric(r, "delta_rmse_pp"), signed=True),
                                      fmt(numeric(r, "delta_near_error_pp"), signed=True)]))
        out.append(_table(f"allocation-effect-{budget}", f"Allocation contrast sensitivities, publisher holdout, {budget} items. "
                          "Exact near-gap variance changes have central 95\\% linked publisher perturbation intervals (squared pp). "
                          "RMSE and near-tie order error changes are realized draw-averaged contrasts (pp). Changed pairs "
                          "are eligible pairs in panels where count vectors differ. Unchanged counts stay in the all-panel analysis.",
                          tabular("lrrrrrr", rows, padding=4)))
    return "\n".join(out)
