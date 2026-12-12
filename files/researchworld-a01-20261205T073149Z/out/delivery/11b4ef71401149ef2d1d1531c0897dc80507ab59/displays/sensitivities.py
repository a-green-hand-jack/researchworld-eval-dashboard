"""Display conventions for validated alternate-design and task-unit results."""
from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

from .encoding import marked_breadths, outcome_codes, outcome_counts, paired_spend_pp
from .generate import BP, CAP, COLS, LABELS, _count_str, _native, _write_json, one, passes, read_json, require
from .tables import _row as row
from .tables import tex

KEYS = ['board', 'design', 'omitted', 'd', 'eps', 'cap_law', 'mode', 'cap', 'k']
EPS = 1.e-6
FOUR = ('both','mean_only','median_only','neither')


def _read(path):
    return pd.read_csv(path, keep_default_na=False, float_precision='round_trip')


def _check_variant(grouped, cell):
    v = grouped.get_group(tuple(cell[k] for k in KEYS))
    require(v['id'].is_unique, 'Duplicate target in alternate-design cell.')
    x = v.loc[v[{'all': 'paired','fixed': 'fixed'}[cell.cohort]]]
    c = x[['cost_mean','cost_median']].to_numpy(float)
    require(len(x) == cell.n and np.all((c>=0) & ~np.isnan(c)), 'Invalid alternate design cases.')
    p = passes(c,cell.d,cell.budget_avg_pp)
    counts = outcome_counts(outcome_codes(*p.T))
    require(np.array_equal(counts,cell[list(COLS)]), 'Alternate-design four-way count mismatch.')
    gaps = paired_spend_pp(*c.T)
    require(len(gaps)==cell.n_finite_pairs, 'Alternate-design finite-pair denominator mismatch.')
    if len(gaps):
        require(np.allclose(np.quantile(gaps,[.1,.5,.9]),
                            [float(cell['diff_pp_q'+str(i)]) for i in (10,50,90)],rtol=0,atol=1.e-11),
                'Alternate-design difference quantiles do not match same-target finite costs.')


def _cases(path):
    df = pd.read_parquet(path, filters=[('mode','==','actual')])
    return df.groupby(KEYS,sort=False)


def _range(a):
    lo, hi = int(min(a)),int(max(a))
    return f'{lo:,}' if lo==hi else f'{lo:,}--{hi:,}'


def _group(cols,label):
    return rf'\multicolumn{{{cols}}}{{@{{}}l}}{{\textit{{{label}}}}} \\'


def _primary(path, name):
    cell = _read(path/name/'paired_grid.csv')
    return cell.query('mode == "actual" and cap == @CAP and budget_avg_pp == @BP and comparison == "median"')


