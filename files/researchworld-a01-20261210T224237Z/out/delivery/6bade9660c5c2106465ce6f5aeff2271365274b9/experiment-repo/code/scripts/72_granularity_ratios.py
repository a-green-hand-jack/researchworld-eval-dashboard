"""C6 granularity: median ratio rule/mean per target set (head6 = the 6 benchmark scores, sub40 = the 40 sub-task scores) and unit, from the per-case files of 51_granularity.py.
The ratio is paired by target model, over the targets with finite positive cost under both rules; the 541-target stratified set is not reweighted (a statement about this set, not the census).
ci_lo/ci_hi: 95 % family-cluster bootstrap (clusters = base-model lineage roots, B = 2000, seed 0) of the median ratio.
python3 code/scripts/72_granularity_ratios.py GRANULARITY_DIR OUTFILE.csv"""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA
from boards import *; from families import oll_family; from verdict import wmedian_boot
BD = load_oll(DATA + '/openllm/contents.parquet'); FAM = dict(zip(BD.models, oll_family(BD))); rng = np.random.default_rng(0)
gd, out = sys.argv[1], sys.argv[2]; rows = []
for u in ('raw', 'sd', 'hr'):
    for lab in ('head6', 'sub40'):
        d = pd.read_csv(os.path.join(gd, f'granularity_cases_{lab}_{u}.csv.gz')); M = d[d.rule == 'mean'].set_index('target_model').cost
        for r, g in d.groupby('rule'):
            if r == 'mean': continue
            g = g.set_index('target_model'); j = g.cost / M.reindex(g.index); j = j[np.isfinite(j) & (j > 0)]
            est, lo, hi, F = wmedian_boot(j.values, np.ones(len(j)), np.array([FAM[t] for t in j.index]), 2000, rng)
            rows.append(dict(label=lab, unit=u, rule=r, n=len(j), median_ratio=np.median(j), ci_lo=lo, ci_hi=hi, n_clusters=F, median_cost=g.cost.median(), n_targets=len(g)))
pd.DataFrame(rows).to_csv(out, index=False)
