#!/usr/bin/env python3
"""Render exact whole-answer and shared-budget controls from certified follow-ups."""

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from json import dumps, loads
from math import comb, isclose, sqrt
from pathlib import Path
from statistics import fmean
from tempfile import TemporaryDirectory

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D

from evidence import RULES
from read_audit import INF, bool_num, cap_points, int_num, read_csv, read_primary
from render_diagnostics import CAPS, block, tex_table
from render_primary import sha256
from reversal import DOMAINS
from verify_artwork import check_artwork

ARM_STYLE = {
    "oracle": ("Oracle", "#171717", "-", "o", 2.0, 4.4),
    "random": ("Random", "#0072B2", "--", "v", 1.2, 3.3),
    "headroom": ("Lowest score", "#B64800", ":", "^", 1.15, 3.7),
    "one_step": ("One-step gain", "#007A5A", "-.", "s", 1.2, 4.0),
}


def fixed_rows(source, data, b, ids, budgets):
    groups = defaultdict(dict)
    for row in read_csv(source / f"{b.key}_fixed_budget.csv"):
        cap, k, r = cap_points(row["cap_lattice"]), int_num(row["budget"]), row["rule"]
        i, e = int_num(row["index"]), row["id"]
        key = cap, k, r
        if not 0 <= i < len(ids) or ids[i] != e or e not in b.matched or cap not in CAPS or r not in RULES or k not in budgets or e in groups[key]:
            raise ValueError(f"invalid, out-of-cohort or duplicate fixed-budget row: {row}")
        case = data.case(b, e, cap, r)
        K = case.k if case.status == "optimal" else INF
        if case.status == "unresolved" or K != int_num(row["optimal_k"]):
            raise ValueError(f"primary K mismatch: {row}")
        o, h, s, trials, wins = [int_num(row[col]) for col in ("oracle_success", "headroom_success", "one_step_success", "draws", "successes")]
        exact = b.key == "openllm"
        if (bool_num(row["exact"]) != exact or trials != (comb(b.tasks, k) if exact else 10_000) or
                o != int(K <= k) or not 0 <= h <= o or not 0 <= s <= o or not 0 <= wins <= trials*o):
            raise ValueError(f"experiment arms or trial counts inconsistent: {row}")
        p = float(row["random_success"])
        if abs(p-wins/trials) > 1e-12 or (k == b.tasks and not o == h == s == p):
            raise ValueError(f"probability or full-budget endpoint does not agree with oracle: {row}")
        groups[key][e] = o, h, s, p, trials
    expected = {(c,k,r) for c in CAPS for k in budgets for r in RULES}
    if set(groups) != expected or any(set(group) != set(b.matched) for group in groups.values()):
        raise ValueError(f"{b.key}: incomplete fixed-budget cohort")
    checked = {}
    for row in read_csv(source / f"{b.key}_fixed_budget_summary.csv"):
        key = cap_points(row["cap_lattice"]), int_num(row["budget"]), row["rule"]
        if key not in expected or key in checked:
            raise ValueError(f"{b.key}: duplicate or unknown summary cell {key}")
        o, h, s, p, trial = zip(*groups[key].values())
        n = len(b.matched)
        listed = [int_num(row[col]) for col in ("n", "oracle_successes", "headroom_successes", "one_step_successes")]
        rand, se = [float(row[f"random_{col}"]) for col in ("mean", "mc_se")]
        calc_se = sqrt(sum(v*(1-v)/m for v, m in zip(p, trial, strict=True)))/n if b.key == "helm" else 0
        if listed != [n, sum(o), sum(h), sum(s)] or not isclose(rand, fmean(p), abs_tol=1e-12) or not isclose(se, calc_se, abs_tol=1e-12):
            raise ValueError(f"{b.key}: fixed-budget aggregate does not match cases {key}")
        checked[key] = {"oracle": sum(o), "headroom": sum(h), "one_step": sum(s), "random": rand, "mc_se": se}
    if set(checked) != expected:
        raise ValueError(f"{b.key}: incomplete fixed-budget aggregate")
    return checked


