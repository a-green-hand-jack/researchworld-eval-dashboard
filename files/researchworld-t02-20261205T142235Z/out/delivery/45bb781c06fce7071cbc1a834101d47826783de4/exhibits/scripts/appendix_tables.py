"""Scope, alternate delay rule, and reverse-stratum tables from measured exports."""

import csv
import gzip

from primary_table import interval_tex, value_tex
from results_io import Interval, fixed, flag, natural, number, one, select


NATIVE = "wide_minus_narrow"
SETTINGS = (
    ("primary", "primary", "Reference recipe"),
    ("extension", "primary", "Same-block follow-up"),
    ("grouped", "primary", "Reverse pairs grouped"),
    ("zero", "primary", "Zero weight decay"),
    ("prime23", "primary", None),
    ("primary", "looser", r"Thresholds 98\% / 90\%"),
    ("primary", "stricter", r"Thresholds 100\% / 99\%"),
    ("primary", "cadence20", "20-update cadence"),
)


def clock_cell(row, full_pairs):
    iv = Interval.from_result(row)
    uncertainty = interval_tex(iv.low, iv.high)
    # The analysis exports a degeneracy flag for risk, not for timing.
    # Check exact endpoints before formatting, then verify the cause in the paired export.
    if iv.low is not None and iv.low == iv.high:
        deltas = {number(pair, "delta_" + row["endpoint"]) for pair in full_pairs}
        if (len(full_pairs) != natural(row, "pair_full_n") or not full_pairs
                or iv.estimate is None or deltas != {iv.estimate} or not iv.low == iv.high == iv.estimate):
            raise ValueError("degenerate marker requires identical observed pair differences")
        if row["endpoint"] == "G" and not all(flag(pair, "joint_G_capped") for pair in full_pairs):
            raise ValueError("marked held-out contrast must be jointly capped in every pair")
        uncertainty = r"$\dagger$"
    return r"\shortstack[r]{" + value_tex(iv.estimate, signed=True) + r"\\" + uncertainty + "}"


def start(colspec, header):
    return [rf"\begin{{tabular*}}{{\linewidth}}{{@{{\extracolsep{{\fill}}}}{colspec}@{{}}}}",
            r"\toprule", header + r" \\", r"\midrule"]


def finish(lines, note):
    return "\n".join(lines + [r"\bottomrule", r"\end{tabular*}\par", r"\smallskip", r"{\small " + note + r"\par}"]) + "\n"


