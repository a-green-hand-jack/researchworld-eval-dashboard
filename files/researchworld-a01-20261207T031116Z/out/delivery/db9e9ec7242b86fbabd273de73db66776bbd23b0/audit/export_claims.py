"""Export paper numeric checks from the verified census and scope summaries.

Run at the paper root. Convert control fractions to percent, reverse the sign
of signed breadth differences where the prose reports tasks saved, and sum
directed relation changes across caps. Check manuscript tokens separately.
"""
import argparse
from functools import partial
from hashlib import sha256
import json
from pathlib import Path

import pyarrow.parquet as pq


def one(rows, **where):
    found = [r for r in rows if all(r[k] == v for k, v in where.items())]
    if len(found) != 1:
        raise ValueError(f'Expected one record at {where}, found {len(found)}')
    return found[0]


def checked_input(folder, filename):
    path = folder / filename
    manifest = json.loads((folder / 'manifest.json').read_text())
    assert manifest['files'][filename] == sha256(path.read_bytes()).hexdigest(), path
    return path


def checked_json(folder, filename='summary.json'):
    return json.loads(checked_input(folder, filename).read_text())


def export(results, secondary):
    rows, claims = [], []

    def add(board, key, value, cohort, n, loc, *, arm, metric, unit='submissions', digits=0):
        bid = f'{board}.{key}'
        rows.append(dict(row_id=bid, value=value, arm=arm, metric=metric, unit=unit,
                         split='scope' if key.startswith(('precision.', 'uniform.', 'drop-mmlu.')) else 'post-results' if key.startswith('wide.') else 'primary',
                         cohort=f'{board}:{cohort}', denominator=cohort, n=n,
                         aggregation='median of paired differences' if metric == 'tasks saved' else 'census count',
                         scope=loc))
        claims.append(dict(id=bid, value_row=bid, op='identity', digits=digits))

    for board, source_id in [('helm', 'helm113'), ('oll', 'ollv2')]:
        folder = Path(results) / 'primary' / source_id
        data = checked_json(folder)
        assert data['endpoint'] == 'sole_first' and data['board'] == source_id
        emit = partial(add, board)
        grid = data['full_grid']
        pair = data['paired']['median_mean']['pair']
        top = data['paired']['median_mean']['native_mean_top_decile']
        nn = pair['n']
        nt = one(grid, scope='joint_three_rule', rule='mean', dose=0)['n']
        emit('size', data['n'], 'scoring roster', data['n'], 'n', arm='all three rules', metric='size of roster')
        emit('tasks', data['d'], 'scoring roster', data['n'], 'd', arm='all three rules', metric='task dimension', unit='tasks')
        emit('n.mm', nn, 'mean-median challengers', nn, 'paired/median_mean/pair/n',
             arm='mean and median', metric='size of cohort')
        emit('n.three', nt, 'three-rule challengers', nt, 'full_grid[joint_three_rule,mean,0]/n',
             arm='all three rules', metric='size of cohort')
        for stem, sub, name in [('union', pair, 'pair'), ('top', top, 'native_mean_top_decile')]:
            for sign, arm in [('plus', 'median'), ('minus', 'mean')]:
                p = f'paired/median_mean/{name}/target_union/d_{sign}'
                emit(f'{stem}.{sign}', sub['target_union'][f'd_{sign}'], name, sub['n'], p,
                     arm=arm, metric='ever attainable only under named rule at a limited budget')
        emit('top.n', top['n'], 'native_mean_top_decile', top['n'],
             'paired/median_mean/native_mean_top_decile/n', arm='mean and median', metric='size of cohort')
        k = (data['d'] + 3) // 4
        target = data['native_focus_common_three_rule']
        dose_grid = data['dose_values']
        brackets = pq.read_table(checked_input(folder, 'dose_brackets.parquet'),
                                 filters=[('target', '=', target)]).to_pylist()
        ix_by_rule = {r['rule']: r['first_passing_dose_index_by_breadth'][k] for r in brackets}
        assert ix_by_rule['mean'] == ix_by_rule['median']
        for key, rules in [('cardinal', ('mean', 'median')), ('borda', ('borda',))]:
            ix = ix_by_rule[rules[0]]
            assert 0 < ix < len(dose_grid)
            for label, j in [('fail', ix - 1), ('pass', ix)]:
                emit(f'dose-example.{key}.{label}', dose_grid[j], 'initial mean leader in common-three cohort', 1,
                     f'dose_brackets.parquet[target={target!r},rule in {rules}]/first_passing_dose_index_by_breadth/{k}',
                     arm=' and '.join(rules), metric=f'{label} cap delimiting the dose threshold', unit='percentage points')
        anchor = one(pair['cells'], dose=10, breadth=k)
        for key, src, arm in [('plus', 'plus_only', 'median'), ('both', 'both', 'mean and median'),
                              ('neither', 'neither', 'mean and median')]:
            emit(f'c10.anchor.{key}', anchor[src], 'mean-median challengers', nn,
                 f'paired/median_mean/pair/cells[dose=10,breadth={k}]/{src}', arm=arm,
                 metric=f'matched decision: {src}')
        for cap in [10] + ([20] if board == 'oll' else []):
            mag = one(pair['magnitudes'], dose=cap)
            p = f'paired/median_mean/pair/magnitudes[dose={cap}]'
            emit(f'c{cap}.full.both', mag['both'], 'mean-median challengers', nn, p + '/both',
                 arm='mean and median', metric='both attainable without breadth restriction')
            emit(f'c{cap}.full.saved', -mag['q25_median_q75_linear'][1], 'jointly attainable at this dose', mag['both'],
                 p + '/q25_median_q75_linear/1 (negated)', arm='median vs mean',
                 metric='tasks saved', unit='tasks')
            if cap == 20:
                for key, src, arm in [('plus', 'plus_only', 'median'), ('minus', 'minus_only', 'mean'),
                                      ('neither', 'neither', 'mean and median')]:
                    emit(f'c20.full.{key}', mag[src], 'mean-median challengers', nn, p + '/' + src,
                         arm=arm, metric=f'full-support decision: {src}')
                cell = one(pair['cells'], dose=20, breadth=3)
                emit('c20.k3.plus', cell['plus_only'], 'mean-median challengers', nn,
                     'paired/median_mean/pair/cells[dose=20,breadth=3]/plus_only',
                     arm='median', metric='median-only reachability')
        for rule in ['mean', 'median', 'borda']:
            sel = f'full_grid[scope=joint_three_rule,rule={rule}'
            def full(c):
                return one(grid, scope='joint_three_rule', rule=rule, dose=c)
            emit(f'c5.full.three.{rule}', full(5)['positive'], 'three-rule challengers', nt,
                 sel + ',dose=5]/positive', arm=rule, metric='attainable at unrestricted breadth')
            if rule != 'mean' or board == 'oll':
                emit(f'c10.anchor.{rule}.three', full(10)['wins_by_breadth'][k], 'three-rule challengers', nt,
                     sel + f',dose=10]/wins_by_breadth/{k}', arm=rule, metric='attainable at quarter-breadth')
            if rule != 'borda':
                emit(f'c40.full.three.{rule}.fail', full(40)['impossible'], 'three-rule challengers', nt,
                     sel + ',dose=40]/impossible', arm=rule, metric='unattainable at full breadth')
        if board == 'oll':
            comp = data['paired']['borda_median']['joint_three_rule']['target_union']
            emit('borda-median.union.plus.three', comp['d_plus'], 'three-rule challengers', nt,
                 'paired/borda_median/joint_three_rule/target_union/d_plus',
                 arm='borda vs median', metric='Borda-only at any limited budget')
        cross = data['crossed_gap']
        for arm in ('mean', 'median'):
            z = cross[f'{arm}_only']
            emit(f'cross.{arm}.total', z['cells'], 'mean-median challengers', nn,
                 f'crossed_gap/{arm}_only/cells', arm=arm, metric='exclusive-win budget-submission cells', unit='cells')
            if arm == 'median':
                emit('cross.median.gain', z['patterns']['gain_preserves']['cells'], 'median-only cells', z['cells'],
                     'crossed_gap/median_only/patterns/gain_preserves/cells', arm=arm,
                     metric='median-only cells where gains separate at both gaps', unit='cells')
        ctrl = checked_json(results / 'control' / source_id)
        c10 = one(ctrl['rows'], scope='joint_three_rule', dose=10, breadth=k)
        for arm, f in [('oracle', 'oracle_rate'), ('random', 'uniform_estimate')]:
            emit(f'uniform.median.{arm}', 100 * c10['rule_rates']['median'][f], 'three-rule challengers',
                 c10['eligible'], f'control/{source_id}/rows[joint_three_rule,dose=10,breadth={k}]/rule_rates/median/{f}',
                 arm=arm, metric='mean median-rule win probability', unit='percent', digits=2)
        if board == 'oll':
            w = checked_json(secondary, 'oll_20pp_summary.json')
            assert w['state_order'] == ['neither', 'median_only', 'mean_only', 'both'] and w['n'] == nn
            emit('wide.mean-gain-cap', w['mean_gain_equals_cap_ids'], 'mean-median challengers', nn,
                 'secondary/oll_20pp_summary/mean_gain_equals_cap_ids', arm='mean', metric='gain equals cap on full support')
            emit('wide.median-only-to-both', w['k3_row_by_k6_column'][1][3], 'mean-median challengers', nn,
                 'secondary/oll_20pp_summary/k3_row_by_k6_column[median_only,both]', arm='mean and median',
                 metric='median-only at breadth 3 and jointly attainable at breadth 6')
            overlap = checked_json(results / 'scenario_audit', 'overlap_summary.json')
            focus = overlap[source_id]['drop_mmlu_pro']['median_mean']
            prefix = 'scenario_audit/overlap_summary:ollv2/drop_mmlu_pro/median_mean/'
            overlap_n = focus['overlap_n']
            emit('drop-mmlu.overlap.n', overlap_n, 'common mean-median IDs across scenario', overlap_n,
                 prefix + 'overlap_n', arm='initial and MMLU-PRO omitted', metric='size of overlap')
            for case, sign in [('primary', 'plus'), ('scenario', 'plus'), ('scenario', 'minus')]:
                cell = one(focus[case + '_overlap']['cells'], dose=20, breadth=3)
                emit(f'drop-mmlu.overlap.{case}.{sign}', cell[sign + '_only'],
                     'common mean-median IDs across scenario', overlap_n,
                     prefix + f'{case}_overlap/cells[dose=20,breadth=3]/{sign}_only',
                     arm='median' if sign == 'plus' else 'mean', metric='exclusive attainability')
            pr = checked_json(results / 'precision_audit' / source_id)
            for key, path, val in [
                ('borda.ranks', 'rules/borda/rank_changed_targets', pr['rules']['borda']['rank_changed_targets']),
                ('borda.ties', 'rules/borda/tie_size_changed_targets', pr['rules']['borda']['tie_size_changed_targets']),
                ('saturated', 'sum(by_cap/saturated_relation_changes)', sum(r['saturated_relation_changes'] for r in pr['by_cap'])),
                ('borda.updates', 'sum(by_cap/borda_update_changes)', sum(r['borda_update_changes'] for r in pr['by_cap'])),
                ('replay.n', 'raw_replayed_target_cap_count', pr['raw_replayed_target_cap_count']),
            ]:
                unit = 'comparisons' if key in ('saturated', 'borda.updates') else 'cases' if key == 'replay.n' else 'submissions'
                emit(f'precision.{key}', val, 'full OLL roster', pr['n'], f'precision_audit/ollv2/{path}',
                     arm='fine vs coarse input lattices', metric=key, unit=unit)
    return rows, claims


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--results', type=Path, default=Path('analysis/results'))
    p.add_argument('--secondary', type=Path, default=Path('analysis/secondary'))
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for name, payload in zip(('result_rows.json', 'claims.json'), export(args.results, args.secondary)):
        (args.out / name).write_text(json.dumps(payload, indent=2) + '\n')


if __name__ == '__main__':
    main()
