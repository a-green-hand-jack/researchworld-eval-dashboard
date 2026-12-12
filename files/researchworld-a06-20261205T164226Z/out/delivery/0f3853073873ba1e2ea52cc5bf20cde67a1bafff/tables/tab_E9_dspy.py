"""(E9, Table 3): real DSPy optimizer runs: the winner's reported score on the search items, its accuracy on the fresh truth items, the gap, the matched
response-matrix simulation range of the gap (same n and K, pools A and B, random search; made before the runs) and the one-sided 90% trace-based lower
bounds on the truth. One row per optimizer run, grouped by setting. Source: results/dspy_runs.csv (columns as results/SCHEMA.md).
The search items are drawn from the seed and n only, so runs with the same (n, seed) share one search set: the `set` column labels the distinct
(n, seed) pairs (S1..), and the facts file counts them. A bound is printed only when the logged trace is complete; a dagger marks a bound above the
measured fresh accuracy (`truth_ge_*_lo1` = 0: the bound failed on that run). Also writes <name>.facts.json (counts and means the text quotes)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tab_common import *

FILE = "dspy_runs.csv"
OPT = {"BootstrapFewShotWithRandomSearch": "BFSRS", "MIPROv2": "MIPROv2"}


def pct(x, d=1):
    return f(100 * x, d)


def bound(b, held):
    return "--" if pd.isna(b) else pct(b) + ("" if held == 1 else "$^\\dagger$")


def main():
    d = read(FILE)
    d["opt"] = d.optimizer.map(OPT)
    sets = sorted(set(zip(d.n, d.seed)))
    d["set"] = ["S%d" % (sets.index((n, s)) + 1) for n, s in zip(d.n, d.seed)]
    d["o"] = d.opt.map({"BFSRS": 0, "MIPROv2": 1})
    d = d.sort_values(["o", "train_eq_val", "n", "K", "seed"])
    lines = [SCALE_NOTE % ("tab_E9_dspy", FILE), "\\setlength{\\tabcolsep}{4pt}\n\\begin{tabular}{@{}lrrrrrrr@{}}\n\\toprule\n",
             header("seed, set", "reported", "fresh", "gap", "simulated gap|mean [2.5, 97.5\\%]", "true|improv.", "max-$t$|bound", "AKM|bound")]
    used = []
    for (opt, leak, n, K), g in d.groupby(["opt", "train_eq_val", "n", "K"], sort=False):
        title = f"{opt}{', train = search items' if leak else ''}, $n={int(n)}$, $K={int(K)}$"
        lines.append(f"\\midrule\n\\multicolumn{{8}}{{@{{}}l}}{{\\emph{{{title}}}}} \\\\\n")
        for _, r in g.iterrows():
            used.append(r)
            sim = f"{f(pts(r.sim_gap_mean))} [{f(pts(r.sim_gap_lo))}, {f(pts(r.sim_gap_hi))}]"
            lines.append(f"{int(r.seed)}, {r.set} & {pct(r.reported)} & {pct(r.truth)} & {f(pts(r.gap))} & {sim} & {f(pts(r.true_improvement))} & "
                         f"{bound(r.trace_maxt_lo1, r.truth_ge_maxt_lo1)} & {bound(r.trace_akm_lo1, r.truth_ge_akm_lo1)} \\\\\n")
    lines.append("\\bottomrule\n\\end{tabular}\n")
    cols = ["src_row", "run_id", "optimizer", "seed", "set", "n", "K", "K_requested", "train_eq_val", "reported", "truth", "truth_se", "gap", "sim_gap_mean", "sim_gap_lo",
            "sim_gap_hi", "gap_in_sim_range", "true_improvement", "trace_maxt_lo1", "trace_akm_lo1", "truth_ge_maxt_lo1", "truth_ge_akm_lo1"]
    rows = pd.DataFrame(used)[cols].assign(src_file=FILE)
    write_table("tab_E9_dspy", "".join(lines), rows, [FILE])
    # facts: the numbers the text quotes, all computed from the rows above
    nl = d[d.train_eq_val == 0]
    per_set = d.groupby("set").gap.mean()
    facts = {"source": FILE, "runs": int(len(d)), "distinct_search_sets": len(sets), "runs_by_set": {k: int(v) for k, v in d.groupby("set").size().items()},
             "gap_pts": {"mean_runs": float(pts(d.gap.mean())), "sd_runs": float(pts(d.gap.std())), "mean_of_set_means": float(pts(per_set.mean())),
                         "sd_of_set_means": float(pts(per_set.std())), "min": float(pts(d.gap.min())), "max": float(pts(d.gap.max())),
                         "mean_runs_without_leakage_variant": float(pts(nl.gap.mean()))},
             "gap_by_set_pts": {k: float(pts(v)) for k, v in per_set.items()},
             "sim_gap_mean_pts_runs": float(pts(d.sim_gap_mean.mean())),
             "runs_inside_sim_range": int(d.gap_in_sim_range.sum()),
             "maxt_bound": {"runs_with_bound": int(d.trace_maxt_lo1.notna().sum()), "bound_failed": int((d.truth_ge_maxt_lo1 == 0).sum())},
             "akm_bound": {"runs_with_bound": int(d.trace_akm_lo1.notna().sum()), "bound_failed": int((d.truth_ge_akm_lo1 == 0).sum())},
             "true_improvement_pts": {"mean": float(pts(d.true_improvement.mean())), "min": float(pts(d.true_improvement.min())), "max": float(pts(d.true_improvement.max()))},
             "reported_improvement_pts_mean": float(pts(d.reported_improvement.mean())) if "reported_improvement" in d else None}
    json.dump(facts, open(os.path.join(OUT_TAB, "tab_E9_dspy.facts.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