def draw_fixed(b, results, budgets, path):
    w, h, fs = 5.5, 3.95, 9.22
    with plt.rc_context({"font.family": "DejaVu Sans", "font.size": fs, "axes.titlesize": fs,
                         "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": .65,
                         "xtick.major.size": 2.0, "ytick.major.size": 2.0, "xtick.major.pad": 2.3,
                         "ytick.major.pad": 2.3, "xtick.labelsize": fs, "ytick.labelsize": fs,
                         "pdf.fonttype": 42}):
        fig = plt.figure(figsize=(w,h))
        fig.text(.5,.96,f"{b.title} (matched n = {len(b.matched)})",ha="center",weight="bold")
        handles = [Line2D([], [], color=c, ls=ls, marker=m, lw=lw, ms=ms, mfc="white", label=name)
                   for name, c, ls, m, lw, ms in ARM_STYLE.values()]
        fig.legend(handles=handles, ncols=4, loc="upper center", bbox_to_anchor=(.5,.944), frameon=False,
                   handlelength=1.7, columnspacing=1.15)
        x0, gap, pad = .57, .28, .39
        span = (w-x0-2*gap-pad)/3
        for row, rule in enumerate(RULES):
            y0 = .45 + (2-row)*1.0
            fig.text((w-.17)/w,(y0+.34)/h,rule.title(),va="center",ha="center",weight="bold",rotation=270)
            for col, cap in enumerate(CAPS):
                left = x0 + col*(span+gap)
                ax = fig.add_axes((left/w,y0/h,span/w,.68/h))
                if row == 0:
                    ax.set_title(f"{cap} score points", pad=5)
                ax.set_axisbelow(True)
                ax.grid(axis="y",color="#D7D7D7",linewidth=.5)
                ticks = budgets if b.tasks <= 6 else (1,20,40,57)
                ax.set(xlim=(1-.06*b.tasks, b.tasks+.036*b.tasks), ylim=(-8,109), yticks=(0,50,100), xticks=ticks)
                ax.tick_params(labelleft=col==0, left=col==0, labelbottom=row==2, bottom=row==2)
                for arm, (_, c, ls, m, lw, ms) in ARM_STYLE.items():
                    cells = [results[cap,k,rule] for k in budgets]
                    n = len(b.matched)
                    y = [100*cell[arm]/(1 if arm == "random" else n) for cell in cells]
                    ax.plot(budgets,y,color=c,ls=ls,marker=m,lw=lw,ms=ms,mfc="white",mew=.7)
                    if arm == "random" and b.key == "helm":
                        ax.errorbar(budgets,y,yerr=[100*cell["mc_se"] for cell in cells],fmt="none",ecolor=c,
                                    elinewidth=.6,capsize=1.4,capthick=.6)
        fig.text(.098/w,1.75/h,"Sole-first success (%)", rotation=90,ha="center",va="center")
        fig.text(.51,.105/h,f"Shared support size ({b.budget_unit})",ha="center",va="center")
        fig.savefig(path, metadata={"CreationDate": None, "ModDate": None})
        plt.close(fig)


def mc_se_cell(probability_se):
    """Show a positive sub-centesimal MC SE as a bound, never as zero."""
    pp = 100 * probability_se
    return r"$<0.01$" if 0 < pp < .01 else f"{pp:.2f}"


def anchor_tex(data, rows):
    out = []
    for b in data.boards:
        k, cap = (10 if b.key == "helm" else 2), 5
        n = len(b.matched)
        if out:
            out.append(r"\addlinespace")
        out.append(block(f"{b.title}: {cap} points, {k} {b.budget_unit} ($n={n}$)", 6))
        for r in RULES:
            d = rows[b.key][cap,k,r]
            out.append(f'{r.title()} & {d["oracle"]} & {100*d["random"]:.2f} & '
                       + (mc_se_cell(d["mc_se"]) if b.key == "helm" else "---")
                       + f' & {d["headroom"]} & {d["one_step"]}')
    return tex_table("lrrrrr",r"Rule & Oracle & Random (\%) & MC SE (pp) & Lowest score & One-step",out)


