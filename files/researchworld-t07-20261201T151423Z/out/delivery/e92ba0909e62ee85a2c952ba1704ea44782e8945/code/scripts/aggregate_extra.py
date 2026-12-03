#!/usr/bin/env python3
"""Extra exploratory contrasts requested in experiment-repo#4 (story-repo#7, #8); all post hoc, outside Holm.

  extra_contrasts.csv   group- and benchmark-level paired contrasts, S = all, interp and extrap, every k, family bootstrap (B = --B, the
                        rank metrics too):  SADE vs TINY_TUNED and SADE vs METABENCH (E1, E2: MAE, tau-b, LOGESS);
                        SADE vs SRS, SRS_CAL_LIN and SRS_CAL_ISO (E3-E5: tau-b, MAE, LOGESS), the latter for the extrapolation
                        tau-b yardstick question.
  extra_tie.csv         share of target pairs with exactly equal predictions (TIE of cells.csv, benchmark level there; here also the group
                        mean over benchmarks) of SRS, SRS_CAL_ISO, SRS_CAL_LIN, SADE, interp and extrap, S = all.
Group = equal-weight mean over the benchmarks of the group of the paired differences (LOGESS = difference of log ESS ratio).
usage: aggregate_extra.py --out results/tidy [--B 1000]
"""
import argparse, os, sys, glob
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aggregate as AG
import aggregate_adapt as AA
from bpred import analysis as A, data

ci, pval, sd = AG.ci, AG.pval, AG.sd
METH = ["SADE", "TINY_TUNED", "METABENCH", "SRS", "SRS_CAL_LIN", "SRS_CAL_ISO"]
AG.FULLRANK = AG.FULLRANK | set(METH)
PAIRS = {"E1_SADE_vs_TINYTUNED": ("SADE", "TINY_TUNED"), "E2_SADE_vs_METABENCH": ("SADE", "METABENCH"), "E3_SADE_vs_SRS": ("SADE", "SRS"),
         "E4_SADE_vs_SRSCALLIN": ("SADE", "SRS_CAL_LIN"), "E5_SADE_vs_SRSCALISO": ("SADE", "SRS_CAL_ISO")}
MET = ("MAE", "TAU", "LOGESS")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=A.RAW)
    ap.add_argument("--out", default="results/tidy")
    ap.add_argument("--B", type=int, default=1000)
    a = ap.parse_args()
    groups = {}
    for b in data.ALL:
        groups.setdefault(data.GROUP[b], []).append(b)
    rows = []
    for sp in ("interp", "extrap"):
        for g, bl in groups.items():
            cells = {b: A.Cells(b, sp, "all", raw=a.raw) for b in bl if glob.glob(os.path.join(a.raw, b, f"{sp}_Sall_p*.npz"))}
            if not cells:
                continue
            fu = sorted({f for c in cells.values() for f in c.fams()})
            fi = {f: i for i, f in enumerate(fu)}
            C = A.fam_counts(fu, a.B, seed=sd(g, sp, "extra"))
            ks = sorted(set.intersection(*[set(c.ks()) for c in cells.values()]))
            sg = {b: AG.bench_stats(c, METH, ks, C, fi, brank=a.B, full_rank_ks=tuple(ks))[0] for b, c in cells.items()}
            print(sp, g, ks, flush=True)
            for cn, (mA, mB) in PAIRS.items():
                for k in ks:
                    for met in MET:
                        per = {}
                        for b in cells:
                            dA, dB = sg[b].get((mA, k)), sg[b].get((mB, k))
                            if dA is None or dB is None or AA.mv(dA, met) is None or AA.mv(dB, met) is None:
                                continue
                            per[b] = AA.mv(dA, met) - AA.mv(dB, met)
                            lo, hi = ci(per[b])
                            rows.append(dict(level="benchmark", benchmark_or_group=b, group=g, split=sp, S="all", k=k, contrast=cn, metric=met,
                                             diff=float(per[b][0]), ci_lo=lo, ci_hi=hi, p_raw=pval(per[b]), n_families=len(fu),
                                             n_benchmarks=1, n_boot=len(per[b]) - 1, exploratory=1))
                        if per and len(per) == len(cells):
                            d = np.mean(list(per.values()), 0)
                            lo, hi = ci(d)
                            rows.append(dict(level="group", benchmark_or_group=g, group=g, split=sp, S="all", k=k, contrast=cn, metric=met,
                                             diff=float(d[0]), ci_lo=lo, ci_hi=hi, p_raw=pval(d), n_families=len(fu),
                                             n_benchmarks=len(cells), n_boot=len(d) - 1, exploratory=1))
    os.makedirs(a.out, exist_ok=True)
    df = pd.DataFrame(rows)
    df.insert(0, "status", "final")
    df.to_csv(os.path.join(a.out, "extra_contrasts.csv"), index=False)
    # tie fractions from the primary cells file (benchmark level), averaged over the benchmarks of each group
    c = pd.read_csv(os.path.join(a.out, "cells.csv"))
    t = c[(c.metric == "TIE") & (c.level == "benchmark") & (c.S.astype(str) == "all") & c.split.isin(["interp", "extrap"]) &
          c.method.isin(["SRS", "SRS_CAL_ISO", "SRS_CAL_LIN", "SADE", "TINY_TUNED", "METABENCH"])]
    g = t.groupby(["group", "split", "k", "method"]).value.agg(tie_share_mean="mean", tie_share_min="min", tie_share_max="max", n_benchmarks="count").reset_index()
    g.insert(0, "status", "final")
    g["exploratory"] = 1
    g.to_csv(os.path.join(a.out, "extra_tie.csv"), index=False)
    print(len(df), len(g))


if __name__ == "__main__":
    main()
