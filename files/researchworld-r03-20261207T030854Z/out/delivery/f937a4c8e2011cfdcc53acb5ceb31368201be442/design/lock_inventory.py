"""Bind the score-blind design to analysis's frozen masks, task panels and outer folds.

Usage: python3 design/lock_inventory.py EXPERIMENT_ROOT EXPERIMENT_COMMIT
Only JSON inventory and design masks are read, never model score values.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re


SUITE_CELLS = {"mteb": ("M-GROUP", "M-AUDIT", "M-JOINT", "M-JOINT-AOPT", "M-SIBLINGS", "M-THIN"),
               "oll": ("O-GROUP", "O-AUDIT", "O-JOINT", "O-JOINT-AOPT", "O-RESOLVED")}


def read(root, relative):
    raw = (root / relative).read_bytes()
    return json.loads(raw), {"source_path": relative, "sha256": sha256(raw).hexdigest()}


def support_tree(tree):
    yield tree
    for child in tree.get("children", []):
        yield from support_tree(child)


def audit_suite(root, suite):
    inv, inv_ref = read(root, f"data/inventory/{suite}_inventory.json")
    spec, split_ref = read(root, f"data/design/{suite}_splits.json")
    records = {r["row_id"]: r for r in inv["rows"]}
    rows, groups, tasks, mask = (spec[k] for k in ("row_ids", "lineage", "tasks", "mask"))
    n, width = len(rows), len(tasks)
    all_i = set(range(n))
    complete = {i for i in all_i if all(mask[i])}
    resolved = {i for i in all_i if not records[rows[i]]["lineage_unresolved"]}
    assert n == len(set(rows)) == len(groups) == len(mask)
    assert groups == [records[r]["family"] for r in rows]
    assert [[int(t in set(records[r]["observed_tasks"])) for t in tasks] for r in rows] == mask
    assert sorted(t for targets in spec["audit_targets"] for t in targets) == tasks
    assert width == (32 if suite == "mteb" else 6)
    assert spec["primary_k"] == (4 if suite == "mteb" else 2)
    assert spec["max_k"] == (16 if suite == "mteb" else 5)
    seen, sibling_arrivals, s_support, out = set(), set(), [], []
    sibling_link_totals = Counter()
    for f in spec["folds"]:
        fit, test = set(f["history"]), set(f["test"])
        ct = set(f["complete_test"])
        assert not (fit & test or seen & test) and fit | test == all_i
        assert not {groups[i] for i in fit} & {groups[i] for i in test}
        assert ct == test & complete
        seen |= test
        node = {"fold": f["fold"], "complete_test_rows": len(ct),
                "complete_test_proxy_groups": sorted({groups[i] for i in ct}),
                "resolved_complete_test_rows": len(ct & resolved),
                "resolved_complete_test_proxy_groups": len({groups[i] for i in ct & resolved}),
                "fit_rows": len(fit), "fit_proxy_groups": len({groups[i] for i in fit})}
        if suite == "mteb":
            anchors = {}
            for i in sorted(fit & complete, key=lambda p: rows[p]):
                anchors.setdefault(groups[i], rows[i])
            node["thinning_anchor_row_ids"] = sorted(anchors.values())
            sib = f["siblings"]
            without, with_, arrivals = set(sib["without"]), set(sib["with"]), set(sib["test"])
            assert without == fit and len(without) == len(with_)
            assert not with_ & arrivals and arrivals <= ct
            assert with_ - without == set(sib["added"]) and without - with_ == set(sib["replaced"])
            pairs = sib["pairs"]
            assert len(pairs) == len(arrivals) and {p["test"] for p in pairs} == arrivals
            assert {p["sibling"] for p in pairs} == set(sib["added"])
            link_counts = Counter(p["link"] for p in pairs)
            assert set(link_counts) <= {"exact_parent_link_or_shared_parent", "publisher_series_at_least_one_parent_unknown"}
            sibling_link_totals.update(link_counts)
            node["sibling_test_rows"] = len(arrivals)
            node["sibling_add_rows"] = len(sib["added"])
            node["sibling_test_proxy_groups"] = sorted({groups[i] for i in arrivals})
            node["sibling_test_link_type_counts"] = dict(sorted(link_counts.items()))
            observed = [[sum(mask[i][j] for i in h) for j in range(width)] for h in (without, with_)]
            node["sibling_history_match"] = {
                "row_count_each_arm": len(fit),
                "proxy_groups_baseline": len({groups[i] for i in without}),
                "proxy_groups_with_matched_rows": len({groups[i] for i in with_}),
                "observed_cells_baseline": sum(observed[0]),
                "observed_cells_with_matched_rows": sum(observed[1]),
                "max_absolute_per_task_observed_count_difference": max(abs(a - b) for a, b in zip(*observed)),
            }
            sibling_arrivals |= arrivals
        out.append(node)
        s_support.extend(support_tree(f["nested_support_reference_tree"]))
    assert seen == all_i
    rec = dict(inventory=inv_ref, split=split_ref, cells=SUITE_CELLS[suite],
               seed=spec["seed"], task_ids=tasks, audit_targets=spec["audit_targets"],
               task_category_counts=dict(Counter(t["category"] for t in spec["definitions"])),
               primary_k=spec["primary_k"], max_k=spec["max_k"], n_history_rows=n,
               history_proxy_groups=sorted(set(groups)), complete_test_rows=len(complete),
               complete_test_proxy_groups=sorted({groups[i] for i in complete}),
               unresolved_history_rows=n-len(resolved), resolved_complete_test_rows=len(complete & resolved),
               resolved_complete_test_proxy_groups=sorted({groups[i] for i in complete & resolved}),
               folds=out,
               nested_fit_support_min={k: min(v["history"][k] for v in s_support) for k in
                   ("rows", "families", "min_per_task", "min_pair_overlap", "mask_rank_bound")},
               nested_validation_support_min={k: min(v["validation"][k] for v in s_support if "validation" in v)
                   for k in ("complete_rows", "complete_families", "min_per_task", "min_pair_overlap")})
    if suite == "mteb":
        rec["sibling_arrival_rows"] = len(sibling_arrivals)
        rec["sibling_arrival_proxy_groups"] = sorted({groups[i] for i in sibling_arrivals})
        rec["sibling_arrival_link_type_counts"] = dict(sorted(sibling_link_totals.items()))
    return rec


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("experiment_root", type=Path)
    p.add_argument("experiment_commit", help="Commit that published the source JSONs")
    p.add_argument("--out", type=Path, default=Path(__file__).with_name("inventory_lock.json"))
    a = p.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", a.experiment_commit):
        p.error("provide the full analysis commit SHA")
    result = {"analysis_repository": "experiment-repo", "analysis_revision": a.experiment_commit,
              "access_scope": "canonical metadata, observed masks, and split IDs only; no outcomes",
              "note": "Fit and validation minima describe unthinned grouped trees; not a numerical-rank, precision, or timing certificate.",
              "suites": {suite: audit_suite(a.experiment_root, suite) for suite in SUITE_CELLS}}
    a.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
