"""Replay checks for the delivered evidence. Requires checked ChaosNLI inputs only for C4."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from . import chaos,factorial,matched,matched_readout,radial
from .common import rank,cutoff


def verify_basic():
    assert rank(8,90)==9 and rank(9,90)==9
    assert cutoff(np.empty(0),90)==(np.inf,True)
    assert cutoff(np.zeros(9),90)==(0.,False)
    assert len(chaos.GRID)==5151 and all(chaos.grid_index(a)==i for i,a in enumerate(chaos.GRID))
    assert np.allclose(factorial.density_const(np.ones(5)),0.)
    a=np.array([3.,4.,2.]); target=.81
    toy=matched.volume_2d_exact(a,target)
    # Independent uniform grid integration of an exactly feasible volume comparison.
    y=np.random.default_rng(387).dirichlet(np.ones(3),size=200000)
    s=-factorial.log_density(np.log(y),a)
    assert abs(np.mean(s<=target)-toy)<.006
    for u,d in [(.55,0.),(.60,.025),(.44,.10),(.53,.20),(.87,.20),(1.,.40)]:
        assert abs(radial.shifted_mass(u,d)-radial.shifted_mass(u,d,angle=True))<1e-9


def verify_factorial(root, weighted=False):
    conf=json.loads(factorial.CONFIG.read_text()); counts=json.loads((factorial.CONFIG.parent/'final_counts.json').read_text())
    suite='weighted_factorial' if weighted else 'factorial'
    if weighted: conf.update(content_mode='weighted',content_n=32768)
    cases=0; denominators={}
    for cell in conf['cells']:
        c=cell['id']; f=pd.read_parquet(root/suite/f'cell-{c:02d}.parquet')
        n=counts[str(c)]['final_reps']; assert f.rep.nunique()==n
        assert f.n.unique().tolist()==[cell['n']]
        denominators[c]=(cell['n'],n)
        reps=[0,n-1]
        if c in (2,6,10,14):
            m=f[(f.level==90)&(f.policy=='group')&(f.score=='tv')&(f.context==2)&f.rank_fallback]
            if len(m): reps.append(int(m.rep.iloc[0]))
        for rep in sorted(set(reps)):
            r=conf,cell,rep,1
            fit,_,(jc,_,sc),test,ref=factorial.prepare(r)
            scores=[fit.transform(y,h) for h,y in enumerate(test)]
            ref_scores=[fit.transform(y,h) for h,(y,w) in enumerate(ref)]
            for row in f.loc[f.rep==rep].itertuples():
                s=factorial.SCORES.index(row.score); h=row.context
                j=np.ones(len(jc),bool) if row.policy=='pooled' else jc//2==h//2
                q,fb=cutoff(sc[j,s],row.level)
                assert fb==row.rank_fallback and (fb or row.threshold==q)
                assert np.count_nonzero(scores[h][:,s]<=q)==row.context_hits
                member=ref_scores[h][:,s]<=q
                assert np.count_nonzero(member)==row.ref_hits
                mu=1. if fb or row.score_saturated else np.mean(member*ref[h][1])
                assert abs(mu-row.volume)<2e-12
                cases+=len(member)+len(scores[h])
    products=('weighted_factorial_summary/sensitivity.jsonl',) if weighted else tuple(
        f'finite_summary/{name}.jsonl' for name in ('means','paired','fit_diagnostics'))
    for product in products:
        ids=set()
        with (root/product).open() as entries:
            for line in entries:
                row=json.loads(line); ids.add(row['id'])
                assert 'n' not in row and (row['n_cal'],row['n_reps'])==denominators[row['id']]
        assert ids==denominators.keys(), product
    print(f'{suite}: {cases:,} per-case memberships/contributions replayed (36 replicate IDs) and all summary denominators verified.')


def verify_matched(root):
    allx=[]
    for f in root.glob('matched/d*.json'):
        text=f.read_text(); a=json.loads(text); allx.extend(a['contrasts'])
        assert matched_readout.annotate(a)==json.loads(text), f'Unlabelled matched readout: {f}'
        assert a['certification_seed'][-1]==matched.CERTIFICATION_STREAM
        assert a['n_validation']==matched.N_VALID and a['n_match']==matched.N_MATCH
        assert all(r['status']=='validated' for r in a['matches'])
        for r in a['matches']:
            ci=np.array(r['requirement_coverage_ci'])[r['indices'],1]
            assert np.max(np.abs(ci-a['split_target']))<=a['band']
            if 'crosscheck_discrepancy' in r:
                assert abs(r['crosscheck_discrepancy'])<=r['volume'][1]
        probes=[json.loads(line) for line in (f.parent/(f.stem+'-blocks.jsonl')).open()]
        assert len(probes)==a['blocks']*len(a['matches'])*2
    assert len(allx)==64
    assert not any(r['reversal'] for r in allx)
    assert sum(r['within_material_band_plugin'] for r in allx)==34
    assert sum(r['within_material_band_conservative'] for r in allx)==33
    assert all(not r['within_material_band_conservative'] or r['within_material_band_plugin'] for r in allx)
    print('Matched: all fixed-fit obligation checks, paired signs, dual materiality gates and 2D cross-checks verified.')


def verify_radial(root):
    p=[json.loads(line) for line in (root/'radial/population.jsonl').open()]
    r={(a['design'],a['delta'],a['score'],a['obligation']):a for a in p if not a['check']}
    for d in radial.SHIFTS:
        for ob in ('marginal','group'):
            a=r['hetero',d,'shifted_raw',ob]; b=r['hetero',d,'true_content',ob]
            diff=a['volume']-b['volume']
            assert abs(a['coverage']-.90)<1e-10
            if ob=='group': assert np.max(np.abs(np.array(a['group_coverage'])-.90))<1e-10
            if ob=='marginal': assert (diff<0) if d<.20 else (diff>0)
            else: assert (diff>0) if d>0 else (diff==0)
    norm=r['nested',.1,'shifted_normalized','group']; oracle=r['nested',.1,'true_pooled','group']
    assert abs(sum(norm[k] for k in ('group_price','within_group_price','shape_price'))-(norm['volume']-oracle['volume']))<1e-12
    for d in radial.SHIFTS:
        assert abs(r['equal',d,'shifted_raw','group']['group_price'])<1e-12
    print('Radial: angle/closed form, both obligations, and three-cost identity verified.')


def verify_chaos(root,path):
    chaos.check_files(path,False); data,_=chaos.load_cases(path)
    checked=0
    for name in data:
        ids,_,_,y=data[name]; index=dict(zip(ids,y))
        for s in range(10):
            sid=f'{name}-{s:02d}'; meta=json.loads((root/'chaos'/f'{sid}.json').read_text());
            cal=pd.read_json(root/'chaos'/f'{sid}-calibration.jsonl',lines=True)
            f=pd.read_parquet(root/'chaos'/f'{sid}.parquet');
            a,b,c=[set(meta[f'{k}_uids']) for k in ('train','cal','test')]
            assert not (a&b or b&c or a&c) and a|b|c==set(ids)
            assert b==set(cal.uid) and c==set(f.uid)
            qt={}
            for g in (0,1):
                for pol in chaos.POLICIES:
                    xx=np.asarray(cal[cal.group==g if pol=='group' else np.ones(len(cal),bool)].scores.tolist())
                    for level in chaos.LEVELS:
                        q,fallback=cutoff(xx,level)
                        for j in range(len(chaos.SCORES)):
                            qt[g,pol,level,j]=(np.inf if fallback else q[j],fallback)
            # Exact PMF normalization, lattice indexing and group-specific cutoff checks.
            for _,rows in f.groupby('uid'):
                row=rows.iloc[0]; g=row.group
                grid,_=chaos.lattice_scores(row.point,row.concentration,meta['train_tv_scale'][g]);
                for a in rows.itertuples():
                    j=chaos.SCORES.index(a.score)
                    sx=grid[j,chaos.grid_index(index[a.uid])]
                    q,fallback=qt[g,a.policy,a.level,j]
                    # DataFrame JSON float parsing may move a score by an ulp; persisted q controls inversion.
                    assert fallback==a.rank_fallback and (fallback or abs(q-a.threshold)<=3e-14)
                    q=np.inf if fallback else a.threshold
                    assert (sx<=q)==a.hit and (sx<q)==a.hit_if_strict
                    assert np.count_nonzero(grid[j]<=q)==a.grid_count
                    checked+=1
    print(f'ChaosNLI: independently recovered {checked:,} lattice hit and occupancy records from derived fits and pinned counts.')


def main():
    p=argparse.ArgumentParser(); p.add_argument('--results',type=Path,required=True); p.add_argument('--data',type=Path)
    p.add_argument('--weighted',action='store_true',help='also replay tilted-content case outputs'); a=p.parse_args()
    verify_basic(); verify_radial(a.results); verify_matched(a.results); verify_factorial(a.results)
    if a.weighted: verify_factorial(a.results,weighted=True)
    if a.data: verify_chaos(a.results,a.data)


if __name__=='__main__': main()
