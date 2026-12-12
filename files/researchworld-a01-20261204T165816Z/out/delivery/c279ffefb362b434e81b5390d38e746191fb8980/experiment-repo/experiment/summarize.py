"""Aggregate validated case outputs; source of the paper-facing result dictionary."""
from __future__ import annotations

import argparse
from itertools import combinations
import json
from pathlib import Path

import numpy as np
import pandas as pd

from boards import SCALE, load
from frontier import RULES, endpoints

DESIGN = ['board', 'variant', 'cap_mode', 'tie', 'cap', 'omitted_task', 'n', 'm']
COHORTS = ('all', 'top_quarter')


def prepare(cases: pd.DataFrame) -> pd.DataFrame:
    if cases.duplicated(DESIGN + ['entry', 'rule']).any():
        raise AssertionError('Duplicate case keys')
    primary = cases.query("variant == 'published' and cap_mode == 'absolute' and tie == 'cofirst' and omitted_task == ''")
    def k_aligned(p):
        return p.sort_values(['entry', 'rule', 'cap']).k.where(p.k >= 0, p.m + 1).to_numpy()
    relative = cases.query("variant == 'published' and cap_mode == 'headroom' and tie == 'cofirst' and omitted_task == ''")
    strict = cases.query("variant == 'published' and cap_mode == 'absolute' and tie == 'strict' and omitted_task == ''")
    np.testing.assert_array_equal(k_aligned(primary.query('cap == 100')), k_aligned(relative.query('cap == 100')))
    assert np.all(k_aligned(primary) <= k_aligned(relative)), 'Reducing score caps improved feasibility'
    assert np.all(k_aligned(primary) <= k_aligned(strict)), 'Strict first was easier than co-first'
    ordered = cases.sort_values('cap').assign(cost=lambda x: x.k.where(x.k >= 0, x.m + 1))
    d = ordered.groupby([c for c in DESIGN if c != 'cap'] + ['entry', 'rule'], sort=False).cost.diff()
    assert not (d > 0).any(), 'A larger cap made an entry harder to move to first'
    ref = primary.query("cap == 1 and rule == 'mean'")[['entry', 'reference_rank', 'common_challenger', 'n']].copy()
    ref['published_top_quarter'] = ref.common_challenger & (ref.reference_rank <= np.ceil(ref.n / 4))
    ref = ref.rename(columns={'common_challenger': 'published_challenger'})
    # Holding the primary cohort fixed, intersect with each variant's retained entries.
    # A different score convention or deletion can put one of these entries first (k=0), separately counted.
    out = cases.merge(ref[['entry', 'published_challenger', 'published_top_quarter']], on='entry', validate='many_to_one')
    assert len(out) == len(cases)
    return out


def cohort_filter(cases: pd.DataFrame, cohort: str) -> pd.DataFrame:
    return cases.loc[cases['published_challenger' if cohort == 'all' else 'published_top_quarter']]


def reachability(cases: pd.DataFrame) -> pd.DataFrame:
    keys = DESIGN + ['rule']
    out = []
    for cohort in COHORTS:
        for vals, g in cohort_filter(cases, cohort).groupby(keys, sort=True):
            m = vals[DESIGN.index('m')]
            sizes = np.bincount(g.k.where(g.k >= 0, m + 1), minlength=m + 2)
            for budget, success in enumerate(sizes.cumsum()[:-1]):
                out.append((*vals, cohort, budget, len(g), int(sizes[0]), int(sizes[-1]), int(success), int(success-sizes[0]), success / len(g)))
    return pd.DataFrame(out, columns=keys + ['cohort', 'budget', 'targets', 'already_first', 'unreachable',
                                            'success', 'new_success', 'success_rate'])


