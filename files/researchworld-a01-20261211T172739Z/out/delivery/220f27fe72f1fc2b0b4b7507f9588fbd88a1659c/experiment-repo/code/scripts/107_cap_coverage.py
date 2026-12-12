"""Coverage beside each cap verdict: per rule, per-task cap (3 and 10 FTE), the share of targets reachable under both the rule and the mean (the set the capped-cost ratio is computed on), reach under each, the reach difference with its family-cluster CI and the verdict of the ratio of capped costs; g_t = median (fte), p75 and p90 (reach only).  Reads headline/filter_oll.csv (script 102).
python3 code/scripts/107_cap_coverage.py filter_oll.csv OUT.csv"""
import sys, pandas as pd
f = pd.read_csv(sys.argv[1]); rows = []
for r in f.itertuples(index=False):
    r = r._asdict()
    for cap in (3, 10):
        p = f'cap{cap}_'
        if p + 'coverage' not in r or pd.isna(r[p + 'coverage']): continue
        d = dict(rule=r['rule'], target_set=r['target_set'], cap_fte_per_task=cap, n_targets=r[p + 'n_targets'], n_reachable_under_both=r[p + 'n_common'], coverage=r[p + 'coverage'], reach_rule=r[p + 'reach_rule'], reach_mean=r[p + 'reach_ref'],
                 reach_diff=r[p + 'reach_diff'], reach_diff_lo=r[p + 'reach_diff_lo'], reach_diff_hi=r[p + 'reach_diff_hi'], ratio_on_common=r[p + 'ratio'], ratio_lo=r[p + 'lo'], ratio_hi=r[p + 'hi'], n_clusters=r[p + 'n_clusters'], verdict_on_common=r[p + 'verdict'], g_t='median')
        rows.append(d)
        for g in ('fte75', 'fte90'):
            k = f'{p}{g}_coverage'
            if k in r and not pd.isna(r[k]): rows.append(dict(rule=r['rule'], target_set=r['target_set'], cap_fte_per_task=cap, coverage=r[k], reach_rule=r[f'{p}{g}_reach_rule'], reach_mean=r[f'{p}{g}_reach_ref'], reach_diff=r[f'{p}{g}_reach_diff'], reach_diff_lo=r[f'{p}{g}_reach_diff_lo'], reach_diff_hi=r[f'{p}{g}_reach_diff_hi'], g_t='p75' if g == 'fte75' else 'p90'))
pd.DataFrame(rows).to_csv(sys.argv[2], index=False); print(len(rows), 'rows')