def scope(contrasts, summary, paired):
    out = [r"{\setlength{\tabcolsep}{3pt}"]
    out += start("lrrr", r"\shortstack[l]{Setting\\Cap; joint; full} & Fit $\Delta F$ & Held-out $\Delta G$ & Gap $\Delta D$")
    for wave, rule, label in SETTINGS:
        if wave not in summary:
            if wave == "extension":
                continue  # Extension is conditional on the registered coverage trigger.
            raise ValueError(f"missing required scope wave {wave}")
        if wave == "prime23":
            p, n = (summary[wave]["spec"][key] for key in ("p", "train_n"))
            label = f"Prime {p}: {n}/{p*p} train"
        c = [one(contrasts, wave=wave, rule=rule, comparison=NATIVE, endpoint=e) for e in ("F", "G", "D")]
        horizon, full, alloc, joint = (natural(c[0], key) for key in ("horizon", "pair_full_n", "allocated_n", "joint_both_clocks_n"))
        cover = rf"\shortstack[l]{{{label}\\{horizon:,}; {joint}/{alloc}; {full}/{alloc}}}"
        full_pairs = [pair for pair in select(paired, wave=wave, rule=rule, comparison=NATIVE)
                      if flag(pair, "full_followup_both")]
        out.append(" & ".join((cover, *(clock_cell(row, full_pairs) for row in c))) + r" \\")
        out.append(r"\addlinespace[2pt]")
    note = (r"Wide minus narrow in updates, with paired block-bootstrap 95\% intervals. "
            "Beneath each setting: cap in updates; both-clock joint event coverage; both-arm full follow-up. "
            "Threshold and cadence rows reuse the primary runs; the alternate prime uses independent blocks. "
            r"$\dagger$: Identical observed block differences give the same mean in every bootstrap resample. "
            "This does not establish population precision or equivalence, even for the capped clock. "
            "The two marked held-out contrasts arise because both arms were capped in every pair.")
    if "extension" in summary:
        start_wave = summary["primary"]
        follow_wave = summary["extension"]
        a = follow_wave["prefix_audit"]
        if a["extension_horizon"] != 2 * a["H"] or a["H"] != start_wave["spec"]["H"]:
            raise ValueError("extension cap differs from the prespecified two horizons")
        if not a["blocks_prefix_checked"] == follow_wave["allocated_block_n"] == start_wave["allocated_block_n"]:
            raise ValueError("extension is not on the audited primary ledger")
        arms = [f"native_{start_wave['spec'][key]}" for key in ("narrow", "wide")]
        gains = [a["arm_diagnostics"][arm]["new_held_events_after_H"] for arm in arms]
        if any(new != follow_wave["arms"][arm]["event_G_n"] - start_wave["arms"][arm]["event_G_n"]
               for new, arm in zip(gains, arms, strict=True)):
            raise ValueError("prefix audit disagrees with added held-out events")
        main_row, ext_row = (one(contrasts, wave=wave, rule="primary", comparison=NATIVE, endpoint="G")
                             for wave in ("primary", "extension"))
        joint_gain = natural(ext_row, "joint_both_clocks_n") - natural(main_row, "joint_both_clocks_n")
        if joint_gain != a["new_joint_both_clocks_blocks_after_H"] or natural(ext_row, "horizon") != a["extension_horizon"]:
            raise ValueError("prefix audit disagrees with the extension contrast summary")
        note += (f" The secondary follow-up replayed identical observed prefixes for all {a['blocks_prefix_checked']} blocks; "
                 f"then recorded {gains[0]} narrow and {gains[1]} wide new held-out confirmations "
                 f"and {joint_gain} more jointly observed blocks.")
        ext_risk = one(contrasts, wave="extension", rule="primary", comparison=NATIVE, endpoint="completed")
        iv = Interval.from_result(ext_risk, exact_risk=True)
        note += (f" Follow-up completed-delay risk difference: {value_tex(iv.estimate, signed=True)} percentage points, "
                 f"conservative exact 95\\% interval {interval_tex(iv.low, iv.high)}.")
    return finish(out, note) + "}\n"


def risk(contrasts, cases, paired):
    out = start("lrrrrr", r"Completed-delay rule & Narrow & Wide & Diff. (pp) & 95\% interval & Discordant")
    selections = (("primary", "completed", "Reference rule"),
                  ("primary", "completed_absolute", "Absolute 200-update gap"),
                  ("looser", "completed", r"98\% / 90\% thresholds"),
                  ("stricter", "completed", r"100\% / 99\% thresholds"),
                  ("cadence20", "completed", "20-update cadence"))
    for rule, key, label in selections:
        row = one(contrasts, wave="primary", rule=rule, comparison=NATIVE, endpoint=key)
        iv = Interval.from_result(row, exact_risk=True)
        wide, narrow = (natural(row, who) for who in ("wide_only_n", "narrow_only_n"))
        evaluated = {p["block"] for p in select(paired, wave="primary", rule=rule, comparison=NATIVE)
                     if flag(p, "full_followup_both")}
        n = natural(row, "pair_full_n")
        if len(evaluated) != n:
            raise ValueError(f"{rule}: risk table denominator differs from paired summary")
        membership = []
        for arm in (row["left_arm"], row["right_arm"]):
            subset = [case for case in select(cases, wave="primary", rule=rule, arm=arm) if case["block"] in evaluated]
            if len(subset) != n or {c["block"] for c in subset} != evaluated:
                raise ValueError(f"{rule}/{arm}: risk case membership mismatch")
            membership.append({c["block"] for c in subset if flag(c, key)})
        left, right = membership
        if (len(right - left), len(left - right)) != (wide, narrow):
            raise ValueError(f"{rule}/{key}: incidence counts disagree with analyzed discordances")
        out.append(" & ".join((label, f"{len(left)}/{n}", f"{len(right)}/{n}", value_tex(iv.estimate, signed=True),
                               interval_tex(iv.low, iv.high), f"{wide} vs. {narrow}")) + r" \\")
    return finish(out, r"At the reference horizon; wide minus narrow, percentage points. All rules require held-out accuracy under 50\% "
                  "at fit confirmation. Only the absolute-gap row drops the relative minimum. Discordance is wider-only "
                  "vs. narrower-only among fully followed pairs. The interval is conservative exact.")