def random_comparison(results: Path, name: str, cases: pd.DataFrame, reach: pd.DataFrame) -> pd.DataFrame:
    rand = pd.read_parquet(results / f'{name}_random.parquet')
    mc = pd.read_parquet(results / f'{name}_mc.parquet')
    ref = cases.query("variant == 'published' and cap_mode == 'absolute' and tie == 'cofirst' and omitted_task == ''")
    ref = ref[['cap', 'entry', 'rule', 'published_challenger', 'published_top_quarter']]
    assert len(ref) == len(rand)
    joined = ref.merge(rand, on=['cap', 'entry', 'rule'], validate='one_to_one')
    out = []
    for c in COHORTS:
        for (cap, rule), g in cohort_filter(joined, c).groupby(['cap', 'rule']):
            m = g.m.iloc[0]
            probabilities = np.stack(g.p_success).mean(axis=0)
            matched = reach.query("variant == 'published' and cap_mode == 'absolute' and tie == 'cofirst' and omitted_task == '' and cap == @cap and rule == @rule and cohort == @c").sort_values('budget')
            assert (matched.targets == len(g)).all()
            opt = matched.success_rate.to_numpy()
            if name == 'helm':
                uncertainty = mc.query('cap == @cap and rule == @rule and cohort == @c').sort_values('k')
                np.testing.assert_allclose(uncertainty.p_success, probabilities, atol=1e-12)
                assert (uncertainty.n_entries == len(g)).all()
                low, high = uncertainty.mc_low_95.to_numpy(), uncertainty.mc_high_95.to_numpy()
                estimator = 'permutation_mc'
            else:
                low, high = probabilities, probabilities
                estimator = 'exact_uniform_subsets'
            assert np.all(opt + 1e-12 >= probabilities)
            for k in range(m + 1):
                out.append((name, cap, rule, c, k, m, len(g), opt[k], probabilities[k], low[k], high[k],
                            opt[k] - probabilities[k], max(0, opt[k] - high[k]), opt[k] - low[k], estimator))
    return pd.DataFrame(out, columns=['board', 'cap', 'rule', 'cohort', 'budget', 'm', 'targets', 'optimal', 'uniform',
                                      'uniform_low', 'uniform_high', 'premium', 'premium_low', 'premium_high', 'estimator'])


def paired(cases: pd.DataFrame) -> pd.DataFrame:
    ret = []
    for c in COHORTS:
        p = cohort_filter(cases, c).query("variant == 'published' and cap_mode == 'absolute' and tie == 'cofirst' and omitted_task == ''")
        for (name, cap, m), g in p.groupby(['board', 'cap', 'm']):
            vals = g.pivot(index='entry', columns='rule', values='k')
            all_feasible = (vals >= 0).all(axis=1)
            for a, b in combinations(RULES, 2):
                a_k, b_k = vals[a].where(vals[a] >= 0, m + 1), vals[b].where(vals[b] >= 0, m + 1)
                both = (a_k <= m) & (b_k <= m)
                ret.append((name, cap, c, a, b, len(vals), int((a_k < b_k).sum()), int((b_k < a_k).sum()),
                            int((a_k == b_k).sum()), int((both & (a_k < b_k)).sum()), int((both & (b_k < a_k)).sum()),
                            int((a_k > m).sum()), int((b_k > m).sum()), int(all_feasible.sum()),
                            float(vals.loc[all_feasible, a].median()) if all_feasible.any() else None,
                            float(vals.loc[all_feasible, b].median()) if all_feasible.any() else None))
    return pd.DataFrame(ret, columns=['board', 'cap', 'cohort', 'a', 'b', 'targets', 'a_cheaper', 'b_cheaper', 'tie',
                                     'a_cheaper_both_finite', 'b_cheaper_both_finite', 'a_unreachable', 'b_unreachable',
                                     'all_three_feasible', 'a_median_all_feasible', 'b_median_all_feasible'])


def field_matched(cases: pd.DataFrame, baseline_reach: pd.DataFrame) -> pd.DataFrame:
    """Separate rival-field changes from changes in which challengers are counted."""
    fixed_mode = cases.query("cap_mode == 'absolute' and tie == 'cofirst' and omitted_task == ''")
    primary = fixed_mode.query("variant == 'published'")
    out = []
    for variant in ('raw', 'dedup', 'available'):
        alt = fixed_mode[fixed_mode.variant == variant]
        shared = primary[primary.entry.isin(alt.entry.unique())]
        assert len(alt) == len(shared)
        orig = reachability(shared)
        for view, tbl in [('original_field_full_cohort', baseline_reach),
                          ('original_field_matched_cohort', orig), ('altered_field_matched_cohort', reachability(alt))]:
            out.append(tbl.assign(comparison=variant, view=view))
    return pd.concat(out, ignore_index=True)


