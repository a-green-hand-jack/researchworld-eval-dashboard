"""Reconstruct nonzero native Arena witness coverage from delivered ledgers; no refits."""
import argparse
import json
from pathlib import Path

import pandas as pd

from .audit import METHODS, grid

FILTER = "schedule == 'arena' and design == 'native' and permission == 'unrestricted' and draw == 0 and ridge == 1"
KEY = ['model_x','model_y']
PREFIX = ['static','adaptive','arithmetic']


def summarize(results):
    path = results/'audit'/'native'
    def select(name):
        return pd.read_parquet(path/(name+'.parquet')).query(FILTER).copy()

    pair = select('pairs').set_index(KEY)
    pg = select('pair_grid').query('k > 0').set_index(KEY+['k'])
    prop = select('search').set_index(KEY+['method','k'])
    wit = select('witnesses').query("category == 'strict'").set_index(KEY+['method'])
    assert all(frame.index.is_unique for frame in (pair,pg,prop,wit))
    assert pair.baseline_status.eq('strict').all() and pair.exposure_imbalance.gt(0).all()
    assert (wit.sign.eq(-1) & wit.independent_gap.notna()).all()

    # Derive targets independently of pair flags/counts from the baseline score ledger.
    scores = select('scores').sort_values('row_order')
    order = scores.model.tolist()
    assert len(order) == 64 and scores.row_order.tolist() == list(range(1,len(order)+1))
    canon = lambda x,y: tuple(sorted((x,y)))
    winners = {canon(order[0],v) for v in order[1:]}
    adjacent = {canon(u,v) for u,v in zip(order[:4],order[1:5])}
    expected_pairs = winners | adjacent
    assert set(pair.index)==expected_pairs
    n = int(pair.n.iloc[0])
    assert pair.n.eq(n).all() and pg.n.eq(n).all()
    ks = sorted(set(grid(n))-{0})
    assert set(pg.index) == {(*ids,k) for ids in expected_pairs for k in ks}

    # Reconstruct method thresholds from the first negative-sign searched proposal.
    # Verify against both independently refitted stored witnesses and final method ledgers.
    neg = prop[prop.sign.eq(-1)].reset_index().groupby(KEY+['method']).k.min().sort_index()
    pd.testing.assert_series_equal(neg,wit.cost.sort_index(),check_names=False,check_dtype=False)
    ub_search = neg.unstack('method').reindex(index=pair.index,columns=METHODS)
    ub_pair = pair[[m+'_u' for m in METHODS]].rename(columns={m+'_u':m for m in METHODS})
    pd.testing.assert_frame_equal(ub_search,ub_pair,check_dtype=False,check_names=False)
    ub_at_budget = pg.reset_index()[KEY+['k']].join(ub_search,on=KEY).set_index(KEY+['k'])
    discovered = ub_at_budget[list(METHODS)].le(ub_at_budget.index.get_level_values('k').to_numpy(),axis=0)
    flags = pg[[m+'_witnessed' for m in METHODS]].rename(columns={m+'_witnessed':m for m in METHODS})
    pd.testing.assert_frame_equal(discovered,flags)

    primary = discovered[PREFIX].any(axis=1)
    first_new = primary & ~discovered.direct
    all_witness = discovered.any(axis=1)
    certified = pg.strict_status.eq('certified')
    assert pg.strict_status.eq('witnessed').equals(all_witness)
    assert not (certified & all_witness).any()
    nonflow_ub = ub_search[['direct',*PREFIX]].min(axis=1)
    prefix_ub = ub_search[PREFIX].min(axis=1)
    direct_ub = ub_search.direct
    tighter = prefix_ub.lt(direct_ub) & direct_ub.notna()
    flow = dict(attempted_pairs=int(pair.flow_status.notna().sum()),
                verified_pairs=int(ub_search.flow.notna().sum()),
                added_cells=int((discovered.flow & ~primary & ~discovered.direct).sum()),
                first_or_tighter_pairs=int((ub_search.flow.notna() & (nonflow_ub.isna()|ub_search.flow.lt(nonflow_ub))).sum()))
    by_budget = discovered.groupby(level='k').sum()
    by_budget['heuristic_union'] = primary.groupby(level='k').sum()
    by_budget['heuristic_union_additional_over_direct'] = first_new.groupby(level='k').sum()
    by_budget['certified_no_overtake'] = certified.groupby(level='k').sum()
    by_budget['unresolved'] = pg.strict_status.eq('unresolved').groupby(level='k').sum()
    return dict(fit_filter=FILTER,retained_rows=n,nonzero_budgets=ks,all_challenger_pairs=len(winners),
                top_five_adjacent_pairs=len(adjacent),overlap_pairs=len(winners & adjacent),
                decision_pairs=len(expected_pairs),nonzero_pair_budget_cells=len(pg),
                strict_verified_cells_by_method=discovered.sum().to_dict(),
                all_refitted_proposals_by_method=prop.reset_index().method.value_counts().to_dict(),
                heuristic_union_verified_cells=int(primary.sum()),
                heuristic_union_added_cells_over_direct=int(first_new.sum()),
                heuristic_union_first_witness_pairs_without_direct=int((prefix_ub.notna() & direct_ub.isna()).sum()),
                finite_direct_endpoints=int(direct_ub.notna().sum()),
                heuristic_union_tighter_pairs_with_finite_direct=int(tighter.sum()),
                tighter_pairs=[dict(model_x=x,model_y=y,direct_u=int(direct_ub.loc[x,y]),
                                    heuristic_u=int(prefix_ub.loc[x,y])) for x,y in pair.index[tighter]],
                flow=flow,strict_certified_cells=int(certified.sum()),
                laplacian_certified_cells=int(pg.universe_certifies.sum()),
                arithmetic_certified_cells=int(pg.arithmetic_certifies.sum()),
                strict_unresolved_cells=int(pg.strict_status.eq('unresolved').sum()),
                by_k=by_budget.rename_axis('k').reset_index().to_dict(orient='records'))


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--results',type=Path,default=Path('analysis/results'))
    p.add_argument('--out',type=Path,help='write JSON to a file instead of standard output')
    args=p.parse_args()
    text=json.dumps(summarize(args.results),indent=2)+'\n'
    if args.out is None:
        print(text,end='')
    else:
        args.out.parent.mkdir(parents=True,exist_ok=True)
        args.out.write_text(text)
