"""Render the checked primary census and targeting artifacts (no solver reruns)."""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import deficit_sheet, frontier_sheet, tables
from .encoding import (BUDGETS_PP_PER_TASK, OUTCOMES, anchor_transitions, first_tested_cap_counts,
                       illustration_index, marked_breadths, minimum_breadth, outcome_codes,
                       outcome_counts)


LABELS = {'helm': 'HELM MMLU', 'hf': 'HF Open LLM'}
COLS = ('both', 'mean_only', 'other_only', 'neither')
MODES = ('actual', 'mean_gap', 'median_gap')
CAPS = (.01, .025, .05, .10, .20, .40, 1.)
CAP, BP, TOL = .10, 1., 1.e-12
SCOPE = {'all': 'All challengers', 'near': 'Near leaders', 'valid': 'Common-valid challengers',
         'valid_near': 'Common-valid near leaders'}


def require(ok, message):
    if not bool(ok):
        raise ValueError(message)


def one(frame, **where):
    for name, val in where.items():
        frame = frame.loc[frame[name] == val]
    require(len(frame) == 1, f'Need exactly one summary row for {where!r}, got {len(frame)}')
    return frame.iloc[0]


def passes(cost, d, bp):
    # Identical to analysis/census.py:passes at this analysis revision, including
    # the order of operations; never recode an infinite cost as a success.
    return np.isfinite(cost) & (cost <= d * (bp/100) + TOL)


def read_json(path):
    return json.loads(path.read_text())


def _write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + '\n')


def _native(path, headings, columns, body):
    path.write_text(tables._tabular(columns, headings, body))


def _count_str(z):
    return '/'.join(str(int(x)) for x in z)


def scorecard_table(boards, sources):
    """Short human names here; exact leader/row identifiers stay in cohort outputs."""
    h_version = next(x['url'].split('/releases/')[1].split('/')[0]
                     for x in sources if x['file'] == 'helm_summary.json')
    hf_version = next(x['url'].split('/resolve/')[1].split('/')[0]
                      for x in sources if x['file'] == 'hf.parquet')
    m = [b['meta'] for b in boards]
    row = tables._row
    body = [
        row('Snapshot', h_version, r'\texttt{' + hf_version[:7] + '}'),
        row('Task unit', f"{m[0]['n_tasks']} MMLU subjects", f"{m[1]['n_tasks']} benchmark families"),
        row('Score', 'Exact-match accuracy', 'Displayed task score'),
        row('Source / eligible entries', *(f"{a['n_source']:,}/{a['n_eligible']:,}" for a in m)),
        row('Ineligible entries', 'None' if not m[0]['excluded'] else len(m[0]['excluded']),
            f"{len(m[1]['excluded'])} flagged"),
        row('Mean reconciliation, max. abs. error (pp)',
            *(r'$<10^{-12}$' if 0 < a['max_abs_reconciliation_pp'] < 1e-12
              else f"{a['max_abs_reconciliation_pp']:.4g}" for a in m)),
        row('Baseline leaders: mean / median',
            *(f"{len(a['leaders']['mean'])}/{len(a['leaders']['median'])}" for a in m)),
        row('Paired challengers', *(f"{a['n_paired_median']:,}" for a in m)),
        row('Near leaders (paired)', *(f"{a['n_near_paired_median']:,}" for a in m)),
        row('Reference-mean rank cutoff', *(f"{a['n_near_rank_cutoff']:,}" for a in m)),
    ]
    return tables._tabular('lrr', [row('', 'HELM MMLU', 'HF Open LLM')], body)


def _mask_for(scope, t):
    k = np.ones(len(t), bool)
    if 'near' in scope:
        k &= t['near'].to_numpy(bool)
    if 'valid' in scope:
        k &= t['valid'].to_numpy(bool)
    return k


