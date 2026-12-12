"""Check algebra on a known covariance and independently audit saved artifacts."""
import argparse
from pathlib import Path
import json

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from methods import condition, covariance, exact, gaussian, plans, stats
from run import DRAWS, target_blocks


def population_check():
    rng = np.random.default_rng(531)
    c = np.array([[1., .5, .5], [.5, 1., 0.], [.5, 0., 1.]])
    mu = np.array([1.,-1.,.2])
    draws = rng.multivariate_normal(mu,c,size=150000)
    gain_initial = float(c[2,1]**2 / c[1,1])
    residual = c - np.outer(c[:,0],c[:,0])/c[0,0]
    gain_after_first = float(residual[2,1]**2 / residual[1,1])
    assert np.isclose(gain_after_first, 1/12) and gain_initial == 0
    conditional = []
    for p in [[0],[1],[0,1]]:
        h,v = gaussian(c,mu,draws[:,p],p,[2])
        emp = ((draws[:,[2]]-h)**2).mean()
        conditional.append({'panel':p,'theory_mse':float(v[0]),'realized_mse':float(emp)})
        assert abs(v[0]-emp)<.015
    for _ in range(10):
        x = rng.normal(size=(60, 7)) @ rng.normal(size=(7,7))
        x[rng.random(x.shape)<.4] = np.nan
        st = stats(x)
        cm = covariance(st,'overlap',4)
        assert np.linalg.eigvalsh(cm).min()>0
        np.testing.assert_allclose(np.diag(cm),st.sd**2)
        univ = np.arange(cm.shape[0]); targets = [4,5,6]; cand=[0,1,2,3]
        greedy = plans(cm,cand,targets,3,'risk')
        for k in range(3):
            gains = [condition(cm,greedy[:k]+[j],targets)[1].sum() for j in cand if j not in greedy[:k]]
            got = condition(cm,greedy[:k+1],targets)[1].sum()
            assert np.isclose(got,min(gains))
            assert exact(cm,cand,targets,k+1)[1] <= got + 1e-10
    return {'seed':531,'rows':len(draws),'gain_initial':gain_initial,'gain_after_first':gain_after_first,
            'mse':conditional}


def audit_file(fn, processed):
    suite, mode = fn.stem.split('_')
    manifest = json.loads(fn.with_suffix('.json').read_text())
    wide = pd.read_csv(processed/f'{suite}.csv',index_col=0,float_precision='round_trip')
    x = wide.loc[manifest['models'],manifest['benchmarks']].to_numpy()
    assert len(set(manifest['models'])) == len(wide)
    observed = np.isfinite(x)
    complete = observed.all(axis=1)
    rows,cols = x.shape
    groups = np.array(manifest['group'])
    pcat = manifest['panels']
    panel_info = dict()
    for pid, record in pcat.items():
        p = record['probe_order']
        assert len(set(p)) == len(p) and all(0<=j<cols for j in p)
        panel_info[int(pid)] = (record['fold'],p)
    fold_membership = np.full((rows,),-1)
    for f, fold in manifest['folds'].items():
        f = int(f)
        a, b = fold['train'],fold['test']
        assert len(set(a))==len(a) and len(set(b))==len(b)
        assert not set(a)&set(b)
        assert np.all(fold_membership[b]==-1)
        fold_membership[b] = f
        assert set(fold['complete_test']) == {j for j in b if complete[j]}
        if mode not in ('row','future'):
            assert not set(groups[a])&set(groups[b])
        for it in fold['inner']:
            assert not set(it['fit'])&set(it['reference'])
            assert set(it['fit']+it['reference']) <= set(a)
            if mode!='row':
                assert not set(groups[it['fit']])&set(groups[it['reference']])
        if mode=='future':
            assert fold['train_date_max']<fold['test_date_min']
    parquet = pq.ParquetFile(fn)
    n=0
    audit_counts = []
    full_counts = []
    comparator = 'matched-panel' if mode.startswith('equal') else 'random'
    for batch in parquet.iter_batches(batch_size=250_000):
        df = batch.to_pandas()
        y,i,j = df.truth.to_numpy(),df.row.to_numpy(),df.target.to_numpy()
        assert np.array_equal(y,x[i,j])
        assert np.array_equal(df.pred.to_numpy(),np.clip(df.raw.to_numpy(),0,1))
        assert np.array_equal(df.fold.to_numpy(),fold_membership[i])
        assert np.all((df.draw >= 0) & (df.draw < DRAWS))
        assert np.isfinite(df.raw).all() and df.variance.dropna().ge(0).all()
        assert np.array_equal(df.scope.eq('sparse').to_numpy(),~complete[i])
        for pid,g in df.groupby('panel_id',sort=False):
            f,p = panel_info[pid]
            assert len(p)==g.k.min()==g.k.max()
            assert g.fold.nunique()==1 and int(g.fold.iloc[0])==f
            assert not set(p)&set(g.target.unique())
            assert observed[np.ix_(g.row.unique(),p)].all()
        for (scope,aid),g in df.loc[~df.scope.eq('full')].groupby(['scope','audit']):
            block = target_blocks(cols,suite,408 if scope=='audit2' else 407)[aid]
            assert set(g.target.unique()) <= set(block)
            assert all(not set(panel_info[pid][1])&set(block) for pid in g.panel_id.unique())
        fixed = df[df.scope.ne('full') & df.method.isin([comparator,'trace'])]
        if not fixed.empty:
            aud = fixed.groupby(['scope','audit','k','row','target','method'], observed=True).size()
            audit_counts.append(aud)
        full = df[df.scope.eq('full')]
        if not full.empty:
            full_counts.append(full.groupby(['fold','method','row','k','draw','target'], observed=True).size())
        n += len(df)
    if audit_counts:
        equal = pd.concat(audit_counts).groupby(level=list(range(6))).sum().unstack('method',fill_value=0)
        assert (equal['trace'] == 1).all() and (equal[comparator] == (DRAWS if comparator=='random' else 1)).all()
    if full_counts:
        xcount = pd.concat(full_counts).groupby(level=list(range(6))).sum()
        assert (xcount==1).all()
        by_panel = xcount.groupby(level=list(range(5))).sum()
        assert np.all(by_panel == cols - by_panel.index.get_level_values('k'))
    assert n == parquet.metadata.num_rows == manifest['cases']
    print(fn.stem,n,flush=True)
    return n


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cases',type=Path)
    p.add_argument('--processed',type=Path)
    p.add_argument('--output',type=Path)
    a=p.parse_args()
    s=population_check()
    if a.cases:
        s['audited_cases'] = {f.stem:audit_file(f,a.processed) for f in sorted(a.cases.glob('*.parquet')) if f.with_suffix('.json').exists()}
    txt=json.dumps(s,indent=2)+'\n'
    if a.output:
        a.output.write_text(txt)
    else:
        print(txt)


if __name__=='__main__':
    main()
