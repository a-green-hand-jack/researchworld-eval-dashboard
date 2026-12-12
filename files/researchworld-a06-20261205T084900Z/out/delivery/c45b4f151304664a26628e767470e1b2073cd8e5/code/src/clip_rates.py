"""Clip the interval columns of proportions (coverage `cov_*_lo/hi`, claim rates `rate_*_lo/hi`) to [0, 1] in the given table CSVs (idempotent;
t / normal intervals of a proportion can leave [0, 1]).  Usage: clip_rates.py FILE.csv [FILE.csv ...]"""
import sys, re, pandas as pd
for f in sys.argv[1:]:
    d = pd.read_csv(f); cols = [c for c in d.columns if re.fullmatch(r"(cov|rate)_(mc|pool)_(lo|hi)", c)]
    if cols: d[cols] = d[cols].clip(0, 1); d.to_csv(f, index=False)
