"""Selection of the margin-stratified instance set (DESIGN.md, 2026-12-04, item 2).
    python3 strat.py <runs_dir> <out_csv>
Reads the screening runs (plain KernelSHAP, default budget, run indices 100-103, pool instances >= plan.strat_from(ds)) and writes
one row per selected instance: dataset, model, instance, screen_margin, stratum (lower edge), rank_in_stratum. Deterministic:
within a stratum the lowest instance indices are taken."""
import os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
import metrics as M, plan as PL, analyze as A


def select(runs_dir):
    S = A.Store(runs_dir); rows = []
    for ds in PL.STRAT_DS:
        for model in PL.CORE_BB:
            key = (ds, model, "kernel", PL.default_m("kernel", PL.DIM[ds]), "prob")
            g = S.get(key, PL.SCREEN_RUNS[1], PL.strat_from(ds), 10 ** 9, kmin=PL.SCREEN_RUNS[0])
            if g is None: print("no screening runs", key); continue
            inst, phi, _ = g
            mar = np.array([M.margin_rel(p.mean(0)) for p in phi])
            for lo, hi in zip(PL.MARGIN_EDGES[:-1], PL.MARGIN_EDGES[1:]):
                ids = [(i, m) for i, m in zip(inst, mar) if lo <= m < hi]
                ids.sort()
                for r, (i, m) in enumerate(ids[:PL.PER_BIN]):
                    rows.append(dict(dataset=ds, model=model, instance=int(i), screen_margin=float(m), stratum_lo=lo, rank_in_stratum=r,
                                     n_pool=len(inst), n_in_stratum_pool=len(ids)))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    df = select(sys.argv[1]); df.to_csv(sys.argv[2], index=False)
    print(df.groupby(["dataset", "model", "stratum_lo"]).size().unstack().to_string())