def _verify_cohort(root, meta, t):
    roster = pd.read_parquet(root/'roster.parquet')
    require(len(roster) == meta['n_source'] and int(roster['included'].sum()) == meta['n_eligible'],
            'Source roster counts do not match cohort metadata.')
    require(roster.loc[~roster['included'], ['id','exclusion']].to_dict('records') == meta['excluded'],
            'Roster exclusions do not match cohort metadata.')
    require(roster['reconciliation_pp'].abs().max() == meta['max_abs_reconciliation_pp'],
            'Source-public aggregate reconciliation mismatch.')
    require(len(t) == meta['n_eligible'] and not t['id'].duplicated().any()
            and np.array_equal(t['row'], np.arange(len(t)))
            and set(t['id']) == set(roster.loc[roster['included'],'id']), 'Invalid target crosswalk.')
    for role, leaders in meta['leaders'].items():
        expect = [(r['id'], r['score']) for r in leaders]
        got = list(t.loc[t['leader_'+role], ['id','base_'+role]].itertuples(index=False, name=None))
        require(expect == got, f'Leader metadata mismatch for {role}.')
    fixed = t.loc[t['paired_median']].set_index('id')
    require(np.array_equal(t['paired_median'], ~(t['leader_mean'] | t['leader_median'])),
            'Cohort changed when excluding baseline leaders.')
    require(np.array_equal(t['near'], t['rank_mean'] <= meta['n_near_rank_cutoff']), 'Invalid near flag.')
    thresholds = fixed[['t_mean','t_median','t_mean_median_gap','t_median_mean_gap']]
    require(np.array_equal(fixed['valid'], (thresholds <= 1).all(axis=1)), 'Invalid common-valid mask.')
    require(int((fixed['t_mean_median_gap'] > 1).sum()) == meta['above_mean_median_gap']
            and int((fixed['t_median_mean_gap'] > 1).sum()) == meta['above_median_mean_gap'],
            'Above-ceiling metadata mismatch.')
    for scope, key in zip(SCOPE, ('n_paired_median','n_near_paired_median','n_common_valid','n_valid_near'), strict=True):
        require(int(_mask_for(scope, fixed).sum()) == meta[key], f'Cohort size mismatch for {scope}.')
    return fixed


def _case_arrays(path, fixed, d):
    # Filter before loading large LFS archives; explicitly align each mode by ID and k.
    cases = pd.read_parquet(path, filters=[('comparison','==','median'), ('cap','==',CAP), ('paired','==',True)])
    costs = {}
    for mode in MODES:
        c = cases.loc[cases['mode'] == mode].set_index(['id','k'])
        key = pd.MultiIndex.from_product((fixed.index, range(d+1)), names=['id','k'])
        require(c.index.is_unique and len(c) == len(key) and key.isin(c.index).all(),
                f'Unexpected target-breadth rows for {mode}.')
        c = c.loc[key]
        for col in ('near','valid','row'):
            require(np.array_equal(c[col], np.repeat(fixed[col].to_numpy(), d+1)),
                    f'Mode {mode} changed {col} membership or target identity.')
        cost = c[['cost_mean','cost_other']].to_numpy(float).reshape(len(fixed), d+1, 2)
        require(not np.any(np.isnan(cost) | (cost < 0)), 'Invalid case costs.')
        costs[mode] = cost
    return costs


def _check_grids_and_transitions(grid, transitions, fixed, costs, d):
    # Independent aggregation from verified cases; verify every displayed share
    # against the owner-computed summary, preserving exact integer outcomes.
    outcomes = {}
    for mode, cost in costs.items():
        outcomes[mode] = {}
        for bp in BUDGETS_PP_PER_TASK:
            z = passes(cost, d, bp)
            outcomes[mode][bp] = outcome_codes(z[..., 0], z[..., 1])
    for mode in MODES:
        for scope in SCOPE:
            take = _mask_for(scope, fixed)
            cube = np.stack([outcome_counts(outcomes[mode][bp][take]) for bp in BUDGETS_PP_PER_TASK])
            view = grid.query('comparison == "median" and cap == @CAP and mode == @mode and cohort == @scope')
            view = view.sort_values(['budget_avg_pp','k'])
            key = np.array([(bp,k) for bp in BUDGETS_PP_PER_TASK for k in range(d+1)])
            require(np.array_equal(view[['budget_avg_pp','k']], key)
                    and np.array_equal(view[list(COLS)], cube.reshape(-1,4))
                    and (view['n'] == int(take.sum())).all(), f'Four-way count mismatch: {mode}/{scope}.')
            require(not view['ambiguous_rows'].any(), 'A displayed grid entry has an unresolved numeric bracket.')
    cubes = {}
    for scope in SCOPE:
        take = _mask_for(scope, fixed)
        ks = marked_breadths(d)
        cubes[scope] = np.array([anchor_transitions(*(outcomes[mode][BP][take,k] for mode in MODES))
                                 for k in ks])
        idx = {v: i for i, v in enumerate(COLS)}
        sub = transitions.query('cohort == @scope and cap == @CAP and budget_avg_pp == @BP and k in @ks')
        expect = np.zeros_like(cubes[scope])
        for r in sub.itertuples(index=False):
            p = (ks.index(r.k), idx[r.actual], idx[r.mean_gap], idx[r.median_gap])
            require(expect[p] == 0 and r.n == int(take.sum()), 'Duplicate/mismatched transition row.')
            expect[p] = r.count
        require(np.array_equal(cubes[scope], expect), 'Same-target anchor transition mismatch.')
    return outcomes, cubes


