"""Check story summaries from the experiment owner's cases, not an optimizer.

Usage: python review/check_story_scope.py EXPERIMENT/analysis/results open.parquet
Second argument is the pinned Open LLM contents parquet (SHA-256 in brief-v1.md).
Requires pandas and PyArrow. Scores enter the target-duplication and floor checks.
"""
import hashlib
import json
from pathlib import Path
import sys

import pandas as pd


TASKS = ['IFEval', 'BBH', 'MATH Lvl 5', 'GPQA', 'MUSR', 'MMLU-PRO']
RULES = ['mean', 'median', 'borda']
ROOT = Path(sys.argv[1])
OPEN = Path(sys.argv[2])
assert hashlib.sha256(OPEN.read_bytes()).hexdigest() == 'f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5'


for board, anchor in [('helm', 10), ('openllm', 2)]:
    path = ROOT / board
    lattice = json.loads((path / 'metadata.json').read_text())['precision_lattice']
    entrants = pd.read_csv(path / 'entrants.csv.gz').set_index('entrant')
    matched = entrants.index[entrants.matched == 1]
    native = entrants.index[entrants.mean_rank <= 20]
    native_main_challengers = entrants.index[entrants.mean_rank.between(2, 20)]
    primary = pd.read_csv(path / 'primary_cases.csv.gz')
    costs = primary.pivot(index=['entrant', 'cap'], columns='rule', values='k')
    assert not (primary.status == 'unresolved').any()
    replay_path = path / 'all_endpoint_cases.csv.gz'
    if replay_path.is_file():
        join_keys = ['board', 'entrant', 'rule', 'cap', 'tasks']
        replay = pd.read_csv(replay_path)
        joined = primary.merge(replay, on=join_keys, how='outer', validate='one_to_one', indicator=True)
        assert joined._merge.eq('both').all()
        assert joined.status.eq(joined.certified_status).all()
        assert joined.k.fillna(-1).eq(joined.certified_k.fillna(-1)).all()
        assert joined.all_endpoint_reachable.eq(joined.all_endpoint_margin.gt(0)).all()
        assert joined.all_endpoint_reachable.eq(joined.status.eq('optimal')).all()
        print(board, 'all-endpoint keys, outcomes, and signed margins agree', len(joined))
    print(board, 'matched', len(matched), 'native', len(native), 'overlap', len(native.intersection(matched)),
          'native non-mean-leader omissions', len(native_main_challengers.difference(matched)))
    populations = [('matched', matched), ('native', native),
                   ('native_challengers', native_main_challengers), ('all', entrants.index)]
    for pop_name, population in populations:
        for cap in (5, 10):
            subset = costs.xs(cap, level='cap').loc[population, RULES]
            print(board, pop_name, cap, 'any-budget', subset.notna().sum().tolist(),
                  f'budget-{anchor}', subset.le(anchor).sum().tolist())
            a, b = subset['mean'], subset['median']
            print('  mean-fewer / median-fewer / finite tie / mean-only / median-only / neither',
                  [int(z.sum()) for z in (a < b, b < a, a == b, a.notna() & b.isna(),
                                          a.isna() & b.notna(), a.isna() & b.isna())])
            if board == 'openllm' and pop_name == 'matched' and cap == 10:
                idx = subset.index[a.notna() & b.isna()]
                ranks = entrants.loc[idx, ['mean_rank', 'median_rank', 'borda_rank']]
                print('  matched mean-not-median ranks and K:', ranks.join(subset.loc[idx]).to_dict('records'))

    intervals = pd.read_csv(path / 'ordering_intervals.csv.gz')
    finite_and_extended = {}
    for points in (20, 100):
        records = intervals[intervals.lo_cap_int <= points * lattice // 100]
        by_id = records.groupby('entrant').state.agg(set)
        assert set(by_id.index) == set(matched)
        finite = [i for i, s in by_id.items() if {'mean_fewer', 'median_fewer'} <= s]
        extended = [i for i, s in by_id.items() if s & {'mean_fewer', 'mean_only'} and
                    s & {'median_fewer', 'median_only'}]
        finite_and_extended[points] = finite, extended
        print(board, points, 'finite reverse', len(finite), 'extended reverse', len(extended))

    fixed_rival_path = path / 'fixed_champion_cases.csv.gz'
    if fixed_rival_path.is_file():
        common = pd.read_csv(fixed_rival_path)
        if board == 'helm':
            assert common.all_rival_median_k.fillna(-1).eq(common.head_to_head_median_k.fillna(-1)).all()
            print('  fixed-rival check leaves HELM median budgets unchanged on grid')
        else:
            exceptions = common[(common.cap == 10) & common.strict_mean_k.notna() & common.all_rival_median_k.isna()]
            at_ten = costs.xs(10, level='cap').loc[matched]
            assert set(exceptions.entrant) == set(at_ten.index[at_ten['mean'].notna() & at_ten['median'].isna()])
            print('  fixed-rival median breadth for Open exceptions:', exceptions.head_to_head_median_k.tolist())

    target = pd.read_csv(path / 'targeting_summary.csv')
    t = target[(target.cap == 5) & (target.budget == anchor) & (target.rule == 'median')]
    values = t[['population', 'n', 'oracle', 'lowest_score', 'one_step', 'random_p']]
    print('  same-budget target controls:', values.to_dict('records'))

    if board == 'openllm':
        floor = pd.Series({'IFEval Raw': 0, 'MATH Lvl 5 Raw': 0, 'GPQA Raw': .25, 'MMLU-PRO Raw': .10})
        pinned = pd.read_parquet(OPEN, columns=['eval_name', *TASKS, *floor.index]).set_index('eval_name')
        raw = pinned[floor.index]
        print('  controlled baseline below floors, full roster:', (raw < floor).sum().to_dict())
        print('  controlled baseline at/below floors, matched:', (raw.loc[matched] <= floor).sum().to_dict())
        scores = pinned[TASKS]
        sel = scores.loc[matched]
        components = [s.removesuffix(' Raw') for s in floor.index]
        baseline = ((sel[components] / 100) * lattice).round().astype('int64')
        below_or_equal = (raw.loc[matched] <= floor).any().any()
        for cap in (2, 5, 10):
            display_end = (baseline + cap * lattice // 100).clip(upper=lattice)
            mapped = ((raw.loc[matched] + cap / 100).clip(upper=1) - floor) / (1 - floor)
            mapped.columns = components
            mapped_end = (mapped.clip(lower=0, upper=1) * lattice).round().astype('int64')
            mapped_end = mapped_end.where(mapped_end.ge(baseline), baseline)
            if not below_or_equal:
                assert (mapped_end >= display_end).all().all()
            print('  mapped endpoint higher-counts', cap, (mapped_end > display_end).sum().to_dict())
        print('Open LLM fixed-cohort distinct vectors (full opponent roster unchanged):', sel.drop_duplicates().shape[0])
        for _, group in sel.groupby(TASKS):
            if len(group) > 1:
                print('  identical vector:', list(group.index))
        for points, (finite, extended) in finite_and_extended.items():
            print('  distinct reversal vectors', points, 'finite', scores.loc[finite].drop_duplicates().shape[0],
                  'extended', scores.loc[extended].drop_duplicates().shape[0])
