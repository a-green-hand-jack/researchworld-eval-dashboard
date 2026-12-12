"""Regenerate the paper's displays from experiment-owned summary exports."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .adoption import AdoptionSetting, POLICIES, render_adoption
from .gain_support import gain_bins
from .reuse import Gap, render_reuse
from .tables import (controlled_stress_table, credit_table, decision_counts_table, efficiency_table,
                     fixed_report, reversals_tables)

STRESS_INPUTS = ["decisions", "decision_contrasts", "mechanism"]

INPUTS = {
    "reuse.pdf": ["reuse", "anchor_gains", "naive_reversals"],
    "fixed_report.tex": ["reports"],
    "adoption.pdf": ["decisions"],
    "efficiency.tex": ["efficiency", "decisions"],
    "naive_reversals.tex": ["anchor_gains", "naive_reversals"],
    "nested_reversals.tex": ["nested"],
    "adoption_counts.tex": ["decisions"],
    "credit.tex": ["mechanism"],
    "controlled_stress.tex": STRESS_INPUTS,
}


def where(rows, **fields):
    mask = np.ones(len(rows), dtype=bool)
    for key, val in fields.items():
        mask &= rows[key].to_numpy() == val
    return rows.loc[mask]


def unique(rows, **fields):
    result = where(rows, **fields)
    if len(result) != 1:
        raise ValueError(f"expected one row at {fields}, got {len(result)}")
    return result.iloc[0].to_dict()


def check(condition, text):
    if not condition:
        raise ValueError(text)


def nearly(x, y):
    return np.isclose(x, y, atol=1e-9, rtol=1e-9, equal_nan=True)


def reuse_inputs(csv, cfg):
    d = cfg["real"]
    Ns, Ks = d["search_sizes"], d["menu_sizes"]
    gaps = []
    for n in Ns:
        for K in Ks:
            r = unique(csv["reuse"], domain="real", N=d["size"], n=n, K=K, path=-1)
            paths = 1 if K == max(Ks) else d["menu_paths"]
            check(r["paths"] == paths and r["permutations"] == cfg["repetitions"] and
                  r["case_count"] == paths * r["permutations"], "mismatched reuse episode/path scope")
            for metric in ("accuracy", "gain"):
                vals = [r[f"{metric}_bias{suffix}"] * 100 for suffix in ("", "_lo", "_hi")]
                gaps.append(Gap(n, K, metric, *vals))
    n, K = d["primary_search_size"], max(Ks)
    R = d["size"] - n
    anchor = csv["anchor_gains"].sort_values("episode")
    check((anchor["n"] == n).all() and (anchor["K"] == K).all() and (anchor["R"] == R).all() and
          (anchor["search_gain_count"] >= 0).all() and
          np.array_equal(anchor["episode"], np.arange(cfg["repetitions"])), "invalid anchor gain scope")
    thresholds = tuple(100 // den if den else 0 for den in cfg["gain_threshold_denominators"])
    check(thresholds == (0, 2), "gain figure expects boundaries at 0 and 2 pp")
    bins = gain_bins(anchor["search_gain_count"], anchor["oracle_gain_count"], n, R,
                     thresholds_pp=thresholds)
    pairs = []
    for t in thresholds:
        v = bins.threshold_counts(t)
        r = unique(csv["naive_reversals"], domain="real", N=d["size"], path=0, n=n, K=K, tau=t / 100)
        check(v.sum() == r["episode_count"] and v[1, 0] == r["apparent_only"] and
              v[0, 1] == r["fresh_only"] and v[1, :].sum() == r["naive_adopts"] and
              v[:, 1].sum() == r["oracle_alternative"], "plotted bins disagree with strict decision counts")
        pairs.append((t, v))
    return gaps, bins, pairs


def reporting_inputs(csv, cfg):
    d = cfg["real"]
    filt = dict(domain="real", N=d["size"], n=d["primary_search_size"], K=max(d["menu_sizes"]), path=0)
    reports = {t: unique(csv["reports"], **filt, t=t) for t in d["score_sizes"]}
    reuse = unique(csv["reuse"], **filt)
    for t, r in reports.items():
        check(r["case_count"] == cfg["repetitions"] and r["permutations"] == r["case_count"] and
              nearly(r["fresh_accuracy_coverage"], r["fresh_accuracy_coverage_count"] / r["case_count"]) and
              r["fresh_accuracy_calls"] == t and t <= r["fresh_paired_report_calls"] <= 2 * t,
              "fixed-report count, coverage or cost mismatch")
        for metric in ("accuracy", "gain"):
            for kind in ("bias", "mae"):
                check(nearly(r[f"{metric}_reuse_{kind}"], reuse[f"{metric}_{kind}"]),
                      "fixed report compares against different reuse estimates")
    ks = d["menu_sizes"]
    pairs = [*zip(ks, ks[1:]), (ks[0], ks[-1])]
    nested = []
    for a, b in dict.fromkeys(pairs):
        r = unique(csv["nested"], n=d["primary_search_size"], K_small=a, K_large=b, path=-1)
        cases = cfg["repetitions"] * d["menu_paths"]
        check(r["episode_count"] == cases == r["ties_fresh"] + r["wins_fresh"] + r["loses_fresh"] and
              cases == r["search_ties"] + r["strictly_improves_search"] and
              0 <= r["joint_reversals"] <= min(r["strictly_improves_search"], r["loses_fresh"]),
              "nested comparison count mismatch")
        nested.append(r)
    return reports, nested


def scopes(cfg):
    d, s, e = cfg["real"], cfg["simulation"], cfg["efficiency"]
    real = dict(domain="real", N=d["size"], n=d["primary_search_size"], K=max(d["menu_sizes"]), path=0)
    sim = dict(domain="synthetic", N=s["size"], K=e["synthetic_menu_size"], q=e["synthetic_nominal_q"],
               dependence=e["synthetic_rank_fraction"], path=-1)
    n1, n2 = sorted(e["synthetic_search_sizes"])
    return [
        ("Real", real, max(d["looks"])),
        ("All-null", dict(**sim, family="all_null", n=n1, gain_nominal=0), max(s["looks"])),
        ("Synthetic +5 pp", dict(**sim, family="power", n=n1, gain_nominal=e["synthetic_nominal_gain"]),
         max(s["looks"])),
        ("Synthetic +5 pp", dict(**sim, family="power", n=n2, gain_nominal=e["synthetic_nominal_gain"]),
         max(s["looks"])),
    ]


def decision_row(frame, condition, cap, tau, method, cfg):
    r = unique(frame, **condition, method=method, cap=cap, tau=tau)
    a, z = r["oracle_alternative"], r["oracle_null"]
    tp, fp, all_n = r["true_certificates"], r["false_certificates"], r["episode_count"]
    check(cfg["repetitions"] == all_n == a + z == r["certificates"] + r["abstentions"] and
          tp + fp == r["certificates"] and 0 <= tp <= a and 0 <= fp <= z and
          nearly(fp / all_n, r["false_joint"]) and nearly(tp / a if a else np.nan, r["power"]) and
          0 <= r["mean_audit_calls"] <= 2 * cap and r["alpha"] == cfg["alpha"],
          "adoption counts, scope or denominators do not match")
    return r


def adoption_inputs(csv, cfg):
    settings, efficiency, counts, credit = [], [], [], []
    for id_, (title, condition, cap) in enumerate(scopes(cfg)):
        label = f'{title}, {condition["n"]:,}'
        each = {method: decision_row(csv["decisions"], condition, cap, 0, method, cfg) for method in POLICIES}
        a = each["hybrid"]["oracle_alternative"]
        check(all(r["oracle_alternative"] == a for r in each.values()), "different oracle across methods")
        if id_ == 1:
            check(a == 0, "all-null display cell must have no oracle alternatives")
        settings.append(AdoptionSetting(title, condition["n"], cfg["repetitions"], a, each))
        counts.extend((label, r) for r in each.values())
        if id_ == 0:
            for method in ("naive", "reuse_t", "pooled"):
                r = decision_row(csv["decisions"], condition, cap, 0, method, cfg)
                counts.append((label, r))
                if method == "naive":
                    rev = unique(csv["naive_reversals"], **condition, tau=0)
                    check(r["oracle_alternative"] == rev["oracle_alternative"] and
                          r["false_certificates"] == rev["apparent_only"] and
                          r["certificates"] == rev["naive_adopts"],
                          "reuse policy and reversal cross-tab disagree")
        if id_ == 1:
            continue  # All-null supplies a validity check, not an efficiency contrast.
        e = cfg["efficiency"]
        for baseline in e["baselines"]:
            r = unique(csv["efficiency"], **condition, cap=cap, tau=0, method="hybrid", baseline=baseline)
            h, b = each["hybrid"], each[baseline]
            check(r["episode_count"] == cfg["repetitions"] and r["oracle_alternative"] == a and
                  r["hybrid_true"] == h["true_certificates"] and r["comparator_true"] == b["true_certificates"] and
                  r["hybrid_false"] == h["false_certificates"] and r["comparator_false"] == b["false_certificates"] and
                  # The CSV stores 10 significant digits; difference of two
                  # recorded four-digit means can lose roughly 1e-6 calls.
                  np.isclose(r["mean_audit_calls_diff"], h["mean_audit_calls"] - b["mean_audit_calls"],
                             atol=1.1e-6, rtol=1e-9) and
                  nearly(r["power_diff"], h["power"] - b["power"]) and
                  nearly(r["endpoint_tail"], e["family_alpha"] / e["endpoints"]) and
                  r["paired_bootstrap_reps"] == e["bootstrap_reps"], "efficiency and adoption artifacts disagree")
            gate = (a > 0 and r["mean_audit_calls_diff_upper"] < 0 and
                    r["power_diff_lower"] > -e["noninferiority_margin"] and
                    r["comparator_power_lower"] >= e["minimum_comparator_power"])
            check(r["passes_gate"] == gate, "reported efficiency gate not supported by the supplied bounds")
            efficiency.append((label, r))
        for look in (0, cap):
            r = unique(csv["mechanism"], **condition, look=look, tau=0)
            check(cfg["repetitions"] == r["episode_count"] == r["known_default_cases"] +
                  r["deterministic_support_cases"] + r["evidence_cases"], "credit scope does not sum to all episodes")
            credit.append((label, r))
    check(len(efficiency) == 6, "expected exactly six prespecified efficiency contrasts")
    return settings, efficiency, counts, credit


def controlled_stress_inputs(csv, cfg):
    s, e = cfg["simulation"], cfg["efficiency"]
    mixed, discord = s["mixed"], s["discordance"]
    shared = dict(domain="synthetic", N=s["size"], K=e["synthetic_menu_size"],
                  dependence=e["synthetic_rank_fraction"], path=-1)
    settings = (
        ("Mixed near-null", dict(**shared, family="mixed", n=max(mixed["search_sizes"]),
                                 q=mixed["q"], gain_nominal=max(mixed["gains"]))),
        ("High discordance", dict(**shared, family="discordance", n=min(discord["search_sizes"]),
                                  q=max(discord["q"]), gain_nominal=max(discord["gains"]))),
    )
    cap = max(s["looks"])
    rows = []
    for label, scope in settings:
        title = f'{label}, {scope["n"]:,}'
        h = decision_row(csv["decisions"], scope, cap, 0, "hybrid", cfg)
        m = unique(csv["mechanism"], **scope, look=0, tau=0)
        for policy in ("audit", "exact_group"):
            b = decision_row(csv["decisions"], scope, cap, 0, policy, cfg)
            r = unique(csv["decision_contrasts"], **scope, method="hybrid", baseline=policy, cap=cap, tau=0)
            check(r["episode_count"] == h["episode_count"] == b["episode_count"] == m["episode_count"] and
                  r["oracle_alternative"] == h["oracle_alternative"] == b["oracle_alternative"] and
                  nearly(r["power_diff"], h["power"] - b["power"]) and
                  np.isclose(r["mean_audit_calls_diff"], h["mean_audit_calls"] - b["mean_audit_calls"],
                             atol=1.1e-6, rtol=1e-9), "controlled stress contrasts disagree with decisions")
            rows.append((title, r, m["log_full_to_audit_p50"]))
    return rows


def generate(summary, protocol, output, *, controlled_stress_only=False):
    cfg = json.loads(protocol.read_text())
    active = {"controlled_stress.tex": STRESS_INPUTS} if controlled_stress_only else INPUTS
    sources = {key: summary / f"{key}.csv" for key in {k for keys in active.values() for k in keys}}
    csv = {k: pd.read_csv(path) for k, path in sources.items()}
    stress = controlled_stress_inputs(csv, cfg)
    if controlled_stress_only:
        output.mkdir(parents=True, exist_ok=True)
        controlled_stress_table(output / "controlled_stress.tex", stress)
        return
    gaps, bins, pairs = reuse_inputs(csv, cfg)
    reports, nested = reporting_inputs(csv, cfg)
    scopes_, efficiency, counts, credit = adoption_inputs(csv, cfg)
    output.mkdir(parents=True, exist_ok=True)
    d, e = cfg["real"], cfg["efficiency"]
    render_reuse(output / "reuse.pdf", gaps, bins, ns=d["search_sizes"], Ks=d["menu_sizes"])
    render_adoption(output / "adoption.pdf", scopes_)
    fixed_report(output / "fixed_report.tex", reports)
    efficiency_table(output / "efficiency.tex", efficiency, margin=e["noninferiority_margin"],
                     minimum_power=e["minimum_comparator_power"])
    reversals_tables(output / "naive_reversals.tex", output / "nested_reversals.tex", pairs, nested)
    credit_table(output / "credit.tex", credit)
    labels = {k: v[0] for k, v in POLICIES.items()}
    labels.update(naive="Search reuse", reuse_t="Selection-blind bound", pooled="Full search credit")
    decision_counts_table(output / "adoption_counts.tex", counts, labels)
    controlled_stress_table(output / "controlled_stress.tex", stress)
    manifest = {"protocol_sha256": hashlib.sha256(protocol.read_bytes()).hexdigest(),
                "sources": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sources.values()},
                "displays": {out: [sources[k].name for k in ks] for out, ks in INPUTS.items()}}
    (output / "manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--summary", type=Path, default=Path("repro/results/summary"))
    p.add_argument("--protocol", type=Path, default=Path("repro/protocol.json"))
    p.add_argument("--output", type=Path, default=Path("displays"))
    p.add_argument("--controlled-stress-only", action="store_true",
                   help="render the supplement's controlled stress table without real inputs")
    a = p.parse_args()
    generate(a.summary, a.protocol, a.output, controlled_stress_only=a.controlled_stress_only)


if __name__ == "__main__":
    main()