def _case_illustration(root, fixed, d, cost, outcome):
    k = (d+3)//4
    group = outcome[:,k]
    pick = illustration_index(fixed.index.astype(str).to_numpy(dtype=str), fixed['rank_mean'], group)
    if pick is None:
        return {'n': 0, 'reason': 'No paired challengers'}
    row = fixed.iloc[pick]
    with np.load(root/f'witnesses_{CAPS.index(CAP)}.npz') as file:
        edited = np.count_nonzero(file['median_actual_delta'][int(row['row']), :, k] > TOL, axis=-1)
    result = {'id': fixed.index[pick], 'rank_mean': int(row['rank_mean']), 'allowed_k': k,
              'd': d, 'cap_pp': 100*CAP, 'budget_total_pp': d*BP, 'outcome': OUTCOMES[group[pick]],
              'n_in_outcome': int(np.count_nonzero(group == group[pick])), 'n': len(group), 'rules': {}}
    for i, r in enumerate(('mean','median')):
        f = cost[pick,k,i]
        finite = np.isfinite(f)
        result['rules'][r] = {
            'actual_deficit_aggregate_pp': 100*row['g_'+r],
            'minimum_total_pp': float(100*f) if finite else None,
            'witness_breadth': int(edited[i]) if finite else None,
            'budget_status': 'passes' if passes(f,d,BP) else 'over budget' if finite else 'infeasible',
        }
    return result


def _check_minimum_breadth(root, fixed, d, costs):
    frame = pd.read_parquet(root/'min_breadth.parquet', filters=[('cap','==',CAP), ('paired','==',True)])
    result = {}
    for bp in BUDGETS_PP_PER_TASK:
        sub = frame.loc[frame['budget_avg_pp'] == bp].set_index('id')
        require(len(sub) == len(fixed) and sub.index.is_unique and fixed.index.isin(sub.index).all(),
                'Minimum-breadth roster mismatch.')
        sub = sub.loc[fixed.index]
        checked = []
        for r, column in enumerate(('min_k_mean','min_k_median')):
            x = minimum_breadth(passes(costs[...,r], d, bp))
            x = np.where(np.isfinite(x), x, -1).astype(int)
            require(np.array_equal(sub[column], x), f'Minimum-breadth mismatch: {bp}/{column}.')
            checked.append(x)
        result[bp] = np.column_stack(checked)
    return result


