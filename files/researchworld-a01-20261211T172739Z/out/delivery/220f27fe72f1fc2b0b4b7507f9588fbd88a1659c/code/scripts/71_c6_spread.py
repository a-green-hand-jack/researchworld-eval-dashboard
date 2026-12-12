"""C6 spread ratio on HELM-MMLU from the random-subset sweep of 50_msweep_helm.py.
R_level  = SD over random subsets of m' = 27 tasks of log(median cost under the mean rule) / SD over the score rules (mean, min, geometric, harmonic, median) at m = 57 of log(median cost);
R_ratio  = SD over the same subsets of log(median ratio rule/mean), per rule, / SD over rules at m = 57 of log(median ratio rule/mean)  (mean excluded: ratio 1 by construction).
'median' = trim28 at m = 57 and trim(m'-1)//2 at m'.  The costs are medians over targets ranked 2+ of the subset board (the board is re-sorted by the subset mean), so subsets differ in targets as well as in tasks.
python3 code/scripts/71_c6_spread.py MSWEEP.csv OUTFILE.csv"""
import sys, numpy as np, pandas as pd
d = pd.read_csv(sys.argv[1]); rows = []
MED = {57: 'trim28', 27: 'trim13'}
for unit in ('raw', 'sd', 'hr'):
    full = d[(d.m == 57) & (d.unit == unit)].set_index('rule'); rules = ['min', 'pm-1', 'pm0', 'trim28']
    lc = np.log(np.r_[full.loc[rules, 'median_cost'].values, full.median_cost_mean.iloc[0]]); sd_rule_level = lc.std(ddof=1)
    lr = np.log(full.loc[rules, 'median_ratio'].values); sd_rule_ratio = lr.std(ddof=1)
    for mp in (15, 27):
        s = d[(d.m == mp) & (d.unit == unit)]; med = f'trim{(mp - 1) // 2}'
        lvl = np.log(s.drop_duplicates('subset').set_index('subset').median_cost_mean); ns = len(lvl)
        r = dict(unit=unit, m_sub=mp, n_subsets=ns, sd_subsets_log_cost_mean=lvl.std(ddof=1), sd_rules_log_cost_m57=sd_rule_level, R_level=lvl.std(ddof=1) / sd_rule_level, sd_rules_log_ratio_m57=sd_rule_ratio)
        for rule in ('min', 'pm-1', 'pm0', med):
            x = np.log(s[s.rule == rule].median_ratio); r[f'sd_subsets_log_ratio_{rule if rule != med else "median"}'] = x.std(ddof=1)
            r[f'R_ratio_{rule if rule != med else "median"}'] = x.std(ddof=1) / sd_rule_ratio
        rows.append(r)
o = pd.DataFrame(rows); o.to_csv(sys.argv[2], index=False); print(o.round(3).T.to_string())
