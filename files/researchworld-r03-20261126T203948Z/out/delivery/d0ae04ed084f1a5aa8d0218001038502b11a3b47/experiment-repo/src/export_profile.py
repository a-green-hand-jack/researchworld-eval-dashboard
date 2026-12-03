"""results/profile.csv (Tab 1 inputs) from results/data_profile.json and, when given, the fold tables of finished runs.
usage: python -m src.export_profile OUT_DIR [matrix=AGG_DIR ...]"""
import sys, os, json
import numpy as np, pandas as pd

out = sys.argv[1]
P = json.load(open(os.path.join(out, 'data_profile.json')))
rank = {}
for s in sys.argv[2:]:
    m, d = s.split('=')
    f = pd.read_parquet(os.path.join(d, 'folds.parquet'))
    rank[m] = (float(f.r_design.median()), float(f.r_design.mean()))
rows = []
for name, v in P['mteb_matrices'].items():
    rows.append(dict(matrix=name if name != 'block60' else 'block60', source='MTEB', n_models=v['n_models_history'], n_families=None, n_bench=v['n_tasks'],
                     n_test_models=v['n_complete'], n_test_families=v['n_families_complete'], pool_size=v['n_models_history'], missing_frac=1 - v['density'],
                     top_sv_share=v['var_explained_top10'][0], top3_sv_share=sum(v['var_explained_top10'][:3]),
                     eff_rank_cv_median=rank.get(name, (np.nan,) * 2)[0], eff_rank_cv_mean=rank.get(name, (np.nan,) * 2)[1],
                     date_known_frac=v['date_known_frac'], date_min=v['date_min'], date_max=v['date_max']))
h = P['helm_mmlu']
rows.append(dict(matrix='helm_mmlu', source='HELM MMLU v1.13.0', n_models=h['models'], n_families=h['n_families'], n_bench=h['subjects'], n_test_models=h['models'],
                 n_test_families=h['n_families'], pool_size=h['models'], missing_frac=1 - h['density'], top_sv_share=h['var_explained_top10'][0],
                 top3_sv_share=sum(h['var_explained_top10'][:3]), eff_rank_cv_median=rank.get('helm_mmlu', (np.nan,) * 2)[0], eff_rank_cv_mean=rank.get('helm_mmlu', (np.nan,) * 2)[1]))
pd.DataFrame(rows).to_csv(os.path.join(out, 'profile.csv'), index=False)
cov = [dict(matrix='mteb_complete_block', coverage_block_N=int(n), n_complete_models=v['n_complete_models'], n_families=v['n_families'], n_orgs=v['n_orgs'])
       for n, v in P['mteb']['greedy_complete_block'].items()]
pd.DataFrame(cov).to_csv(os.path.join(out, 'profile_complete_blocks.csv'), index=False)
print(pd.DataFrame(rows).T)