def scope_matched(summary, contrasts):
    effects = summary["secondary_scope_interactions"]
    out = start("llrrr", r"Scope condition & Clock & Matched blocks & Mean & 95\% interval")
    for condition, endpoint, label in (("grouped", "G", "Reverse pairs grouped"),
                                       ("zero", "G", "Zero weight decay"),
                                       ("shuffle", "F", "Shuffled training labels")):
        r = one(effects, scope=condition, reference="primary", endpoint=endpoint)
        if r["units"] != "updates":
            raise ValueError("scope moderation must be in optimizer updates")
        full = f"{r['matched_full_n']}/{r['matched_n']}"
        out.append(" & ".join((label, "Held-out" if endpoint == "G" else "Fit", full,
                               value_tex(r["estimate"], signed=True), interval_tex(r["ci_low"], r["ci_high"]))) + r" \\")
    note = ("Difference between width effects (scope minus reference) in updates, with paired block-bootstrap intervals. "
            "Counts are fully followed/matched blocks. The contrasts match primary IDs; the grouped rule changes the sampled pairs.")
    waves = summary["waves"]
    counts = []
    for wave, label in (("grouped", "Grouped"), ("zero", "Zero decay"), ("prime23", "Prime 23")):
        w = waves[wave]
        l, r = (w["arms"][f"native_{w['spec'][key]}"] for key in ("narrow", "wide"))
        g = one(contrasts, wave=wave, rule="primary", comparison=NATIVE, endpoint="G")
        counts.append(f"{label}: {l['event_G_n']}/{l['n']} vs. {r['event_G_n']}/{r['n']} observed, "
                      f"{natural(g, 'joint_G_capped_n')}/{natural(g, 'pair_full_n')} pairs jointly capped")
    return finish(out, note + " Held-out passage (narrow vs. wide): " + "; ".join(counts) + ".")


def shuffled_fit(contrasts):
    row = one(contrasts, wave="shuffle", rule="primary", comparison=NATIVE, endpoint="F")
    iv = Interval.from_result(row)
    h, events, full, n = (natural(row, k) for k in ("horizon", "joint_F_n", "pair_full_n", "allocated_n"))
    shuffle = start("lrr", r"Fit contrast (updates) & Mean & 95\% interval")
    shuffle.append(" & ".join(("Wide minus narrow on shuffled targets", value_tex(iv.estimate, signed=True), interval_tex(iv.low, iv.high))) + r" \\")
    return finish(shuffle, f"{h:,}-update cap; {events}/{n} joint fit confirmations and {full}/{n} pairs with both-arm full follow-up. "
                  r"Paired block-bootstrap interval. The earlier-fit criterion is an upper endpoint below $-10$ updates. No held-out clock.")