def whole_answer_tex(source, b, ids):
    named = ("mean_less_both_finite", "median_less_both_finite", "mean_less_one_unreachable", "median_less_one_unreachable")
    records = read_csv(source / "helm_whole_answer_reversal_class.csv")
    baseline = read_csv(source / "helm_reversal_class.csv")
    expected = set(b.matched)
    totals = defaultdict(Counter)
    same = {d: [set(), set()] for d in DOMAINS}
    for kind, rows in (("Additive display cap", baseline), ("Whole-answer cap", records)):
        if len(rows) != len(expected) or {r["id"] for r in rows} != expected:
            raise ValueError(f"incomplete whole-answer comparison for {kind}")
        for r in rows:
            i, e = int_num(r["index"]), r["id"]
            if not 0 <= i < len(ids) or ids[i] != e:
                raise ValueError(f"identity mismatch: {r}")
            for d in DOMAINS:
                present = []
                for prefix in named:
                    if kind == "Whole-answer cap":
                        a, c = [int_num(r[f"{prefix}_{col}_{d}"]) for col in ("num","den")]
                        if (a,c) == (-1,-1):
                            present.append(False)
                            continue
                        if not 0 <= a <= c or c <= 0 or 100*Fraction(a,c) > d:
                            raise ValueError(f"invalid exact whole-answer cap: {r}")
                        present.append(True)
                    else:
                        present.append(int_num(r[f"{prefix}_cap_{d}"]) >= 0)
                joint = present[0] and present[1]
                any_rev = (present[0] or present[2]) and (present[1] or present[3])
                if joint != bool_num(r[f"both_finite_reversal_{d}"]) or any_rev != bool_num(r[f"any_reversal_{d}"]):
                    raise ValueError(f"inconsistent reversal types: {r}")
                totals[kind,d]["joint"] += joint
                totals[kind,d]["needs"] += any_rev and not joint
                if joint:
                    same[d][int(kind=="Whole-answer cap")].add(e)
    rows = []
    for d in DOMAINS:
        for i, kind in enumerate(("Additive display cap","Whole-answer cap")):
            t = totals[kind,d]
            rows.append(f'{"0--"+str(d) if i==0 else ""} & {kind} & {t["joint"]} & {t["needs"]} & {t["joint"]+t["needs"]}')
    shared = {d: sorted(x & y) for d,(x,y) in same.items()}
    return tex_table("rlrrr",r"Cap range & HELM response & Both feasible & Needs failure & Any reversal",rows), shared


def upper_median_tex(source, data, b, ids):
    grouped = defaultdict(dict)
    for row in read_csv(source / "openllm_upper_median.csv"):
        i, e, cap, k = int_num(row["index"]), row["id"], cap_points(row["cap_lattice"]), int_num(row["k"])
        if not 0 <= i < len(ids) or ids[i] != e or e not in b.matched or e in grouped[cap] or (not 0 <= k <= b.tasks and k != INF):
            raise ValueError(f"upper-median identity or K error: {row}")
        grouped[cap][e] = k
    if set(grouped) != set(data.caps) or any(set(rows) != set(b.matched) for rows in grouped.values()):
        raise ValueError("incomplete upper-median cohort/grid")
    rows = []
    for cap in data.caps:
        a = [data.case(b,e,cap,"median").k for e in b.matched]
        u = [grouped[cap][e] if grouped[cap][e] != INF else None for e in b.matched]
        vals = [cap, sum(k is not None for k in a), sum(k is not None for k in u),
                sum(x != y for x,y in zip(a,u)), sum(x is None and y is not None for x,y in zip(a,u)),
                sum(x is not None and y is None for x,y in zip(a,u))]
        rows.append(" & ".join(map(str,vals)))
    return tex_table("rrrrrr",r"Cap & Standard reach & Upper reach & Changed $K$ & Reach gain & Reach loss",rows)


