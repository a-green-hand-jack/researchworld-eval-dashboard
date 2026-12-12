"""Read and cross-check the analysis owner's deterministic primary results."""

import csv
from collections import Counter
from decimal import Decimal
from itertools import combinations
from pathlib import Path

from evidence import PAIR_FIELDS, RULES, Board, Case, Primary
from reversal import DOMAINS, Reversal, summarize

BOARD_INFO = {
    "helm": ("HELM MMLU", "subjects", "v1.13.0", "2025-01-10", "Subject exact match", "Evaluation/run-spec"),
    "openllm": ("Open LLM Leaderboard", "tests", r"\texttt{9c09a7c}", "2025-03-20", "Displayed components", r"\texttt{eval\_name}"),
}
CAP_POINTS = 10_000  # internal cap units per score point
Q = 100 * CAP_POINTS
INF = 999
K_FIELDS = ("a_less_b_both", "finite_tie", "b_less_a_both", "a_only", "b_only", "joint_unreachable", "unresolved")


def read_csv(path):
    with Path(path).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def int_num(text):
    value = Decimal(text)
    if not value.is_finite() or value != value.to_integral_value():
        raise ValueError(f"expected exact integer, got {text!r}")
    return int(value)


def bool_num(text):
    if text not in ("True", "False"):
        raise ValueError(f"expected True/False, got {text!r}")
    return text == "True"


def validate_ranks(ranks, name):
    """Competition ranks place each tied group at its first sorted position."""
    last = None
    for i, rank in enumerate(sorted(ranks), 1):
        if rank != last and rank != i:
            raise ValueError(f"{name}: invalid competition rank for group starting at {i}: {rank}")
        last = rank


def cap_points(text):
    cap = int_num(text)
    if not 0 <= cap <= Q or cap % CAP_POINTS:
        raise ValueError(f"noninteger or out-of-range score-point cap: {cap}")
    return cap // CAP_POINTS


def decode_case(r, board):
    k = int_num(r["k"])
    cap = cap_points(r["cap_lattice"])
    rule = r["rule"]
    if rule not in RULES:
        raise ValueError(f"unknown primary audit rule: {rule}")
    if k == -1:
        return Case(board.key, r["id"], cap, rule, "unresolved")
    if k == INF:
        if int_num(r["lower"]) != INF or int_num(r["upper"]) != INF:
            raise ValueError(f"infeasibility sentinel without matching bounds: {r}")
        return Case(board.key, r["id"], cap, rule, "unreachable")
    if 0 <= k <= board.tasks:
        support = [int_num(x) for x in r["support_indices"].split(",") if x != ""]
        if len(support) != k or len(set(support)) != k or not all(0 <= i < board.tasks for i in support):
            raise ValueError(f"support/count mismatch: {r}")
        if r["status"].startswith("solver-"):
            raise ValueError(f"uncertified support incorrectly called optimal: {r}")
        return Case(board.key, r["id"], cap, rule, "optimal", k)
    raise ValueError(f"unrecognized K encoding: {r}")