def _targeting(path, board):
    """Check all displayed oracle/MC values against their paired support counts."""
    name, meta, fixed = board['name'], board['meta'], board['fixed']
    d = meta['n_tasks']
    datafile = path/f'{name}_targeting.csv'
    summary = pd.read_csv(datafile, float_precision='round_trip')
    supports = pd.read_parquet(path/f'{name}_supports.parquet', filters=[('cap','==',CAP), ('budget_avg_pp','==',BP)])
    scopes = []
    details = []
    for scope in ('all','near'):
        take = _mask_for(scope, fixed)
        n = int(take.sum())
        cells = []
        for k in marked_breadths(d):
            row = one(summary, cap=CAP, budget_avg_pp=BP, cohort=scope,k=k)
            v = supports.loc[supports['k'] == k].set_index('id')
            require(len(v) == len(fixed) and v.index.is_unique and fixed.index.isin(v.index).all(),
                    'Uniform support target keys incomplete or duplicate.')
            v = v.loc[fixed.index[take]]
            exact_flags = v['exact'].to_numpy(bool)
            require(row.n == n and row.n_exact == int(exact_flags.sum()), 'Support denominator mismatch.')
            ns = v['n_support'].to_numpy(float)
            h = v[['both','mean_only','median_only','neither']].to_numpy(int)
            require(np.array_equal(h.sum(axis=1),ns) and np.all(ns>0), 'Support counts do not sum to N draws.')
            p = h/ns[:,None]
            m, g = p[:,0]+p[:,1], p[:,0]+p[:,2]
            denom = np.where(exact_flags, np.inf, ns-1)
            var = np.column_stack((m*(1-m),g*(1-g),p[:,1]+p[:,2]-(g-m)**2))/denom[:,None]
            mcse = np.sqrt(np.maximum(var,0).sum(axis=0))/n
            require(np.allclose(mcse,[row.se_mean,row.se_median,row.se_median_minus_mean],rtol=0,atol=1e-14)
                    and np.allclose([m.mean(),g.mean(),p[:,0].mean(),g.mean()-m.mean()],
                                    [row.uniform_mean,row.uniform_median,row.uniform_both,row.uniform_median_minus_mean],
                                    rtol=0,atol=1e-14), 'Uniform or paired precision mismatch.')
            o = v[['oracle_mean','oracle_median']].to_numpy(bool)
            f = board['costs']['actual'][take,k]
            require(np.array_equal(o,passes(f,d,BP)) and np.allclose(o.mean(axis=0),
                    [row.oracle_mean,row.oracle_median],rtol=0,atol=1e-14), 'Targeting oracle mismatch.')
            exact = bool(exact_flags.all())
            ses = (None,)*3 if exact else (row.se_mean,row.se_median,row.se_median_minus_mean)
            om, og = map(int,o.sum(axis=0))
            cells.append(tables.TargetingCell(k,om,og,row.uniform_mean,row.uniform_median,
                                               row.uniform_median_minus_mean,exact,*ses))
            details.append({**row.to_dict(), 'mean_oracle_n': om, 'median_oracle_n': og})
        scopes.append(tables.TargetingScope(LABELS[name],SCOPE[scope],d,n,tuple(cells)))
    return scopes, details