def switch_examples(data: Path, name: str, cases: pd.DataFrame) -> dict:
    p = cases.query("published_challenger and variant == 'published' and cap_mode == 'absolute' and tie == 'cofirst' and omitted_task == '' and cap in [10, 60]")
    k = p.pivot(index=['reference_rank', 'entry'], columns=['cap', 'rule'], values='k').sort_index()
    match = ((k[(10, 'median')] < k[(10, 'mean')]) & (k[(60, 'mean')] < k[(60, 'median')])
             & k.loc[:, pd.IndexSlice[:, ['mean', 'median']]].ge(0).all(axis=1))
    out = {'caps': [10, 60], 'finite_crossover_count': int(match.sum()), 'example': None}
    if match.any():
        rank, entry = k[match].index[0]
        board = load(data, name)
        i = int(np.flatnonzero(board.ids == entry)[0])
        x = board.scores[i]
        chosen = p.loc[p.entry == entry]
        display = []
        for (cap, rule), row in chosen.set_index(['cap', 'rule']).iterrows():
            tasks = [j for j in range(len(x)) if int(row.witness_mask) & (1 << j)]
            hi = endpoints(x, int(cap), 'absolute')
            gain = sum(int(hi[j] - x[j]) for j in tasks)
            assert len(tasks) == max(0, row.k) and gain == row.witness_gain_ticks
            display.append(dict(cap=cap, rule=rule, k=int(row.k), baseline_rank=int(row.baseline_rank),
                                tasks=[board.tasks[j] for j in tasks], witness_total_points=100 * gain / SCALE))
        out['example'] = dict(entry=entry, reference_rank=int(rank), cases=display)
    return out


def records(frame: pd.DataFrame) -> list[dict]:
    return json.loads(frame.to_json(orient='records', double_precision=14))


def main(data: Path, results: Path) -> None:
    all_r, all_rand, all_p = [], [], []
    report = {}
    for name in ('helm', 'oll'):
        c = prepare(pd.read_parquet(results / f'{name}_cases.parquet'))
        r = reachability(c)
        rr = random_comparison(results, name, c, r)
        p = paired(c)
        all_r.append(r)
        all_rand.append(rr)
        all_p.append(p)
        base = r.query("variant == 'published' and cap_mode == 'absolute' and tie == 'cofirst' and omitted_task == ''")
        one_third = base.query('budget == m // 3')
        full = base.query('budget == m')
        primary = c.query("published_challenger and variant == 'published' and cap_mode == 'absolute' and tie == 'cofirst' and omitted_task == ''")
        mid = c.query("published_challenger and variant == 'published' and omitted_task == '' and rule == 'borda'")
        fix = mid.query("tie == 'cofirst' and cap_mode == 'absolute'").assign(
            cheaper=lambda z: ((z.k_fixed_borda == -1) | (z.k_fixed_borda > z.k)) & (z.k >= 0))
        loo = r.query('omitted_task != ""')
        def spans(t):
            return (t.groupby(['cap', 'rule', 'cohort', 'budget']).agg(
                min_count=('success', 'min'), max_count=('success', 'max'),
                min_new_success=('new_success', 'min'), max_new_success=('new_success', 'max'),
                targets=('targets', 'first'), n_omissions=('omitted_task', 'nunique')).reset_index())
        span_fraction = spans(loo.query('budget == m // 3'))
        span_count = spans(loo.query('budget == (m+1) // 3'))
        sens = r.query('omitted_task == "" and cap in [5, 10, 20, 40, 60] and (budget == m // 3 or budget == m)')
        report[name] = dict(fields=json.loads((results / f'{name}_metadata.json').read_text()),
                            rows=len(c), solver_counts=c.solver.value_counts().to_dict(),
                            primary_cohorts=base.targets.unique().tolist(),
                            main_one_third=records(one_third), main_full=records(full),
                            one_third_random=records(rr.query('budget == m // 3')),
                            paired=records(p),
                            median_mean_crossover=switch_examples(data, name, c),
                            frozen_borda=records(fix.groupby('cap').agg(challengers=('k', 'size'),
                                                                       better_recomputed=('cheaper', 'sum'),
                                                                       originally_first_rival_overtaken=('rival_leader_switch', 'sum')).reset_index()),
                            primary_leader_switches=int(primary.rival_leader_switch.sum()),
                            leave_one_out_one_third=records(span_fraction),
                            leave_one_out_fixed_count=records(span_count), sensitivity=records(sens))
        if name == 'oll':
            matched = field_matched(c, base)
            matched.to_parquet(results / 'field_matched.parquet', index=False)
            report[name]['field_matched'] = records(matched.query('cap in [10, 20, 40, 60] and (budget == m // 3 or budget == m)'))
    for tables, file in [(all_r, 'reach'), (all_rand, 'control'), (all_p, 'paired')]:
        pd.concat(tables, ignore_index=True).to_parquet(results / f'{file}.parquet', index=False)
    (results / 'summary.json').write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n')


if __name__ == '__main__':
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('--data', type=Path, default=Path('data'))
    a.add_argument('--results', type=Path, default=Path('results'))
    args = a.parse_args()
    main(args.data, args.results)
