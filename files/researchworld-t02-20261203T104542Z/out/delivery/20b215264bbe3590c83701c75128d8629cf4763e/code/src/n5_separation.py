"""N5: could the p=43 per-p test separate H_P from H_M, and how likely was the observed pattern?  Reads the simulated experiments of analysis7.py `power`
(n5_power_simulation_runs.csv, 10-width p=43 grid; _grid9 is the first table) and writes n5_separation_power.csv: per world (A-E) and true law, the probability at p=43 (stricter rule) that
H_P is excluded, H_M is excluded, neither is excluded, both are undecided, and the observed pattern (H_P and H_M undecided, H_K and H_N excluded; defined after the data were seen).
usage: python3 src/n5_separation.py results/analysis"""
import sys
import pandas as pd
D = sys.argv[1]
out = []
for grid, f in (('10 widths (run)', 'n5_power_simulation_runs.csv'), ('9 widths (first table)', 'n5_power_simulation_runs_grid9.csv')):
    r = pd.read_csv(f'{D}/{f}'); r['W'] = r.tag.str[0]
    v = {k: r[f'p43_{k}'].astype(str).str.split(' ').str[0] for k in ('H_P', 'H_M', 'H_N', 'H_K')}
    r['HP_excluded'] = v['H_P'] == 'excluded'; r['HM_excluded'] = v['H_M'] == 'excluded'
    r['neither_excluded'] = ~(r.HP_excluded | r.HM_excluded)
    r['both_undecided'] = (v['H_P'] == 'undecided') & (v['H_M'] == 'undecided')
    r['observed_pattern'] = r.both_undecided & (v['H_K'] == 'excluded') & (v['H_N'] == 'excluded')
    g = r.groupby(['world', 'W'])[['HP_excluded', 'HM_excluded', 'neither_excluded', 'both_undecided', 'observed_pattern']].mean().reset_index()
    g.insert(0, 'grid', grid); g['n_sim'] = r.groupby(['world', 'W']).size().values; out.append(g)
o = pd.concat(out); o.to_csv(f'{D}/n5_separation_power.csv', index=False)
print(o.round(2).to_string(index=False))
