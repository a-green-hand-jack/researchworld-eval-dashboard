"""Summarise corpus/measurements.json -> corpus/summary.json and print.  usage: python3 -I summarize.py IN OUT"""
import json, sys
import numpy as np
r = json.load(open(sys.argv[1]))
def q(v):
    v = np.array(v, float)
    return dict(n=len(v), min=float(v.min()), q25=float(np.percentile(v, 25)), median=float(np.median(v)), q75=float(np.percentile(v, 75)), max=float(v.max()), mean=round(float(v.mean()), 1))
S = {}
S['n_papers'] = len(r)
S['by_year'] = {y: sum(x['year'] == y for x in r) for y in ('2024', '2025')}
S['ref_heading_page'] = q([x['ref_heading_page'] for x in r])
S['abstract_words'] = q([x['abstract_words'] for x in r if x['abstract_found']])
S['abstract_has_number_share'] = float(np.mean([x['abstract_has_number'] for x in r if x['abstract_found']]))
S['intro_words'] = q([x['intro_words'] for x in r if x['intro_found']])
S['intro_mentions_contributions_share'] = float(np.mean([x['intro_mentions_contributions'] for x in r if x['intro_found']]))
S['intro_mentions_figure1_share'] = float(np.mean([x['intro_mentions_figure1'] for x in r if x['intro_found']]))
S['n_figures_main'] = q([x['n_figures'] for x in r])
S['n_tables_main_captions'] = q([x['n_tables'] for x in r])
S['n_tables_main_consecutive_mentions'] = q([x['n_tables_consecutive_mentions'] for x in r])
S['figures_plus_tables_upper'] = q([x['n_figures'] + max(x['n_tables'], x['n_tables_consecutive_mentions']) for x in r])
b = [x for x in r if x['ref_method'] == 'bracket-max']
S['n_refs_numbered_exact'] = q([x['n_refs'] for x in b])
S['n_refs_year_token_estimate_all'] = q([x['n_refs_year_heuristic'] for x in r])
S['has_related_work_heading_share'] = float(np.mean([x['has_related_work_heading'] for x in r]))
S['has_limitations_heading_share'] = float(np.mean([x['has_limitations_heading'] for x in r]))
S['has_checklist_share'] = float(np.mean([x['has_checklist'] for x in r]))
json.dump(S, open(sys.argv[2], 'w'), indent=1)
print(json.dumps(S, indent=1))
