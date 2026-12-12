#!/usr/bin/env python3
"""Export exact source rows for the manuscript's managed prose values.

Run from the delivered root with the LFS exports materialized. This does not
estimate study quantities. It only locates analysis rows and orients intervals
for prose that describes a harm rather than a signed gain.
"""
import csv
import json
from pathlib import Path
import sys

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
rows, claims = [], []


def add(id_, table, where, column, digits, *, direction=1, transform=None):
    with (Path('reproduce/results') / (table + '.csv')).open() as f:
        selected = [r for r in csv.DictReader(f)
                    if all(str(v) == r[k] for k, v in where.items())]
    row, = selected
    value = direction * float(row[column])
    if transform == 'halfwidth':
        value = (float(row['hi']) - float(row['lo'])) / 2
    metric = row.get('endpoint', column)
    unit = ('count' if column in {'n_folds', 'n_rows'} else
            'pair-loss pp' if metric in {'pair_loss', 'near_loss', 'far_loss'} else
            'percent' if metric == 'outside_pct' else
            'score pp squared' if (metric == 'mse' or 'pp2' in metric or 'mse' in metric) else
            'score pp')
    scope = '/'.join(str(where.get(k, v)) for k, v in
                     [('panel', 'publisher_openllm'), ('benchmark', 'macro'), ('k', 50)])
    evidence = dict(table=table, key=where, field=column, direction=direction)
    if transform:
        evidence['transform'] = transform
    rows.append(dict(row_id=id_, arm=row.get('arm', row.get('contrast', row.get('mode', 'cohort'))),
                     metric=metric, unit=unit, split=scope.split('/')[0], cohort=scope,
                     scope=scope, denominator='eligible benchmark/model rows' if unit != 'pair-loss pp' else
                     'truth-unequal pairs within eligible batches',
                     n=int(row.get('n_rows', 2775)), aggregation='equal benchmarks; rows or eligible batches within benchmark',
                     value=value, evidence=evidence))
    claims.append(dict(id=id_, value_row=id_, op='identity', digits=digits))


base = dict(panel='publisher_openllm', benchmark='macro', k=50)


def contrast(prefix, endpoint, *, spec='primary', level=.95, digits=3, scope=base, harm=False, ci=False):
    where = dict(scope, contrast=spec, endpoint=endpoint, level=level)
    sign = -1 if harm else 1
    add(prefix, 'contrasts', where, 'estimate', digits, direction=sign)
    if ci:
        add(prefix + '-lo', 'contrasts', where, 'hi' if harm else 'lo', digits, direction=sign)
        add(prefix + '-hi', 'contrasts', where, 'lo' if harm else 'hi', digits, direction=sign)


contrast('abstract-mae-harm', 'mae', harm=True)
contrast('abstract-rank-harm', 'pair_loss', harm=True)
contrast('primary-mae', 'mae', level=.975, ci=True)
contrast('primary-rank', 'pair_loss', level=.975, ci=True)
contrast('musr-rank-harm', 'pair_loss', scope=dict(base, benchmark='musr'), harm=True, ci=True)
contrast('far-harm', 'far_loss', harm=True, ci=True)
contrast('clip-mae', 'clip_mae', digits=4, ci=True)
contrast('helm-mae', 'mae', scope=dict(base, panel='row_helm'), ci=True)
contrast('helm-rank', 'pair_loss', scope=dict(base, panel='row_helm'), ci=True)
contrast('unpiloted-mae', 'mae', scope=dict(base, panel='row_helm', benchmark='macro_unpiloted'), ci=True)
contrast('correction-harm', 'mse', spec='correction', harm=True, ci=True)
contrast('fit-harm', 'mse', spec='fit_rule', harm=True, ci=True)
contrast('fixed-mae-gain', 'mae', spec='fixed_auxiliary')
contrast('strat-mae-gain', 'mae', spec='stratification_matched')
contrast('strat-rank-harm', 'pair_loss', spec='stratification_matched', harm=True)
for key, col in [('primary-rows', 'n_rows'), ('primary-folds', 'n_folds')]:
    add(key, 'metrics', dict(base, endpoint='mae', arm='strat_crossfit'), col, 0)
add('near-level', 'metrics', dict(base, endpoint='near_loss', arm='strat_crossfit'), 'estimate', 1)
add('audit-outside', 'metrics', dict(base, endpoint='outside_pct', arm='strat_crossfit'), 'estimate', 3)
for key, endpoint in [('mc-mae', 'mae'), ('mc-rank', 'pair_loss')]:
    add(key, 'contrasts', dict(base, endpoint=endpoint, contrast='primary', level=.95), 'hi', 4, transform='halfwidth')
for key, arm, col in [('reuse-variance', 'same_panel_reuse_half', 'var_pp2'),
                      ('audit-variance', 'strat_crossfit', 'var_pp2'),
                      ('reuse-bias2', 'same_panel_reuse_half', 'corrected_bias2_pp2')]:
    add(key, 'bias_variance', dict(base, arm=arm), col, 3)
for key, col in [('recip-gain', 'sym_mse_gain_estimate'), ('dir-var', 'directional_avg_variance_pp2'),
                 ('dir-cov', 'covariance_pp2')]:
    add(key, 'directional_diagnostics', dict(base, mode='tuned'), col, 3)
for key, mode in [('cond-var', 'tuned'), ('cond-fixed-var', 'fixed')]:
    add(key, 'residual_macro', dict(benchmark='macro', mode=mode), 'conditional_design_variance_pp2', 3)

for name, obj in [('result_rows', rows), ('claims', claims)]:
    (out / (name + '.json')).write_text(json.dumps(obj, indent=2) + '\n')
