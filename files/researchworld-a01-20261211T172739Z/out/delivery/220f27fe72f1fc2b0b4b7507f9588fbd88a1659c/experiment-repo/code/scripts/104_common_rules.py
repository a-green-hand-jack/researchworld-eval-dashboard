"""Rules present on both boards: the three-unit verdicts (raw, sd, hr) and the k=1 SE noise verdict side by side.
Join of headline/filter_oll.csv and headline/filter_helm.csv; nothing is recomputed.
Common rules: borda, copeland, meanz, min, wincount, the power means pm* defined on both boards, and the median
(Open LLM trim2 of m=6 = HELM trim28 of m=57, both the 'all but the middle' trimmed mean).
Usage: python3 104_common_rules.py HEADLINE_DIR OUT.csv"""
import sys, os, pandas as pd, numpy as np
d, out = sys.argv[1], sys.argv[2]
O = pd.read_csv(os.path.join(d, 'filter_oll.csv')).set_index('rule'); H = pd.read_csv(os.path.join(d, 'filter_helm.csv')).set_index('rule')
pairs = [(r, r) for r in O.index if r in H.index] + [('trim2', 'trim28')]
U = ['raw', 'sd', 'hr']
rows = []
for ro, rh in pairs:
    o, h = O.loc[ro], H.loc[rh]; r = dict(rule=ro if ro == rh else f'median (oll {ro} = helm {rh})')
    for b, x in (('oll', o), ('helm', h)):
        for u in U: r[f'{b}_{u}'] = x[f'verdict_{u}'] if isinstance(x[f'verdict_{u}'], str) else 'not computed'
        r[f'{b}_headline'] = bool(x['headline']) if 'headline' in x and pd.notna(x['headline']) else np.nan
        r[f'{b}_noise_k1'] = (x['noise_k1_raw_verdict'] + '/' + x['noise_k1_sd_verdict'] + '/' + x['noise_k1_hr_verdict']) if bool(x['noise_tested']) else 'not run'
    comp = [u for u in U if r[f'oll_{u}'] != 'not computed' and r[f'helm_{u}'] != 'not computed']
    r['units_compared'] = len(comp)
    r['units_same'] = sum(r[f'oll_{u}'] == r[f'helm_{u}'] for u in comp)
    r['same_verdict_all_units'] = (r['units_same'] == 3) if len(comp) == 3 else np.nan
    r['same_headline'] = (r['oll_headline'] == r['helm_headline']) if pd.notna(r['oll_headline']) else np.nan
    r['both_noise_tested'] = r['oll_noise_k1'] != 'not run' and r['helm_noise_k1'] != 'not run'
    r['same_noise_verdict'] = (r['oll_noise_k1'] == r['helm_noise_k1']) if r['both_noise_tested'] else np.nan
    rows.append(r)
T = pd.DataFrame(rows); T.to_csv(out, index=False)
k = T.same_verdict_all_units.dropna()
print(len(T), 'rules;', int(k.sum()), 'of', len(k), 'keep the same three-unit verdict;', int(T.same_headline.dropna().sum()), 'of', T.same_headline.notna().sum(), 'same headline status;',
      'noise on both boards:', int(T.both_noise_tested.sum()), 'rules,', int(T.same_noise_verdict.dropna().sum()), 'same')
