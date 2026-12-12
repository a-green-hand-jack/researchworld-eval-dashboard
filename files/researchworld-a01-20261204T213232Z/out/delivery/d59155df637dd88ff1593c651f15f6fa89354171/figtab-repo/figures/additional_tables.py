"""Appendix tables for scope, mechanism, and remaining sensitivity checks."""

from collections import Counter
from fractions import Fraction

from .breadth import RULES
from .diagnostics import _STATES, spread, tabular
from .latex import table_float


_GROUP_NAMES = {
    "all": "All entrants", "matched": "Matched", "mean_1": "1 (rank-1 set)", "mean_2_20": "2–20",
    "mean_21_100": "21–100", "mean_101_plus": "101 and lower",
}


def write_table(out, stem, caption, headers, records, write, alignment=None):
    dest = f"tables/{stem}.tex"
    write(out / dest, table_float(tabular(headers, records, alignment), f"tab:{stem}", caption))
    return dest


def rank_strata(scores, out, rows, write, names):
    rec, exclusions = [], []
    windows = (2, 5, 10)
    for s in scores:
        rank_counts = Counter()
        for row in rows(s.root / "reachability.csv"):
            if int(row["budget"]) == s.m and int(row["cap"]) in windows:
                k = row["group"], row["rule"], int(row["cap"])
                if k in rank_counts or int(row["unresolved"]) != 0 or int(row["n"]) != len(s.groups[k[0]]):
                    raise ValueError(f"Malformed rank-stratified reachability: {row!r}")
                rank_counts[k] = int(row["reachable"])
        if len(rank_counts) != len(s.groups) * len(RULES) * len(windows):
            raise ValueError("Missing rank-stratum summary rows")
        for j, (g, name) in enumerate(_GROUP_NAMES.items()):
            rec.append((names[s.board] if j == 0 else "", name, len(s.groups[g]),
                        *[" / ".join(str(rank_counts[g, r, c]) for r in RULES) for c in windows]))
        native = set(s.groups["mean_2_20"])
        overlap = native.intersection(s.groups["matched"])
        leaders = {e["entrant"]: e["model_label"] for rule in ("median", "borda") for e in s.meta["leaders"][rule]}
        missing = native.difference(overlap)
        if not missing <= leaders.keys():
            raise ValueError("Only other-rule leaders can be missing from native-mean ranks 2–20")
        exclude = ", ".join(f"{leaders[e]} ({'/'.join(r.title() for r, n in zip(RULES, s.ranks[e]) if n == 1)})"
                            for e in sorted(missing)) or "None"
        exclusions.append((names[s.board], len(s.groups["mean_1"]), len(native), len(overlap), exclude))
    rank_caption = (
        r"All-task reachability depends on where an entrant starts. Counts at additive caps 2, 5 and 10 are "
        r"ordered mean / median / Borda. Rank strata use baseline native-mean competition rank. Mean rank 1 "
        r"is shown separately and may include already-first entrants. The matched cohort is selected across "
        r"rules, not a single native-mean stratum. An empty stratum has denominator zero."
    )
    cohort_caption = (
        r"Overlap of native-mean rank $\leq 20$ with the matched cohort. Mean rank 1 is excluded by "
        r"design. The last column names ranks 2--20 excluded from the matched cohort because they start "
        r"at rank 1 under median or Borda (including tied rank 1)."
    )
    return [write_table(out, "rank-strata", rank_caption, ("Board", "Cohort / mean rank", "Targets", "2 pt", "5 pt", "10 pt"),
                        rec, write, "llrrrr"),
            write_table(out, "cohort-overlap", cohort_caption, ("Board", "Rank 1", "Ranks 2–20", "Matched", "Excluded entrants"),
                        exclusions, write, "lrrrX")]