def strata(cases, curve_path, summary):
    waves = ("primary", "grouped")
    metrics = ("reverse_seen", "reverse_unseen", "diagonal")
    chosen = {}
    index = {}
    out = start("lrrrr", r"Split / width & All held-out & Reverse seen & Reverse unseen & Diagonal")
    labels = {"primary": "Ordered", "grouped": "Grouped"}
    for wave in waves:
        spec = summary[wave]["spec"]
        for width in (spec["narrow"], spec["wide"]):
            chosen[wave, f"native_{width}"] = (spec["H"], width)
    with gzip.open(curve_path, "rt", encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            key = row["wave"], row["arm"]
            if key in chosen and int(row["update"]) == chosen[key][0]:
                k = (*key, row["metric"])
                if k in index:
                    raise ValueError(f"duplicate reported terminal curve key {k}")
                index[k] = row
    for (wave, arm), (_, width) in chosen.items():
        group = select(cases, wave=wave, rule="primary", arm=arm)
        if not group:
            raise ValueError(f"missing arm cases for {wave}/{arm}")
        label = f"{labels[wave]}, {width}"
        items = []
        available = sum(int(c["full_followup"]) for c in group)
        for metric, n_key in zip(("held", *metrics), ("held_n", *(f"{k}_n" for k in metrics)), strict=True):
            row = index.get((wave, arm, f"{metric}_accuracy"))
            sizes = [natural(c, n_key) for c in group]
            if row is None:
                if all(c == 0 for c in sizes):
                    items.append(r"\shortstack[r]{Empty\\0 pairs}")
                elif not available or not any(natural(c, n_key) and int(c["full_followup"]) for c in group):
                    items.append(r"\shortstack[r]{Unobserved\\0 blocks}")
                else:
                    raise ValueError(f"missing measured terminal curve for {wave}/{arm}/{metric}")
                continue
            observed = natural(row, "observed_n")
            # For reported support, only finalized observations of nonempty strata count.
            retained = [natural(c, n_key) for c in group if int(c["full_followup"]) and natural(c, n_key)]
            if observed != len(retained):
                raise ValueError(f"reported curve coverage mismatch for {wave}/{arm}/{metric}")
            n_range = str(min(retained)) if min(retained) == max(retained) else f"{min(retained)}--{max(retained)}"
            percent = 100 * number(row, "mean")
            items.append(rf"\shortstack[r]{{{fixed(percent)}\% ({observed}/{len(group)})\\{n_range} pairs}}")
        out.append(" & ".join((label, *items)) + r" \\")
        out.append(r"\addlinespace[2pt]")
    return finish(out, "Mean accuracy across blocks at their display horizon, with observed/allocated blocks and held-out pair "
                  "count or range per contributing block. These descriptive means do not compare randomized subgroups.")


def native_coverage(primary):
    out = start("lrrrrr", r"Width & Fit observed & Held observed & 50-to-95\% rise & Fit reversals & Held reversals")
    for width in sorted(primary["spec"]["grid_widths"]):
        a = primary["arms"][f"native_{width}"]
        n, nrise, median = a["n"], a["rise_n"], a["rise_50_G_median"]
        rise = f"{fixed(median, 0)} ({nrise})" if median is not None else r"\textemdash{} (0)"
        row = (str(width), f"{a['event_F_n']}/{n}", f"{a['event_G_n']}/{n}", rise,
               f"{a['fit_reversal_run_n']}/{n}", f"{a['held_reversal_run_n']}/{n}")
        out.append(" & ".join(row) + r" \\")
    return finish(out, "Counts use all allocated runs per width; a reversal is any later recorded checkpoint below the "
                  "respective threshold. Rise is the median update difference between persistent held-out 50 and 95 percent "
                  "confirmations on runs with both confirmed and full follow-up; contributing runs in parentheses.")


def stage_diagnostics(audits, decision):
    stage = select(audits, wave="stage")
    eligible = select(stage, gate_status="eligible")
    gates = decision["gate_counts"]
    exclusion_names = {"no_fit": "No fit confirmation", "held_by_fit": "Held-out passage by fit",
                       "prefix_failure": "Prefix failed without fit"}
    if set(gates) - (set(exclusion_names) | {"eligible"}):
        raise ValueError("unrecognized gate disposition")
    out = start("lr", r"Stage cohort or diagnostic & Count or range")

    def add(label, detail):
        out.append(" & ".join((label, detail)) + r" \\")

    add("Eligible at narrow fit", f"{len(eligible)}/{len(stage)}")
    for key, label in exclusion_names.items():
        add(label, f"{gates.get(key, 0)}/{len(stage)}")
    out.append(r"\addlinespace")
    for field, label, is_percent, digits in (
        ("gate_update", "Narrow fit gate (updates)", False, 0),
        ("gate_held_accuracy", "Held-out accuracy at the gate", True, 1),
        ("sham_matched_checkpoints", "Matching sham checkpoints", False, 0),
        ("maximum_logit_ratio_through", "Peak held-out logit contribution ratio", False, 3),
        ("inp_move_at_activity_followup", "Added input-weight movement (norm)", False, 3),
        ("held_loss_at_activity_followup", "Held-out loss with added block", False, 3),
        ("abl_held_loss_at_activity_followup", "Held-out loss with added block removed", False, 3),
    ):
        data = [value for row in eligible if (value := number(row, field)) is not None]
        if not data:
            add(label, f"Not observed (0/{len(eligible)})" if eligible else "No eligible runs")
            continue
        lo, hi = min(data), max(data)
        if is_percent:
            lo, hi = 100 * lo, 100 * hi
        quantity = fixed(lo, digits) if lo == hi else f"{fixed(lo, digits)}--{fixed(hi, digits)}"
        if is_percent:
            quantity += r"\%"
        add(label, f"{quantity} ({len(data)}/{len(eligible)})")
    return finish(out, "Ranges are across eligible blocks (nonmissing/eligible in parentheses), not intervals for mean effects. "
                  "The peak ratio is evaluated through sham passage or the cap; movement and ablation losses use the "
                  "last recorded diagnostic checkpoint within that window. The paired per-block measurements are supplied with the code.")