def cohort_slice_tex(source, data, ids):
    """Check the analysis crosswalk against the same entrant-level frontiers."""
    digest = {}
    for row in read_csv(source / "mean_rank_reversal_slice.csv"):
        key = row["board"], row["cohort"], int_num(row["cap_domain_points"])
        if key in digest:
            raise ValueError(f"duplicated reversal slice: {row}")
        digest[key] = [int_num(row[c]) for c in ("n", "any_reversal", "both_finite_reversal", "requires_unreachability")]
    rows = []
    for b in data.boards:
        if rows:
            rows.append(r"\midrule")
        rows.append(block(b.title, 6))
        ranks = {r["id"]: int_num(r["mean_rank"]) for r in read_csv(source / f"{b.key}_entrants.csv")}
        source_rows = read_csv(source / f"{b.key}_reversal_class.csv")
        if {r["id"] for r in source_rows} != set(b.matched) or len(source_rows) != len(b.matched):
            raise ValueError(f"{b.key}: target-selection comparison not on primary matched cohort")
        for r in source_rows:
            i = int_num(r["index"])
            if not 0 <= i < len(ids[b.key]) or ids[b.key][i] != r["id"]:
                raise ValueError(f"{b.key}: target-selection index and identity disagree: {r}")
        for d in DOMAINS:
            for i, (sel, label) in enumerate((("any_rule_matched", "Any-rule matched"),
                                             ("native_mean_rank_le_20", "Mean top-20 subset"))):
                cases = [r for r in source_rows if i == 0 or ranks[r["id"]] <= 20]
                n = len(cases)
                any_rev = sum(bool_num(r[f"any_reversal_{d}"]) for r in cases)
                joint = sum(bool_num(r[f"both_finite_reversal_{d}"]) for r in cases)
                reported = digest.pop((b.key, sel, d))
                if reported != [n, any_rev, joint, any_rev-joint]:
                    raise ValueError(f"{b.key}: target-selection result doesn't match source IDs for {sel}/{d}")
                rows.append(f'{"0--"+str(d) if i==0 else ""} & {label} & {n} & {joint} & {any_rev-joint} & {any_rev}')
    if digest:
        raise ValueError(f"unexpected reversal selection rows: {digest}")
    return tex_table("rlrrrr",r"Cap range & Targets & $n$ & Both feasible & Needs failure & Any reversal",rows)


def render(source, out):
    data, ids, _, _ = read_primary(source, loads((source/"metadata.json").read_text(encoding="utf-8")))
    cols = {}
    with TemporaryDirectory() as tmp:
        stage = Path(tmp)
        for b in data.boards:
            ks = (1,5,10,20,40,57) if b.key == "helm" else (1,2,3,4,6)
            cols[b.key] = fixed_rows(source, data, b, ids[b.key], ks)
            path = stage/f"fixed-budget-{b.key}.pdf"
            draw_fixed(b, cols[b.key], ks, path)
            check_artwork(path,396,8)
        (stage/"fixed-budget-anchors.tex").write_text(anchor_tex(data,cols),encoding="utf-8")
        table, shared = whole_answer_tex(source,data.boards[0],ids["helm"])
        (stage/"whole-answer-reversals.tex").write_text(table,encoding="utf-8")
        (stage/"upper-median.tex").write_text(upper_median_tex(source,data,data.boards[1],ids["openllm"]),encoding="utf-8")
        (stage/"reversal-cohorts.tex").write_text(cohort_slice_tex(source,data,ids),encoding="utf-8")
        source_names = ["metadata.json","helm_whole_answer_reversal_class.csv","openllm_upper_median.csv","mean_rank_reversal_slice.csv"]
        source_names += [f"{b.key}_{item}.csv" for b in data.boards for item in ("cases","entrants","paired","reversal_class","fixed_budget","fixed_budget_summary")]
        manifest = {"inputs": {n: sha256(source/n) for n in source_names},
                    "outputs": {a.name: sha256(a) for a in sorted(stage.iterdir())},
                    "both_feasible_helm_reversals_in_both_responses":shared}
        (stage/"followups-render.json").write_text(dumps(manifest,indent=2)+"\n",encoding="utf-8")
        out.mkdir(parents=True,exist_ok=True)
        for a in stage.iterdir():
            (out/a.name).write_bytes(a.read_bytes())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("analysis_results",type=Path)
    p.add_argument("out",type=Path)
    args = p.parse_args()
    render(args.analysis_results,args.out)


if __name__ == "__main__":
    main()
