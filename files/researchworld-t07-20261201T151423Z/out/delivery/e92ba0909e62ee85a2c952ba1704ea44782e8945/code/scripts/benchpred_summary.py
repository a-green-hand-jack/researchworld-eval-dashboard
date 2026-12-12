#!/usr/bin/env python3
"""Summary of the `benchpred` check (experiment-repo#4 item 3): the data repository's own implementations (BP_*, run by
benchpred_check.py on the same partitions, interp, S = all, k = 50) next to our methods on the SAME partitions, with the same
family bootstrap (merged files from bp_merge.py).  Exploratory.  `--cell` selects the cell (all: the headline cell interp S = all;
30, 10: the second cell interp S = 30 / 10), k = 50 throughout.

Writes <out>/benchpred_summary.csv (group level: ESS ratio, MAE, tau-b with CI, per method) and <out>/benchpred_contrasts.csv
(paired SADE - BP_x and BESTK - BP_x: MAE, tau-b, LOGESS).  A group row of a BP method uses only the group's benchmarks on which
that method ran on every partition of the check (`n_benchmarks`, `benchmarks`); `n_partitions` is the number of partitions of the
check (10 for the Open-LLM and low-signal benchmarks, 20 for HELM), not the 20 of the grid, so reference methods here differ from
`results/tidy` (same partitions as the check only).  A method may have finished on only some partitions of a benchmark (mmlu_pro: lasso, pirt, gpirt, metabench; bbh: gpirt):
the benchmark then enters that method's rows on the partitions where the method ran, for the method and every reference
(`bp_partitions_per_benchmark`), provided it ran on at least MINP = 3 partitions; `n_partitions` is the smallest count over the
benchmarks of the row.  Failures of a method (exceptions recorded by benchpred_check.py) are written to benchpred_errors*.csv.

usage: benchpred_summary.py --merged /hutian/results_merged --out results/tidy_bp [--B 1000]
"""
import argparse, copy, os, sys, glob
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aggregate as AG
from bpred import analysis as A

GROUPS = {"openllm_main": ["arc_challenge", "bbh", "ifeval", "mmlu_pro"],
          "helm": ["commonsense", "gsm", "legalbench", "math", "med_qa", "mmlu"],
          "low_signal": ["gpqa", "musr", "openllm_math"]}
REFS = ["SRS", "SRS_CAL_ISO", "SRS_DIFF", "SADE", "BESTK", "TINY_GP", "AP"]
ci, pval, sd = AG.ci, AG.pval, AG.sd
AG.FULLRANK = AG.FULLRANK | {"BESTK"}


MINP = 3


def has(part, m):
    return any(k.startswith(m + "__k") and not k.endswith("__var") for k in part["z"])


def subset(cells, m):
    """The cells of one benchmark restricted to the partitions on which method m ran."""
    sub = copy.copy(cells)
    sub.parts = [p for p in cells.parts if has(p, m)]
    return sub


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--merged", default="/hutian/results_merged")
    ap.add_argument("--out", default="results/tidy_bp")
    ap.add_argument("--B", type=int, default=1000)
    ap.add_argument("--cell", default="all", help="S of the interp cell: all, 30 or 10")
    a = ap.parse_args()
    cellname = "S" + a.cell
    suffix = "" if a.cell == "all" else "_" + cellname
    srows, crows, erows = [], [], []
    for g, bl in GROUPS.items():
        bl = [b for b in bl if os.path.isdir(os.path.join(a.merged, b))]
        cells = {b: A.Cells(b, "interp", a.cell, raw=a.merged) for b in bl}
        bl = [b for b in bl if len(cells[b]) > 0]
        for b in bl:
            for i, p in enumerate(cells[b].parts):
                for k, v in (p["meta"].get("benchpred") or {}).items():
                    if k.endswith("_error"):
                        erows.append(dict(group=g, benchmark=b, cell=cellname, partition=p["meta"]["part"], method=k[:-6], error=v))
        bpm = sorted({k.split("__k")[0] for c in cells.values() for p in c.parts for k in p["z"] if k.startswith("BP_") and "__k" in k and not k.endswith("__var")})
        for m in bpm:
            sub = {b: subset(cells[b], m) for b in bl}
            full = [b for b in bl if len(sub[b]) >= MINP]
            if not full:
                continue
            fu = sorted({f for b in full for f in sub[b].fams()})
            fi = {f: i for i, f in enumerate(fu)}
            C = A.fam_counts(fu, a.B, seed=sd(g, m, "bp") if a.cell == "all" else sd(g, m, "bp", a.cell))
            sg = {b: AG.bench_stats(sub[b], REFS + [m], [50], C, fi, brank=a.B, full_rank_ks=(50,))[0] for b in full}
            npart = int(min(len(sub[b]) for b in full))
            for mm in REFS + [m]:
                for met in ("ESS_RATIO", "MAE", "TAU"):
                    ds = [sg[b].get((mm, 50)) for b in full]
                    if any(d is None or met not in d for d in ds):
                        continue
                    arr = np.array([d[met] for d in ds])
                    v = np.exp(np.mean(np.log(arr), 0)) if met == "ESS_RATIO" else np.mean(arr, 0)
                    lo, hi = (np.exp(ci(np.log(v))) if met == "ESS_RATIO" else ci(v))
                    srows.append(dict(status="final", group=g, bp_method=m, method=mm, metric=met, value=float(v[0]), ci_lo=lo, ci_hi=hi,
                                      n_benchmarks=len(full), benchmarks=" ".join(full), n_partitions=npart,
                                      cell=cellname, bp_partitions_per_benchmark=" ".join(f"{b}:{len(sub[b])}" for b in full),
                                      n_families=len(fu), n_boot=len(v) - 1, exploratory=1))
            for ref in ("SADE", "BESTK", "SRS_CAL_ISO"):
                for met in ("MAE", "TAU", "LOGESS"):
                    per = []
                    for b in full:
                        dA, dB = sg[b].get((ref, 50)), sg[b].get((m, 50))
                        va = None if dA is None else (np.log(dA["ESS_RATIO"]) if met == "LOGESS" else dA.get(met))
                        vb = None if dB is None else (np.log(dB["ESS_RATIO"]) if met == "LOGESS" else dB.get(met))
                        if va is None or vb is None:
                            break
                        per.append(va - vb)
                    if len(per) != len(full):
                        continue
                    d = np.mean(per, 0)
                    lo, hi = ci(d)
                    crows.append(dict(status="final", group=g, contrast=f"{ref}_vs_{m}", metric=met, diff=float(d[0]), ci_lo=lo, ci_hi=hi,
                                      p_raw=pval(d), n_benchmarks=len(full), benchmarks=" ".join(full), n_partitions=npart, cell=cellname,
                                      bp_partitions_per_benchmark=" ".join(f"{b}:{len(sub[b])}" for b in full),
                                      n_families=len(fu), n_boot=len(d) - 1, exploratory=1))
        print(g, "done", flush=True)
    os.makedirs(a.out, exist_ok=True)
    pd.DataFrame(srows).to_csv(os.path.join(a.out, f"benchpred_summary{suffix}.csv"), index=False)
    pd.DataFrame(crows).to_csv(os.path.join(a.out, f"benchpred_contrasts{suffix}.csv"), index=False)
    pd.DataFrame(erows).to_csv(os.path.join(a.out, f"benchpred_errors{suffix}.csv"), index=False)


if __name__ == "__main__":
    main()
