"""Use the locked estimands on separate 160-vs-320 IRT-cap comparison cases."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from archive import sha256
from run import fingerprint
from splits import BUDGETS
from summarize import (Fold, check_coverage, contrast_table, expected_keys, gap_tables, metric_table,
                       pair_design, pair_plan, pair_support, read_scores, score_case, GROUP_PAIR_SERIES)

METHODS = ('irt_anchor', 'p_irt', 'gp_irt', 'irt_cv_blend')
KEYS = ('benchmark', 'regime', 'repeat', 'fold')
COMPARISONS = tuple((f'{m}_cap320', m) for m in METHODS) + tuple(
    ('policy', r) for m in METHODS for r in (m, f'{m}_cap320'))


def read_case(case_meta, cap_meta, z, cap_z, data):
    m, m2 = case_meta, cap_meta
    assert all(m[k]==m2[k] for k in (*KEYS, 'seed', 'rows_train', 'rows_test'))
    assert m['fingerprint']==m2['paired_primary_fit_fingerprint']==fingerprint()
    assert m2['max_iterations']==320
    assert m2['procedure_sha256']==sha256(Path(__file__).with_name('irt_outer_sensitivity.py'))
    rows, correct, N, D = z['rows'], z['n_correct'], m['n_items'], m['draws']
    assert np.array_equal(rows, cap_z['rows']) and np.array_equal(rows, m['rows_test'])
    ids = np.array(m['target_identity'])
    groups = np.array(m['target_groups'])
    i,j,truth,legacy = pair_design(correct,groups,N,m['regime']=='stress')
    masks, weights = pair_plan(correct, groups, N, i,j,legacy,m['regime']=='stress')
    masks = {t:a for t,a in masks.items() if t[0]==GROUP_PAIR_SERIES}
    support = pair_support(masks,i,j,rows,groups)
    for b in BUDGETS:
        mb, m2b = m['budgets'][str(b)]['irt'], m2['budgets'][str(b)]
        assert len(set(m2b['items']))==b and len(set(mb['items']))==b
        original, _, _ = read_scores(z,m,b)
        scores = {k:original[k] for k in ('policy', *METHODS)}
        scores.update({f'{a}_cap320':cap_z[f'b{b}_{a}'] for a in METHODS})
        mets, results, _, _ = score_case(scores,correct,N,D,masks,weights,i,j,truth,{})
        data['folds'][m['regime'],b].append(Fold(m,b,rows,ids,groups,dict.fromkeys(scores,b),mets,
                                                 results,support,{},{},{},{},{}))
        x,y = set(mb['items']),set(m2b['items'])
        data['fit_checks'].append(dict(**{k:m[k] for k in KEYS},budget=b,dim_160=mb['dim'],dim_320=m2b['dim'],
                                       n_targets=len(rows),anchor_jaccard=len(x&y)/len(x|y),
                                       **{f'{a}_mean_abs_forecast_change_pp':100*np.abs(scores[f'{a}_cap320']-scores[a]).mean()
                                          for a in METHODS},
                                       **{f'{col}_{cap}': diag[-1][col] for cap,diag in
                                          ((160,m['IRT_optimizer']),(320,m2['convergence']))
                                          for col in ('iterations','success','stop','objective_per_bit','gradient_inf')},
                                       elapsed_s_320=m2['elapsed_s'],cpu_s_320=m2['cpu_s'],rss_kib_320=m2['peak_rss_kib']))


def run(cases, cap_cases, output, partial=False):
    data = defaultdict(list)
    data['folds'] = defaultdict(list)
    roster, inputs = [], {}
    for p in sorted(cap_cases.glob('*.json')):
        old = cases/p.name
        f, g = old.with_suffix('.npz'), p.with_suffix('.npz')
        m,m2 = (json.loads(x.read_text()) for x in (old,p))
        for name, src, pay, meta in (('cases',old,f,m),('irt_cap_cases',p,g,m2)):
            inputs[f'{name}/{pay.name}'] = sha256(pay)
            inputs[f'{name}/{src.name}'] = sha256(src)
            assert inputs[f'{name}/{pay.name}'] == meta['payload_sha256']
        roster.append(m)
        with np.load(f,allow_pickle=False) as z, np.load(g,allow_pickle=False) as z2:
            read_case(m,m2,z,z2,data)
    check_coverage(roster,False)
    seen = {tuple(x[k] for k in KEYS) for x in roster}
    if not partial:
        expected = {a for a in expected_keys() if a[1]=='stress' or a[:2]==('math','anonymous')}
        assert seen==expected, f'missing={sorted(expected-seen)} unexpected={sorted(seen-expected)}'
    if not seen:
        raise FileNotFoundError(cap_cases)
    for (reg,b), fs in sorted(data.pop('folds').items()):
        benchmarks = sorted({f.bench for f in fs})
        for bk in ('macro', *benchmarks):
            for repeat in ('all', *sorted({f.meta['repeat'] for f in fs})):
                rows = [f for f in fs if bk in ('macro', f.bench) and repeat in ('all', f.meta['repeat'])]
                if not rows:
                    continue
                keys = dict(benchmark=bk, regime=reg, budget=b, subset='all', repeat=repeat)
                data['metrics'].extend(metric_table(rows,keys))
                data['contrasts'].extend(contrast_table(rows,keys,COMPARISONS,policy_family=2*len(METHODS)))
                gap_tables(rows,keys,data,COMPARISONS)
    output.mkdir(parents=True,exist_ok=True)
    manifest = dict(mode='partial' if partial else 'optimizer_cap_sensitivity', n_shards=len(seen),
                    source_sha256=sha256(__file__), prediction_sha256=sha256(Path(__file__).with_name('irt_outer_sensitivity.py')),
                    shared_reducer_sha256=sha256(Path(__file__).with_name('summarize.py')),
                    input_files=inputs, payload_files={})
    for name, rows in sorted(data.items()):
        where = output/f'{name}.csv'
        pd.DataFrame(rows).to_csv(where,index=False,float_format='%.12g',lineterminator='\n')
        manifest['payload_files'][where.name] = dict(n_rows=len(rows),sha256=sha256(where))
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(f'{len(seen)} matched cap sensitivity fits')


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cases',type=Path,required=True)
    p.add_argument('--cap-cases',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--partial',action='store_true')
    a = p.parse_args()
    with threadpool_limits(limits=1):
        run(a.cases,a.cap_cases,a.out,a.partial)