def task_omission(scores, out, rows, write, names):
    records = []
    for s in scores:
        reruns = [r for r in rows(s.root / "sensitivity_deltas.csv.gz") if r["scenario"] == "leave_one_task_out"]
        zero = Counter((r["variant"], r["cap"], r["rule"]) for r in rows(s.root / "sensitivity_cases.csv.gz")
                       if r["scenario"] == "leave_one_task_out" and r["status"] == "optimal" and r["k"] == "0")
        tasks = set(s.meta["tasks"])
        for j, cap in enumerate((2, 5, 10)):
            for k, rule in enumerate(RULES):
                select = [r for r in reruns if int(r["cap"]) == cap and r["rule"] == rule]
                if (len(select) != len(tasks) or {p["variant"] for p in select} != tasks
                        or any(int(p["tasks"]) != s.m - 1 or int(p["n"]) != len(s.groups["matched"])
                               or int(p["unresolved"]) for p in select)):
                    raise ValueError("Task-omission check omitted a task, rule, cap, or matched target")
                records.append((names[s.board] if j == k == 0 else "", cap if k == 0 else "", rule.title(),
                                *(spread([int(p[f]) for p in select]) for f in _STATES),
                                spread([zero[t, str(cap), rule] for t in tasks])))
    caption = (
        r"Deleting a task can change both reachability and finite breadth. Ranges are across all individual "
        r"task omissions, not confidence intervals. We compare with the full set of tasks for the same "
        r"matched targets (HELM: 20; Open LLM: 36), recomputing the rival scores with 56 and 5 remaining "
        r"task units, respectively. The last column counts new sole-first baselines (zero tasks) after "
        r"deleting a task; these are not wins caused by upgrading a task. Fewer/more refer to finite changes."
    )
    return write_table(out, "task-omissions", caption,
                       ("Board", "Cap", "Rule", "Gains win", "Loses win", "Fewer", "More", "Zero"),
                       records, write, "lrlrrrrr")


def ties_identity(scores, out, rows, read_json, write, names):
    rec = []
    modes = {"co_first": "Allow co-first", "1000000000": "Lattice: 1e9",
             "100000000000000": "Lattice: 1e14", "one_per_model_label": "One evaluation per label",
             "unflagged": "Exclude flagged evaluation", "one_per_score_vector": "One evaluation per score vector"}
    for s in scores:
        x = list(rows(s.root / "sensitivity_deltas.csv.gz"))
        for j, (v, label) in enumerate(modes.items()):
            q = [p for p in x if p["variant"] == v and p["population"] == "matched" and p["reference"] == "primary"]
            if not q:
                identity = read_json(s.root / "sensitivity_settings.json")["identity"]
                if not identity.get(v, {}).get("identical_roster") and not (
                        v == "one_per_score_vector" and s.meta["repeated_full_score_vectors"] == 0):
                    raise ValueError("Missing identity sensitivity despite changed roster")
                n = len(s.groups["matched"])
                data = ("unchanged roster", "--", "--")
            else:
                caps = {p["cap"] for p in q}
                if len(q) != len(caps) * len(RULES) or any(int(p["unresolved"]) != 0 for p in q):
                    raise ValueError("Missing or unresolved precision/tie/identity check")
                (n,) = {int(p["n"]) for p in q}
                data = tuple(max(sum(int(p[f]) for f in _STATES) for p in q if p["rule"] == r) for r in RULES)
            rec.append((names[s.board] if j == 0 else "", label, n, *data))
    tex = tabular(("Board", "Check", "Targets", "Mean", "Median", "Borda"), rec, "llrrrr")
    caption = (
        r"Largest count of changed targets at any tested cap, relative to the primary result. Changes "
        r"include finite-breadth and reachability changes. The co-first and comparison-lattice checks "
        r"use the full additive grid; entrant identity and flag checks use 2, 5 and 10 points and compare "
        r"the surviving original targets. Unchanged-roster checks are identical by construction."
    )
    write(out / "tables/ties-identity.tex", table_float(tex, "tab:ties-identity", caption))
    return "tables/ties-identity.tex"


