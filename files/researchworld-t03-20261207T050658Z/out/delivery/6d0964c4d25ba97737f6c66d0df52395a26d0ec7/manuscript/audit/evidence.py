#!/usr/bin/env python3
"""Check manuscript headlines against scored cases; build inputs for the writing lints."""
import argparse
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
import json
import math
from pathlib import Path

import pandas as pd

RESULTS = 'experiments/results/summary.json'
TRIALS = 'experiments/results/trials_scored.parquet'
RADIUS = 'experiments/results/radius_sensitivity.json'
SPECS = {
    'acs_mlp_primary': ('one', 'ACS', 'joint', 'acs_mlp', 'ACSIncome MLP designated-run joint pass'),
    'pd_mlp_primary': ('one', 'PD', 'joint', 'pd_mlp', 'Pima MLP designated-run joint pass'),
    'acs_mlp_agree_signed': ('agreement', 'ACS', 'w_given_q', 'acs_signed',
                             'ACSIncome MLP wrong signed set given agreement'),
    'acs_mlp_agree_joint': ('agreement', 'ACS', 'joint_given_q', 'acs_joint',
                            'ACSIncome MLP joint failure given agreement'),
}


def emit(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + '\n')


def percent(x):
    return str((Decimal(str(x)) * 100).quantize(Decimal('.01'), rounding=ROUND_HALF_UP))


def verify(root, summary):
    frame = pd.read_parquet(root / TRIALS, columns=['dataset','model','method','cap','case','repeat','known',
                                                   'display','valid','joint','signed'])
    assert len(frame) == sum(r['support']['scheduled'] for r in summary['rates'])
    assert frame.valid.all() and frame.known.all()
    base = frame[(frame.model == 'MLP') & (frame.method == 'KERNEL') & (frame.cap == 128)]
    checked = {}
    for data in ('ACS','PD'):
        sub = base[base.dataset == data]
        anchor = sub[sub.repeat == 0]
        assert anchor.case.is_unique and len(anchor) == sub.case.nunique()
        checked['one',data,'joint'] = anchor.joint.mean()
    pairs = wrong = failed = 0
    for _, group in base[base.dataset == 'ACS'].groupby('case', sort=False):
        assert sorted(group.repeat.tolist()) == list(range(16))
        counts = Counter(group.display)
        pairs += sum(math.comb(n, 2) for n in counts.values())
        wrong += sum(counts[r.display]-1 for r in group.itertuples(index=False) if not r.signed)
        failed += sum(counts[r.display]-1 for r in group.itertuples(index=False) if not r.joint)
    assert wrong % 2 == 0 and pairs > 0
    checked['agreement','ACS','w_given_q'] = wrong / (2*pairs)
    checked['agreement','ACS','joint_given_q'] = failed / (2*pairs)
    return checked


def headlines(root, out, summary):
    checked = verify(root, summary)
    exports, sites = [], []
    for claim, (section, data, field, tag, scope) in SPECS.items():
        match = [row for row in summary[section]
                 if (row['dataset'],row['model'],row['cap'],row['method']) == (data,'MLP',128,'KERNEL')]
        assert len(match) == 1
        estimate = match[0][field]['estimate']
        assert math.isclose(checked[section,data,field], estimate, rel_tol=0, abs_tol=1.e-12)
        exports.append(dict(claim_id=claim,display=percent(estimate),unit='percent',scope=scope,
                            source_ref=f'{RESULTS}:{section}[{data},MLP,128,KERNEL].{field}.estimate'))
        sites.extend(dict(claim_id=claim,site=f'{k}_{tag}',path=path) for k,path in
                     [('abstract','manuscript/paper.tex'),('result','manuscript/sections/results.tex')])
    emit(root / out / 'headlines.json', exports)
    emit(root / out / 'claim-sites.json', {'exports':[str(out / 'headlines.json')], 'sites':sites})
    return exports