def _extras(boards, out):
    """Compact appendix readouts; full unrounded grids stay in analysis outputs."""
    row = tables._row
    caps = []
    minima = []
    anchor = []
    brackets = []
    cap_brackets_by_k = []
    for board in boards:
        name, meta, grid = board['name'], board['meta'], board['grid']
        d = meta['n_tasks']
        ks = marked_breadths(d)
        require(len(ks)==4, 'Tabular appendix expects four distinct locked breadths.')
        for scope in ('all','near'):
            n = int(_mask_for(scope, board['fixed']).sum())
            sub = grid.query('comparison == "median" and mode == "actual" and cohort == @scope')
            header = r'\textit{' + f'{LABELS[name]}, {SCOPE[scope]}, $N={n:,}$' + '}'
            caps.append(r'\multicolumn{5}{@{}l}{' + header + r'} \\')
            caps.append(row('$k$',*ks))
            for c in CAPS:
                data = [one(sub,cap=c,k=k,budget_avg_pp=BP) for k in ks]
                require(all(int(r.n) == n and int(r[list(COLS)].sum()) == n and r.ambiguous_rows == 0 for r in data),
                        'Cap grid denominators or numerical checks failed.')
                caps.append(row('Headroom' if c == 1 else f'{100*c:g}', *(_count_str(r[list(COLS)]) for r in data)))
            caps.append(r'\addlinespace')
            brackets.append(r'\multicolumn{10}{@{}l}{' + header + f', $k={d}$' + r'} \\')
            for bp in (BP, np.inf):
                for k in ks:
                    data = [one(sub,cap=c,k=k,budget_avg_pp=bp) for c in CAPS]
                    require(all(int(r.n) == n and int(r[list(COLS)].sum())==n and r.ambiguous_rows==0 for r in data),
                            'Incorrect cap bracket denominator or unresolved numeric check.')
                    for rule, exclusive in (('Mean','mean_only'),('Median','other_only')):
                        bins = first_tested_cap_counts([int(r.both)+int(r[exclusive]) for r in data], n)
                        cap_brackets_by_k.append(dict(board=name,cohort=scope,k=k,d=d,n=n,
                            budget_avg_pp='unbounded' if np.isinf(bp) else bp,rule=rule,
                            first_passing_cap_pp=dict(zip(('1','2.5','5','10','20','40','100','none'),
                                                          bins.tolist(),strict=True))))
                        if k==d:
                            brackets.append(row(r'$\infty$' if np.isinf(bp) else f'{bp:g}',rule,*bins))
            brackets.append(r'\addlinespace')
            take = _mask_for(scope,board['fixed'])
            m = board['minima'][BP][take]
            read = []
            for r in m.T:
                x = r[r>=0]
                label = (str(x.min()) if x.min()==x.max() else f'{x.min()}--{x.max()}') if len(x) else '--'
                read.extend((label,f'{n-len(x):,}'))
            minima.append(row(LABELS[name],SCOPE[scope],f'{n:,}',*read))
            cube = board['cubes'][scope]
            anchor.append(r'\multicolumn{4}{@{}l}{' + header + r'} \\')
            for i,k in enumerate(ks):
                x = cube[i]
                anchor.append(row(k,_count_str(x.sum((1,2))),_count_str(x.sum((0,2))),_count_str(x.sum((0,1)))))
            anchor.append(r'\addlinespace')
        require(np.array_equal(board['cubes']['valid'],board['cubes']['all'])
                and np.array_equal(board['cubes']['valid_near'],board['cubes']['near'])
                and meta['n_common_valid'] == meta['n_paired_median'],
                'This appendix layout needs a separate common-valid scope table when cohorts differ.')
    _native(out/'cap_grid.tex',[row('Cap (pp)',r'\multicolumn{4}{c}{Counts by allowed breadth}')], 'lrrrr', caps[:-1])
    _native(out/'minimum_breadth.tex',[
        row('','','',r'\multicolumn{2}{c}{Mean}',r'\multicolumn{2}{c}{Median}'),
        r'\cmidrule(lr){4-5}\cmidrule(lr){6-7}',
        row('Scorecard','Cohort','$N$','Min. $k$','Unreachable','Min. $k$','Unreachable')],
        'llrrrrr', minima)
    _native(out/'anchor_counts.tex',[row('$k$','Actual rivals','Mean deficit','Median deficit')], 'lrrr', anchor[:-1])
    _native(out/'cap_brackets.tex',[
        row('', '', r'\multicolumn{7}{c}{First reaching tested cap (pp)}',''),
        r'\cmidrule(lr){3-9}',
        row('Budget', 'Rule', '1', '2.5', '5', '10', '20', '40', '100', 'None')],
        'rlrrrrrrrr', brackets[:-1])
    _write_json(out/'cap_brackets_by_k.json',cap_brackets_by_k)