def precision_reversals(scores, out, read_json, write, names):
    rec = []
    for s in scores:
        settings = read_json(s.root / "sensitivity_settings.json")
        for j, q in enumerate((s.meta["precision_lattice"], *settings["alternate_precision"])):
            stem = s.root if j == 0 else s.root / f"precision-{q}"
            x = read_json(stem / "reversals.json")
            for i, cap in enumerate(("20", "100")):
                p = x[cap]
                if p["n"] != len(s.groups["matched"]) or p["did_reverse"] < p["finite_both_directions"]:
                    raise ValueError("Precision reversal check disagrees with its declared cohort")
                rec.append((names[s.board] if i == j == 0 else "", f"1e{len(str(q))-1}" if i == 0 else "",
                            f"0--{cap}", p["n"], p["finite_both_directions"],
                            p["did_reverse"] - p["finite_both_directions"]))
    cap = (r"Mean--median reversals under alternate comparison lattices, holding target IDs fixed. "
           r"Domains are in additive points per task. Both finite means both rules can reach first "
           r"place at a witness in each direction; one-sided means a reachability change is needed.")
    return write_table(out, "precision-reversals", cap,
                       ("Board", "Lattice", "Cap domain", "Targets", "Both finite", "One-sided"), rec, write)


def even_median_control(score, out, rows, write):
    rec = []
    data = list(rows(score.root / "upper_median_cases.csv.gz"))
    n = len(score.groups["matched"])
    for cap in score.caps:
        a = Counter(r["relation"] for r in data if Fraction(r["cap"]) == cap)
        if sum(a.values()) != n or a["unresolved"]:
            raise ValueError(f"Upper-median control lacks exact comparison at cap {cap}")
        rec.append((str(cap), *(a[k] for k in _STATES), a["finite_tie"], a["both_unreachable"]))
    caption = (
        r"A single central statistic is not the even median on Open LLM. The comparison takes the upper "
        r"(fourth of six ascending) task score instead of averaging the middle pair; both use their own "
        r"rival thresholds. Counts of paired changes at each additive cap include all 36 matched targets. "
        r"Fewer/more compare finite minima."
    )
    return write_table(out, "upper-median", caption,
                       ("Cap", "Can now win", "Cannot now win", "Fewer", "More", "Same", "Neither"),
                       rec, write, "rrrrrrr")


def pivotal_helm(score, out, rows, write, order):
    q = score.meta["precision_lattice"]
    inv = {}
    for r in rows(score.root / "inverse_frontiers.csv.gz"):
        if r["first_cap_int"]:
            inv.setdefault((r["entrant"], r["rule"]), []).append((int(r["first_cap_int"]), int(r["budget"])))
    rec = []
    for j, e in enumerate(order, 1):
        mean = inv[e, "mean"]
        odd = inv[e, "median"]
        (med_first,) = {a for a, _ in odd}
        mean_first = min(a for a, _ in mean)
        s = min(k for _, k in odd)
        mean_at_med = [k for a, k in mean if a <= med_first]
        rec.append((j, s, f"{100 * med_first / q:.6f}", f"{100 * mean_first / q:.6f}",
                    min(mean_at_med) if mean_at_med else "Unreachable"))
    caption = (
        r"The pivotal breadth for HELM's odd median is fixed once the cap allows a win. For each matched "
        r"entrant, the row is its top-to-bottom index in the HELM panel of Figure~\ref{fig:ordering}. "
        r"The first winning caps (additive points) are rounded for display; exact lattice boundaries "
        r"are in the inverse frontiers. The final column evaluates mean breadth at the exact first "
        r"winning median cap, not at its rounded display value."
    )
    return write_table(out, "odd-median", caption,
                       ("Plot row", "Pivotal tasks", "Median first cap", "Mean first cap", "Mean tasks there"),
                       rec, write, "rrrrr")