def read_board(path, key, meta):
    entrants = read_csv(path / f"{key}_entrants.csv")
    ids = [e["id"] for e in entrants]
    if not all(ids) or len(ids) != len(set(ids)) or len(ids) != meta["n"]:
        raise ValueError(f"{key}: missing, duplicated or incomplete entrant identities")
    ranks = {r: [int_num(e[f"{r}_rank"]) for e in entrants] for r in RULES}
    for rule in RULES:
        validate_ranks(ranks[rule], f"{key}/{rule}")
    leaders = [ranks[r].count(1) for r in RULES]
    if leaders != meta["rank1_counts"]:
        raise ValueError(f"{key}: rank-1 counts disagree with analysis metadata")
    expected = [1 < best <= 20 for best in map(min, zip(*(ranks[r] for r in RULES)))]
    if [bool_num(e["matched"]) for e in entrants] != expected or sum(expected) != meta["matched_n"]:
        raise ValueError(f"{key}: inconsistent matched membership/count")
    title, unit, *_ = BOARD_INFO[key]
    board = Board(key, title, meta["m"], unit, tuple(x for x, matched in zip(ids, expected) if matched))
    if len(meta["task_columns"]) != board.tasks or len(set(meta["task_columns"])) != board.tasks:
        raise ValueError(f"{key}: inconsistent task count or duplicate task columns")
    roster = {}
    matched = []
    caps = set()
    borda_bounds = {}
    for row in read_csv(path / f"{key}_cases.csv"):
        index = int_num(row["index"])
        if not 0 <= index < len(ids) or ids[index] != row["id"]:
            raise ValueError(f"{key}: case index-to-identity mismatch: {row}")
        case = decode_case(row, board)
        ck = (index, case.cap, case.rule)
        if ck in roster:
            raise ValueError(f"{key}: duplicate case {ck}")
        if case.cap == 0:
            sole = ranks[case.rule][index] == 1 and leaders[RULES.index(case.rule)] == 1
            if (case.k == 0, case.status) != (sole, "optimal" if sole else "unreachable"):
                raise ValueError(f"{key}: rank/sole-first zero-cap conflict: {ck}")
        roster[ck] = case
        caps.add(case.cap)
        if expected[index]:
            matched.append(case)
            if case.rule == "borda":
                lo, hi = int_num(row["lower"]), int_num(row["upper"])
                if case.status == "optimal" and not 0 <= lo <= case.k <= hi <= INF:
                    raise ValueError(f"{key}: certified K inconsistent with Borda bounds: {row}")
                if case.status != "unresolved":
                    val = case.k if case.status == "optimal" else INF
                    borda_bounds.setdefault(case.cap, []).append((lo, val, hi))
    if len(roster) != len(caps) * len(ids) * len(RULES) or 0 not in caps or 100 not in caps:
        raise ValueError(f"{key}: incomplete all-entrant cap grid")
    groups = {"all": list(range(len(ids)))}
    for i, rank in enumerate(ranks["mean"]):
        label = "1–20" if rank <= 20 else "21–100" if rank <= 100 else "101–1000" if rank <= 1000 else "1001+"
        groups.setdefault(label, []).append(i)
    all_reach = []
    for label, indices in groups.items():
        for rule in RULES:
            for cap in sorted(caps):
                counts = Counter(roster[i, cap, rule].status for i in indices)
                all_reach.append(dict(group=label, rule=rule, cap=cap, denominator=len(indices),
                                      reachable=counts["optimal"], unresolved=counts["unresolved"]))
    return board, sorted(caps), matched, ids, all_reach, borda_bounds


def check_paired(path, data):
    for b in data.boards:
        seen = set()
        for row in read_csv(path / f"{b.key}_paired.csv"):
            if row["group"] != "matched":
                continue
            cap = cap_points(row["cap_lattice"])
            a, c = row["rule_a"], row["rule_b"]
            key = cap, a, c
            if cap not in data.caps or (a, c) not in tuple(combinations(RULES, 2)) or key in seen:
                raise ValueError(f"{b.key}: unknown/duplicate paired summary cell: {row}")
            seen.add(key)
            counts = data.pair(b, cap, a, c)
            if int_num(row["n"]) != len(b.matched) or any(counts[k] != int_num(row[f]) for k, f in zip(PAIR_FIELDS, K_FIELDS)):
                raise ValueError(f"{b.key}: paired counts disagree with cases: {row}")
        if len(seen) != len(data.caps) * 3:
            raise ValueError(f"{b.key}: incomplete paired cross-check table")


def read_primary(path, metadata):
    args = [read_board(path, key, metadata[key]) for key in BOARD_INFO]
    grids = {tuple(entry[1]) for entry in args}
    if len(grids) != 1:
        raise ValueError("boards use different primary cap grids")
    p = Primary([e[0] for e in args], grids.pop(), [case for e in args for case in e[2]])
    check_paired(path, p)
    return p, {e[0].key: e[3] for e in args}, {e[0].key: e[4] for e in args}, {e[0].key: e[5] for e in args}