def _primary_grid_readout(boards):
    """Cell-level directions and matched cap contrasts, not dominance over targets."""
    records = []
    for board in boards:
        name, d, grid = board['name'], board['meta']['n_tasks'], board['grid']
        for cohort in ('all','near'):
            actual = grid.query('comparison == "median" and mode == "actual" and cohort == @cohort')
            main = actual.query('cap == @CAP and k > 0')
            require(len(main)==d*len(BUDGETS_PP_PER_TASK), 'Incomplete positive-breadth primary grid.')
            x = (main['other_only'] - main['mean_only']).to_numpy()
            controls = []
            for bp in (BP,np.inf):
                for cap in (CAP,.4,1.):
                    row = one(actual,cap=cap,k=d,budget_avg_pp=bp)
                    require(row.ambiguous_rows==0 and row[list(COLS)].sum()==row.n,
                            'Unverified cap/point control.')
                    controls.append({'cap_pp': 100*cap,'k':d,'budget_avg_pp':bp if np.isfinite(bp) else 'unbounded',
                                     **{key:int(row[col]) for key,col in zip(OUTCOMES,COLS,strict=True)}})
            records.append(dict(board=name,cohort=cohort,n=int(main['n'].iloc[0]),cells=len(main),
                                median_favoring=int((x>0).sum()),tied=int((x==0).sum()),
                                mean_favoring=int((x<0).sum()),full_breadth_controls=controls))
    return records


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--census', type=Path, default=Path('analysis/results/census'))
    cli.add_argument('--targeting', type=Path, default=Path('analysis/results/targeting'))
    cli.add_argument('--out', type=Path, default=Path('displays/generated'))
    a = cli.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    ver = read_json(a.census/'verification.json')
    boards, examples, sheet, anchors, effort, persistence, targeting, details = ([] for _ in range(8))
    files = [a.census/'primary_sources.json', a.census/'verification.json']
    for name, label in LABELS.items():
        root = a.census/name
        meta = read_json(root/'cohort.json')
        require(ver[name]['checked_finite_witnesses'] == meta['n_witnesses'], 'Unchecked cohort revision.')
        d = meta['n_tasks']
        grid = pd.read_csv(root/'paired_grid.csv', float_precision='round_trip')
        trans = pd.read_csv(root/'transitions.csv', float_precision='round_trip')
        require(len(grid)==ver[name]['checked_grid_rows'] and len(trans)==ver[name]['checked_transition_rows'],
                'Checked grid or transition dimensions changed.')
        fixed = _verify_cohort(root,meta,pd.read_parquet(root/'targets.parquet'))
        costs = _case_arrays(root/'cases.parquet',fixed,d)
        outcome, cubes = _check_grids_and_transitions(grid,trans,fixed,costs,d)
        actual = costs['actual']
        all_at_cap = np.stack([outcome_counts(outcome['actual'][bp]) for bp in BUDGETS_PP_PER_TASK])
        sheet.append(frontier_sheet.BoardSheet(label,len(fixed),d,all_at_cap))
        anchor_counts = np.stack([cubes['all'].sum(axis=axes) for axes in ((2,3),(1,3),(1,2))],axis=1)
        anchors.append(deficit_sheet.DeficitBoard(label,d,len(fixed),anchor_counts))
        persistence.append(tables.GapPersistence(label,d,len(fixed),cubes['all']))
        effort.append(tables.EffortRow(label,d,*actual[:,(d+3)//4].T))
        examples.append({'board': name, **_case_illustration(root,fixed,d,actual,outcome['actual'][BP])})
        minima = _check_minimum_breadth(root,fixed,d,actual)
        board = dict(name=name,meta=meta,fixed=fixed,costs=costs,cubes=cubes,grid=grid,minima=minima)
        scopes, detail = _targeting(a.targeting,board)
        boards.append(board)
        targeting.extend(scopes)
        details.extend(detail)
        files += [root/f for f in ('cohort.json','paired_grid.csv','transitions.csv','targets.parquet',
                                   'cases.parquet','roster.parquet','min_breadth.parquet','witnesses_3.npz')]
        files += [a.targeting/f'{name}_{s}' for s in ('targeting.csv','supports.parquet')]
    _extras(boards,a.out)
    (a.out/'scorecards.tex').write_text(scorecard_table(boards,read_json(a.census/'primary_sources.json')))
    (a.out/'effort.tex').write_text(tables.effort_table(effort))
    (a.out/'gap_persistence.tex').write_text(tables.persistence_table(persistence))
    (a.out/'targeting.tex').write_text(tables.targeting_table(targeting))
    frontier_sheet.render(sheet,a.out/'actual_rivals.pdf',width_in=5.5,min_font_pt=9)
    deficit_sheet.render(anchors,a.out/'matched_deficits.pdf',width_in=5.5,min_font_pt=9)
    _write_json(a.out/'primary_grid_readout.json',_primary_grid_readout(boards))
    _write_json(a.out/'frontier_examples.json',examples)
    _write_json(a.out/'targeting_readout.json',details)
    _write_json(a.out/'source_hashes.json',{
        str(Path('census')/p.relative_to(a.census) if p.is_relative_to(a.census)
            else Path('targeting')/p.relative_to(a.targeting)): sha256(p.read_bytes()).hexdigest()
        for p in files
    })
    print('Verified census, all locked transitions, minimum breadth, and targeting cells; wrote',a.out)


if __name__ == '__main__':
    main()