def _alternates(root, primary, out, checks):
    grid = _read(root/'variant_grid.csv')
    churn = _read(root/'variant_cohort.csv')
    require(len(grid)==checks['summary_rows'], 'Alternate-design validated grid length changed.')
    vgroup = _cases(root/'variant_cases.parquet')
    current = grid.query('mode == "actual" and budget_avg_pp == @BP')
    designs, slate, per_deletion = [], [], []
    for name,label in LABELS.items():
        meta = read_json(primary/name/'cohort.json')
        d = meta['n_tasks']
        actual = one(_primary(primary,name),k=d,cohort='all')
        d_slate = d-1
        sub = current.query('board == @name and k == @d')
        spec = [('Co-first sufficient','lead_margin',0.,'absolute',CAP,'fixed'),
                ('Lead of 0.1 pp','lead_margin',1.e-3,'absolute',CAP,'fixed')]
        spec += [(f'{100*c:g}\\% of headroom','proportional_headroom',EPS,'proportional',c,'fixed')
                 for c in (.1,.25,.5,1.)]
        if name=='hf':
            spec += [(name2,design,EPS,'absolute',CAP,scope)
                     for name2,design in (('Raw task scores','raw_scale'),('Include flagged','include_flagged'))
                     for scope in ('fixed','all')]
        designs.append(_group(6,f'{label}, $d={d}$'))
        def display(nm,cohort,x):
            q = f"{float(x['diff_pp_q50']):.2f}" if x.n_finite_pairs else '--'
            return row(nm,cohort,f'{x.n:,}',_count_str(x[list(COLS)]),f'{x.n_finite_pairs:,}',q)
        designs.append(display('Primary','Original',actual))
        for label0,design,eps,law,cap,scope in spec:
            cell = one(sub,design=design,cap=cap,eps=eps,cap_law=law,cohort=scope)
            _check_variant(vgroup,cell)
            designs.append(display(label0, 'Original' if scope=='fixed' else 'Refreshed',cell))
        designs.append(r'\addlinespace')
        deletions = current.query('board == @name and design == "task_deleted" and cap == @CAP and d == @d_slate')
        ch = churn.query('board == @name and design == "task_deleted"').set_index('omitted')
        require(ch.index.is_unique and set(ch.index)==set(meta['task_names']), 'Not one deletion per original task.')
        slate.append(_group(9,f'{label}: {d} omissions, $d={d_slate}$ after each omission'))
        for scope in ('fixed','all'):
            slate.append(_group(9,'Original paired targets' if scope=='fixed' else 'Refreshed paired targets'))
            for k in marked_breadths(d_slate):
                deck = deletions.query('cohort == @scope and k == @k')
                require(len(deck)==d and set(deck['omitted'])==set(ch.index), 'Missing or repeated deletion outcome.')
                old_n = 'n_base' if scope=='fixed' else 'n_pair'
                expected = ch.loc[deck['omitted'],old_n].to_numpy()
                require(np.array_equal(deck['n'],expected), 'Wrong deletion denominator.')
                for _,r in deck.iterrows():
                    _check_variant(vgroup,r)
                    by_id = vgroup.get_group(tuple(r[j] for j in KEYS))
                    declared = ch.loc[r.omitted]
                    require(int((by_id.fixed & ~by_id.paired).sum())==int(declared.new_leaders)
                            and int((by_id.paired & ~by_id.fixed).sum())==int(declared.new_challengers),
                            'Wrong original/refresh cohort churn.')
                    if name=='hf' and k in (marked_breadths(d_slate)[0],d_slate):
                        per_deletion.append({**r.to_dict(), 'new_leaders':int(declared.new_leaders),
                                             'new_challengers':int(declared.new_challengers)})
                slate.append(row(k,_range(deck.n),*[_range(deck[c]) for c in COLS],
                                 _range(deck['other_only']-deck['mean_only']),
                                 _range(ch.new_leaders),_range(ch.new_challengers)))
        slate.append(r'\addlinespace')
    _native(out/'design_sensitivity.tex',[
        row('Design','Targets','$N$','Outcome counts','Finite pairs',r'Paired $\Delta$')], 'llrrrr',designs[:-1])
    _native(out/'slate_sensitivity.tex',[
        row('$k$','$N$','Both','Mean only','Median only','Neither','Net','New leaders','New challengers')],
        'rrrrrrrrr',slate[:-1])
    _write_json(out/'hf_omission_readouts.json',per_deletion)


def _hf_units(root,out,checks):
    grid = _read(root/'task_unit_grid.csv')
    cohort = _read(root/'task_unit_cohort.csv')
    overview = read_json(root/'audit_overview.json')
    require(len(grid)==checks['task_unit']['summary_rows'] and checks['archive']['verified']==overview['verified_count']
            and sum(overview['statuses'].values())==overview['selected'], 'Unvalidated HF archive dimensions.')
    vgroup = _cases(root/'task_unit_cases.parquet')
    body = []
    for board,label in (('matched_six_families','Six families'),('matched_BBH_children','BBH replaced by its children')):
        domain = one(cohort,board=board)
        d = int(domain.d)
        require(domain.eligible==overview['verified_count'], 'HF comparison rosters differ in size.')
        body.append(_group(4,f'{label}, $d={d}$, original $N={domain.n_base}$, refreshed $N={domain.n_pair}$'))
        sub = grid.query('board == @board and mode == "actual" and cap == @CAP and budget_avg_pp == @BP')
        for k in marked_breadths(d):
            fixed, refreshed = (one(sub,k=k,cohort=scope) for scope in ('fixed','all'))
            require(fixed.n==domain.n_base and refreshed.n==domain.n_pair, 'HF task-unit denominator mismatch.')
            for v in (fixed,refreshed):
                _check_variant(vgroup,v)
            body.append(row(k,f'{k/d:.1%}'.replace('%',r'\%'),
                            _count_str(fixed[list(COLS)]),_count_str(refreshed[list(COLS)])))
        body.append(r'\addlinespace')
    # Identity rather than equal size: check the actual paired IDs on each board.
    a,b = [vgroup.get_group((board,'hf_task_unit','',d,EPS,'absolute','actual',CAP,d))
           for board,d in zip(cohort.board,cohort.d,strict=True)]
    require(set(a.id)==set(b.id) and set(a.loc[a.fixed,'id'])==set(b.loc[b.fixed,'id']),
            'Original matched-entry roster or fixed challenger IDs changed.')
    _native(out/'hf_task_units.tex',[
        row('$k$', 'Tasks editable', 'Original paired targets', 'Refreshed paired targets')], 'rrrr',body[:-1])


