"""Gain of the selected configuration over the untuned reference Z0 on the real replay (reported gain, fresh gain, and their difference).
Per replication: reported_gain = a_S(selected) - a_S(Z0) on the SAME search questions S; fresh_gain = a_T(selected) - a_T(Z0) on the SAME truth questions T;
excess = reported_gain - fresh_gain = Delta(selected) - Delta(Z0) (the part of the apparent improvement that is not there on fresh questions).
Intervals as in summarize.py: *_mc_* normal interval over the replications (split-to-split, one fixed pool); *_pool_* pool bootstrap (100 pools x 100 paired
replications, the within-pool noise removed; empty when the between-pool variance is not resolved).
p_fresh_gain_pos = share of replications in which the selected configuration is strictly better than Z0 on T (Wilson interval over replications).
Usage: gain_summary.py OUT.csv STEM   (STEM = path without _cells/_reps.parquet: results/cases/real_gain_comp = complement truth, real_gain_tb = fixed 300-question block)"""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from loadres import load, pool_level, pool_sd_ub, wilson
out, stem = sys.argv[1], sys.argv[2]
R, _ = load(stem)
mc = R[R.kind == "mc"].copy(); bt = R[R.kind == "boot"]
mc["reported_gain"] = mc.reported - mc.z_reported; mc["fresh_gain"] = mc.fresh - mc.z_fresh; mc["excess"] = mc.reported_gain - mc.fresh_gain
KEY = ["gen", "proc", "params", "n", "K"]
rows = []
for key, g in mc.groupby(KEY):
    b = bt[(bt.gen == key[0]) & (bt.proc == key[1]) & (bt.params == key[2]) & (bt.n == key[3]) & (bt.K == key[4])]
    r = dict(zip(KEY, key), n_reps=len(g), n_pool_boot=len(b))
    for c in ["reported_gain", "fresh_gain", "excess"]:
        m = g[c].mean(); se = g[c].std(ddof=1) / np.sqrt(len(g))
        lo, hi, sd = pool_level([m], b[c].values, b[c + "_var_within"].mean(), m)
        r.update({c: m, c + "_mc_lo": m - 1.96 * se, c + "_mc_hi": m + 1.96 * se, c + "_pool_lo": lo, c + "_pool_hi": hi,
                  c + "_pool_sd_ub": pool_sd_ub(b[c].values, b[c + "_var_within"].mean())})
    k = int((g.fresh_gain > 0).sum()); lo, hi = wilson(k, len(g))
    r.update(p_fresh_gain_pos=k / len(g), p_fresh_gain_pos_lo=lo, p_fresh_gain_pos_hi=hi,
             delta=g.delta.mean(), reported=g.reported.mean(), fresh=g.fresh.mean(), z_reported=g.z_reported.mean(), z_fresh=g.z_fresh.mean())
    rows.append(r)
D = pd.DataFrame(rows).sort_values(KEY)
D.to_csv(out, index=False); print(out, len(D), "cells")