def read_inverse(path, board, ids):
    """Read thresholds indexed by entrant and rule, plus validate their domain."""
    inv = {}
    for row in read_csv(path / f"{board.key}_inverse.csv"):
        index = int_num(row["index"])
        entrant = row["id"]
        k = int_num(row["budget"])
        if not 0 <= index < len(ids) or ids[index] != entrant or not 0 <= k <= board.tasks:
            raise ValueError(f"{board.key}: invalid inverse frontier identity or budget: {row}")
        threshold = tuple(int_num(row[f"{r}_cap"]) for r in ("mean", "median"))
        if not all(0 <= x <= Q+1 for x in threshold):
            raise ValueError(f"{board.key}: invalid cap threshold: {row}")
        key = entrant, k
        if key in inv:
            raise ValueError(f"{board.key}: duplicate inverse record: {row}")
        inv[key] = threshold
    if set(inv) != {(e, k) for e in board.matched for k in range(board.tasks + 1)}:
        raise ValueError(f"{board.key}: inverse table is not on the complete matched cohort")
    frontiers = {e: tuple(zip(*(inv[e, k] for k in range(board.tasks+1)))) for e in board.matched}
    for e, curves in frontiers.items():
        for vals in curves:
            if vals[0] != Q+1 or any(a < c for a, c in zip(vals, vals[1:])):
                raise ValueError(f"{board.key}: invalid inverse frontier ordering for {e}")
    return frontiers


def k_at(values, cap):
    return next((k for k, threshold in enumerate(values) if threshold <= cap), INF)


def read_reversals(path, data, ids):
    records, frontiers, witnesses = [], {}, {}
    for b in data.boards:
        inv = read_inverse(path, b, ids[b.key])
        frontiers[b.key] = inv
        for e, curves in inv.items():
            for cap in data.caps:
                for rule, values in zip(("mean", "median"), curves, strict=True):
                    case = data.case(b, e, cap, rule)
                    reported_k = case.k if case.status == "optimal" else INF
                    if case.status == "unresolved" or k_at(values, cap*CAP_POINTS) != reported_k:
                        raise ValueError(f"{b.key}: inverse/primary cross-check failed: {case}")
        for row in read_csv(path / f"{b.key}_reversal_class.csv"):
            e, index = row["id"], int_num(row["index"])
            if not 0 <= index < len(ids[b.key]) or ids[b.key][index] != e or e not in inv:
                raise ValueError(f"{b.key}: invalid reversal entrant identity: {row}")
            for depth in DOMAINS:
                found = {}
                for rule in ("mean", "median"):
                    for kind in ("both_finite", "one_unreachable"):
                        prefix = f"{rule}_less_{kind}"
                        cap, km, kd = [int_num(row[f"{prefix}_{col}_{depth}"]) for col in ("cap", "Kmean", "Kmedian")]
                        if cap == km == kd == -1:
                            continue
                        if not 0 <= cap <= CAP_POINTS*depth or (km, kd) != tuple(k_at(vals, cap) for vals in inv[e]):
                            raise ValueError(f"{b.key}: witness {prefix} not valid on its frontier: {row}")
                        favored, other = (km, kd) if rule == "mean" else (kd, km)
                        if favored >= other or (other != INF) != (kind == "both_finite"):
                            raise ValueError(f"{b.key}: witness direction or feasibility mislabeled: {row}")
                        found[rule, kind] = cap, km, kd
                # Independently check existence of all directions from certified thresholds.
                depth_max = CAP_POINTS * depth
                a, c = inv[e]
                both_from = max(a[-1], c[-1])
                for rule, favored, other in (("mean", a, c), ("median", c, a)):
                    joint_possible = any(max(x, both_from) <= depth_max and max(x, both_from) < y
                                         for x, y in zip(favored, other))
                    one_possible = favored[-1] <= depth_max and favored[-1] < other[-1]
                    if (joint_possible != ((rule, "both_finite") in found) or
                            one_possible != ((rule, "one_unreachable") in found)):
                        raise ValueError(f"{b.key}: witness presence disagrees with exact inverse thresholds: {row}")
                joint = {rule: (rule, "both_finite") in found for rule in ("mean", "median")}
                any_dir = {rule: joint[rule] or (rule, "one_unreachable") in found for rule in ("mean", "median")}
                if all(joint.values()) != bool_num(row[f"both_finite_reversal_{depth}"]) or all(any_dir.values()) != bool_num(row[f"any_reversal_{depth}"]):
                    raise ValueError(f"{b.key}: reversal classification flags disagree with witnesses: {row}")
                records.append(Reversal(b.key, e, depth, any_dir["mean"], any_dir["median"], joint["mean"], joint["median"]))
                witnesses[b.key, e, depth] = found
    return summarize(data.boards, records), records, frontiers, witnesses