def _item_resolution(root,primary,out,checks):
    grid = _read(root/'item_grid.csv')
    verify = read_json(root/'item_overview.json')
    pcs = read_json(primary/'helm/cohort.json')
    require(verify['n_runs']==pcs['n_eligible']*pcs['n_tasks'] and verify['rejected_or_unmatched']==0
            and len(grid)==checks['summary_rows'], 'Item audit does not match the primary roster or checked size.')
    d = pcs['n_tasks']
    base = pd.read_csv(primary/'helm/paired_grid.csv',float_precision='round_trip')
    base = base.query('mode == "actual" and cap == @CAP and comparison == "median"')
    grid = grid.query('cap == @CAP')
    cases = pd.read_parquet(root/'item_cases.parquet',filters=[('cap','==',CAP)])
    cont = ['cont_'+x for x in FOUR]
    cert = ['cert_'+x for x in FOUR]
    body = []
    for scope in ('all','near'):
        n = pcs['n_paired_median' if scope=='all' else 'n_near_paired_median']
        body.append(_group(6,f'{"All challengers" if scope=="all" else "Near leaders"}, $N={n}$'))
        take = cases.paired & (cases.near if scope=='near' else True)
        for k,bp in [*((k,BP) for k in marked_breadths(d)), (d,np.inf)]:
            v = one(grid,cohort=scope,k=k,budget_avg_pp=bp)
            r = one(base,cohort=scope,k=k,budget_avg_pp=bp)
            x = cases.loc[take & (cases.k==k) & (cases.budget_avg_pp==bp)]
            require(len(x)==v.n==r.n==n and x.id.is_unique and np.array_equal(v[cont],r[list(COLS)]),
                    'Continuous comparator differs from primary grid or verified pairs.')
            both = outcome_counts(outcome_codes(x.original_mean,x.original_median))
            m,h = x.discrete_mean,x.discrete_median
            ambiguous = (m=='ambiguous') | (h=='ambiguous')
            keep = ~ambiguous
            ints = outcome_counts(outcome_codes(m[keep]=='success',h[keep]=='success'))
            require(np.array_equal(v[cont],both) and np.array_equal(v[cert],ints)
                    and v.ambiguous==ambiguous.sum() and v.exact_median_reach==x.median_exact_success.sum()
                    and (np.isfinite(bp) or not v.ambiguous), 'Item-level bracket or exact median count mismatch.')
            body.append(row(k, r'$\infty$' if np.isinf(bp) else f'{bp:g}',_count_str(both),_count_str(ints),
                            int(v.ambiguous),int(v.exact_median_reach)))
        body.append(r'\addlinespace')
    _native(out/'helm_item_resolution.tex',[
        row('$k$', 'Budget', 'Continuous', 'Integer certified', 'Ambiguous', 'Exact median reach')],
        'rrrrrr',body[:-1])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--results',type=Path,default=Path('analysis/results'))
    cli.add_argument('--out',type=Path,default=Path('displays/generated'))
    a = cli.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    r = a.results
    checks = read_json(r/'verification_secondary.json')
    _alternates(r/'sensitivity',r/'census',a.out,checks['variant'])
    _hf_units(r/'hf_archive',a.out,checks)
    _item_resolution(r/'helm_item',r/'census',a.out,checks['item_resolution'])
    dependencies = ('verification_secondary.json', 'sensitivity/variant_grid.csv',
                    'sensitivity/variant_cohort.csv', 'sensitivity/variant_cases.parquet',
                    'hf_archive/audit_overview.json', 'hf_archive/task_unit_grid.csv',
                    'hf_archive/task_unit_cohort.csv', 'hf_archive/task_unit_cases.parquet',
                    'helm_item/item_overview.json', 'helm_item/item_grid.csv', 'helm_item/item_cases.parquet',
                    'census/helm/cohort.json', 'census/hf/cohort.json', 'census/helm/paired_grid.csv',
                    'census/hf/paired_grid.csv')
    _write_json(a.out/'secondary_source_hashes.json',{p:sha256((r/p).read_bytes()).hexdigest() for p in dependencies})
    print('Verified and wrote four alternate-design display tables to',a.out)


if __name__=='__main__':
    main()
