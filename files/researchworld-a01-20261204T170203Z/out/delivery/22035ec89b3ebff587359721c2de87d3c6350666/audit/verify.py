"""Check delivered census and every published witness against audit invariants."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .sources import ROOT, load
from scipy.stats import kendalltau
from .test_solvers import independent_score
from .run import REPS, HELM_SUBJECTS


def verify(out):
    p = pd.read_parquet(out/'cases.parquet')
    q = pd.read_parquet(out/'perturb.parquet')
    keys = ['board','scenario','margin','family','cap','target','rule']
    assert not p.duplicated(keys).any()
    assert not q.duplicated(['board','scenario','replicate','cap','target','rule']).any()
    eps = 2e-8
    ok = np.isfinite(p.cost)
    assert np.array_equal(ok, p.min_cap <= p.cap+eps)
    assert np.array_equal(ok, p.end >= p.best_rival+p.margin-eps)
    assert np.array_equal(ok, np.isfinite(p.equal_cost))
    assert np.array_equal(ok, np.isfinite(p.min_tasks))
    a = p[ok]
    assert (a.cost >= -eps).all() and (a.cost <= a.equal_cost+eps).all()
    assert (a.min_tasks >= 0).all() and (a.min_tasks <= a.tasks).all()
    assert (a.min_tasks % 1 == 0).all()
    a_abs = a[a.family.eq('absolute')]
    assert (a_abs.cost*a_abs.tasks <= a_abs.min_tasks*a_abs.cap+eps).all()
    m = a[a.rule.eq('mean')]
    np.testing.assert_allclose(m.cost, m.hurdle, rtol=0, atol=eps)
    assert np.array_equal(np.isfinite(q.cost), q.min_cap <= q.cap+eps)
    menus = [json.loads(l) for l in (out/'task_menus.jsonl').read_text().splitlines()]
    assert len(menus) == 2*REPS+6
    sizes = {'helm_boot':57,'helm_sub':HELM_SUBJECTS,'open_drop':5}
    for s in menus:
        assert len(s['tasks']) == sizes[s['scenario']]
        if s['scenario'] != 'helm_boot':
            assert len(set(s['tasks'])) == len(s['tasks'])
    assert len({tuple(s['tasks']) for s in menus if s['scenario']=='open_drop'}) == 6
    original = p[p.scenario.eq('primary')].set_index(['board','target','rule','cap'])
    n = 0
    for line in (out/'witnesses.jsonl').read_text().splitlines():
        s = json.loads(line)
        before, upper, after = (np.array(s[k], dtype=float) for k in ['before','upper','after'])
        row = original.loc[(s['board'],s['target'],s['rule'],s['cap'])]
        assert row.rival == s['rival']
        np.testing.assert_allclose(independent_score(before,s['rule']),row.before,atol=eps,rtol=0)
        np.testing.assert_allclose(independent_score(upper,s['rule']),row.end,atol=eps,rtol=0)
        if row.cost == np.inf:
            assert np.isnan(after).all()
        else:
            assert np.all(after >= before-eps) and np.all(after <= upper+eps)
            assert independent_score(after,s['rule']) >= s['threshold']-eps
            assert abs(np.mean(after-before)-row.cost) < eps
            assert (after-before>eps).sum() >= row.min_tasks
        n += 1
    print(f'Verified {len(p):,} census rows, {len(q):,} menu rows and {n:,} primary frontier witnesses.')
    if (out/'metric_panel_order.json').is_file():
        d = json.loads((out/'metric_panel_order.json').read_text())
        n = p[p.scenario.eq('primary') & p.board.eq('open')].target.nunique()
        assert d['entries'] == n
        for v in d['tasks'].values():
            assert 0 <= v['discordant'] <= v['strict_both'] <= v['pairs'] == n*(n-1)//2
            assert max(v['tied_raw'], v['tied_display']) <= v['pairs']-v['strict_both']
            assert v['pairs']-v['strict_both'] <= v['tied_raw']+v['tied_display']
        e = d['example']
        assert e['raw'][0] < e['raw'][1] and e['displayed'][0] > e['displayed'][1]
        print('Verified metric-panel ordering archive invariants and BBH witness direction.')
    if (out/'scale_alignment.parquet').is_file():
        a = pd.read_parquet(out/'scale_alignment.parquet')
        assert not a.duplicated(['displayed_cap','target','rule','scale']).any()
        assert np.array_equal(a.reach, a.min_cap <= a.cap)
        bounds = p[p.board.isin(('open','open_raw')) & p.common & p.scenario.isin(('primary','input')) & p.cap.eq(10)]
        names = {'open':'displayed','open_raw':'raw'}
        joined = a.merge(bounds.assign(scale=bounds.board.map(names))[['target','rule','scale','min_cap']],
                         how='left',on=['target','rule','scale'],suffixes=('','_census'),validate='many_to_one')
        np.testing.assert_array_equal(joined.min_cap, joined.min_cap_census)
        for _, group in a.groupby('displayed_cap'):
            m = group[group.rule.eq('mean')].pivot(index='target',columns='scale',values='reach')
            assert m.raw.sum() >= m.displayed.sum()
            same = group[group.rule.eq('mean') & group.scale.eq('raw')].set_index('target')
            assert (same.min_cap < same.cap).sum() < m.displayed.sum() or m.displayed.sum() == 0
            np.testing.assert_array_equal(same.loc[m.index].shared_mean_reach,m.raw & m.displayed)
        print(f'Verified {len(a):,} calibrated Open-scale reachability rows.')


def independent_order_check(out):
    """Recover discordant counts via Kendall tau-b and independently counted ties."""
    _, d, r = load()
    p = json.loads((out/'metric_panel_order.json').read_text())
    def ties(x):
        counts = np.unique(x,axis=0,return_counts=True)[1]
        return int(sum(counts*(counts-1)//2))
    total = len(d.ids)*(len(d.ids)-1)//2
    for j,task in enumerate(d.tasks):
        x,y = d.x[:,j],r.x[:,j]
        tx,ty = ties(x),ties(y)
        both = total - tx - ty + ties(np.column_stack((x,y)))
        tau = kendalltau(x,y,variant='b').statistic
        discordant = (both - tau*np.sqrt(float(total-tx)*(total-ty)))/2
        v = p['tasks'][task]
        assert (tx,ty,both) == (v['tied_display'],v['tied_raw'],v['strict_both'])
        assert abs(discordant-v['discordant']) < 1e-6
    bbh = d.tasks.index('BBH')
    idx = [int(np.flatnonzero(d.ids==i).item()) for i in p['example']['entries']]
    np.testing.assert_array_equal(d.x[idx,bbh],p['example']['displayed'])
    np.testing.assert_array_equal(r.x[idx,bbh],p['example']['raw'])
    print('Independent Kendall/tie recount matches all six panel discordance counts and BBH source scores.')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--results',type=Path,default=ROOT/'results')
    ap.add_argument('--source-order',action='store_true',help='also recount panel disagreements independently from cached inputs')
    args = ap.parse_args()
    verify(args.results)
    if args.source_order:
        independent_order_check(args.results)