def trace(root, out, summary):
    # Independent index of the result families cited in the displayed or prose evidence.
    published = ['setup','one','rates','budget_delta','agreement','release','gap','method_delta','native']
    assert all(summary[x] for x in published)
    radius = json.loads((root / RADIUS).read_text())
    assert radius['fingerprint'] == summary['fingerprint']
    assert len(radius['rows']) == len(summary['gap'])
    emit(root / out / 'published-rows.json', [*published, 'radius_sensitivity'])
    def anchor(file, token):
        return dict(path=f'experiments/{file}', contains=token)
    def stage(statement, *evidence):
        return dict(status='confirmed', statement=statement, evidence=evidence)
    common = {
        'inputs':stage('Pinned public inputs and original-attribute feature sets.',
                       anchor('audit/data.py','INPUTS = {'),anchor('results/lock.json','"inputs": {')),
        'split':stage('Group assignment and one measured representative per held-out group.',
                      anchor('audit/data.py',"drop_duplicates('group_id')"),
                      anchor('audit/pipeline.py',"raise RuntimeError('Case roster mismatch')")),
        'transform':stage('Train-only encoded logistic/MLP features and model-specific score path.',
                          anchor('audit/predictors.py','enc = PlayerEncoding().fit(x, CATEGORICAL[dataset])'),
                          anchor('audit/predictors.py',"return layer[:, 0]  # strictly pre-sigmoid, no clipping")),
        'objective':stage('Uniform average of the fixed finite background for each replacement mask.',
                          anchor('audit/estimators.py','np.where(masks[:, None, :]'),
                          anchor('audit/estimators.py','reshape(len(masks), len(self.bg)).mean(axis=1)')),
        'execution':stage('Isolated seeds and capped runs, with separate deterministic reference.',
                          anchor('audit/pipeline.py',"ids('explainer', phase, dataset, model, case, method, cap, repeat)"),
                          anchor('audit/estimators.py','nsamples=cap-2'),
                          anchor('RUN_RECORD.md','300,128 valid approximate calls')),
        'resources':stage('Physical row instrumentation, warm-call timing and stage ledger.',
                          anchor('audit/estimators.py','self.rows += len(x)'),
                          anchor('audit/estimators.py','elapsed, cpu = perf_counter()-t, process_time()-c'),
                          anchor('RUN_RECORD.md','2,536.75 shard CPU seconds')),
    }
    checks = [
        ('primary', ('setup','one','rates','budget_delta'),
         'Designated one-seed working-model intervals differ from all-repeat case-weighted rates and paired cap contrasts.',
         (('audit/reduce.py','clopper(s,s+u,n,8)'),('audit/reduce.py',"by_arm['KERNEL',512][e],by_arm['KERNEL',64][e]")),
         ('audit/metrics.py','joint = signed and vector')),
        ('agreement', ('agreement',),
         'Fixed pair signed-risk decision; all pairs for coverage, wrong-set and joint conditional risks.',
         (('audit/reduce.py','cp = clopper(w,w+u,a,5)'),('audit/metrics.py','np.concatenate([joint[p],joint[q]])')),
         ('audit/reduce.py',"'ungated_joint':group_mean(*bounded_success(1-j),scope)")),
        ('equal_ceiling', ('release',),
         'Fixed low-budget pair versus one middle-budget run; all eligible cases and sequential warm times.',
         (('audit/reduce.py','passing=np.where(yes,j,0.)'),('audit/reduce.py','mat(k).astype(float).sum(axis=1)')),
         ('audit/reduce.py',"('gate64',low,[0,1]),('solo128',high,[0])")),
        ('radius', ('gap','radius_sensitivity'),
         'Oracle strata and frozen signed delivery failures; post-lock bounded-mean group-draw and seed-only margin decisions.',
         (('audit/metrics.py','rho = min(rim,sign)/s'),('audit/reduce.py','floor_met=min(len(group_fail[s])'),
          ('tools/radius_sensitivity.py','tail = ALPHA / (2 if s =='),
          ('tools/radius_sensitivity.py',"'group_draw': limits(fb['lo'] - sb['hi']")),
         ('tools/radius_sensitivity.py','1 / (n_f * repeats) + 1 / (n_s * repeats)')),
        ('method', ('method_delta',),
         'Pointwise paired contrasts on the same cases; method-specific charged masks and timing.',
         (('audit/reduce.py',"ref=by_arm['KERNEL',q]"),('audit/reduce.py','paired_diff(vec[e],ref[e],scope)')),
         ('audit/estimators.py','paired_sampling=True')),
        ('native', ('native',),
         'Deterministic exact and separately timed native tree alternatives; failed control remains failed.',
         (('audit/pipeline.py','tree_vs_independent_leaf'),('RUN_RECORD.md','attribution-sum residual 0.051286518')),
         ('audit/pipeline.py','native_tree_vs_enum')),
    ]
    families=[]
    for fid,arrays,meaning,ev,pair in checks:
        results = [dict(id=a,path=RESULTS,contains=f'"{a}": [') if a != 'radius_sensitivity'
                   else dict(id=a,path=RADIUS,contains='"schema": "radius-sensitivity-v1"') for a in arrays]
        families.append(dict(id=fid,results=results,
                             stages={**common,'evaluation':stage(meaning,*(anchor(*e) for e in ev)),
                                     'comparator':stage(meaning,anchor(*pair))}))
    emit(root / out / 'method-trace.json', {'mode':'executed','families':families})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root', type=Path)
    p.add_argument('--out', type=Path, default=Path('manuscript/audit'))
    a=p.parse_args()
    assert not a.out.is_absolute()
    (a.root / a.out).mkdir(parents=True,exist_ok=True)
    s=json.loads((a.root / RESULTS).read_text())
    lock=json.loads((a.root / 'experiments/results/lock.json').read_text())
    assert s['fingerprint']==lock['fingerprint']
    entries=headlines(a.root,a.out,s)
    trace(a.root,a.out,s)
    print('Verified four narrative rates against the held-out scored attempts:',
          ', '.join(f"{e['claim_id']}={e['display']}%" for e in entries))


if __name__=='__main__':
    main()
