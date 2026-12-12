#!/usr/bin/env python3
"""Independent case-key and attribution audit for the finite-budget SHAP release.

Usage: reconcile.py PAPER_SOURCE_ROOT EMPTY_AUDIT_OUTPUT_DIR
Requires numpy, pandas, scipy and pyarrow; does not import author code.
"""
import hashlib
import io
import itertools
import json
import math
from pathlib import Path
import sys
import tarfile

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.stats import beta

src = Path(sys.argv[1]) / 'experiments/results'
out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
lock = json.loads((src/'lock.json').read_text())
identity = lock['identity']
summ = json.loads((src/'summary.json').read_text())
keys = ['dataset','model','case','record_id','method','cap','repeat']
fit_cells = {'GC': ['LR','GBT'], 'ACS': ['LR','GBT','MLP'], 'PD': ['LR','GBT','MLP']}
case_ns = {'GC':200, 'ACS':400, 'PD':154}
# Independent transcription of candidate Table 4's integer numerators.
rendered_anchor = {('GC','LR'):200, ('GC','GBT'):179, ('ACS','LR'):400, ('ACS','GBT'):389,
                   ('ACS','MLP'):315, ('PD','LR'):154, ('PD','GBT'):146, ('PD','MLP'):126}

# Open the frozen-plan roster, with an independent set check on measured IDs below.
roster = {}
for t in identity['tasks']:
    cell = t['dataset'], t['model']
    cases = [(c['group_id'],c['record_id']) for c in t['cases']]
    assert len(set(cases))==len(cases)
    roster.setdefault(cell, []).extend(cases)
assert set(roster)=={(d,m) for d, models in fit_cells.items() for m in models}
assert all(len(set(ids))==len(ids)==case_ns[d] for (d,m),ids in roster.items())

# Independently close the intended terminal universe, not merely counts from the export.
expected = set()
for (d,m), ids in roster.items():
    arms = [(a,b,s) for a,b,s in itertools.product(['KERNEL','LEV','PERM'],[64,128,512],range(16))]
    if (d,m)==('GC','GBT'):
        arms += [('K10',128,s) for s in range(16)]
    arms += [('EXACT',0,-1)]
    if d!='GC' and m=='GBT': arms.append(('TREE_NATIVE',0,-1))
    expected.update((d,m,g,r,a,b,s) for (g,r),(a,b,s) in itertools.product(ids,arms))
assert len(expected)==302744
records = []
cols = keys+['rng','status','oracle','phi','score','base','charged','unique','saturated','model_rows','cpu_s','wall_s','reference_max_diff']
with tarfile.open(src/'raw-run.tar.gz','r:gz') as tar:
    for member in tar:
        if member.name.startswith('shards/') and member.name.endswith('/trials.parquet'):
            shard = pq.ParquetFile(io.BytesIO(tar.extractfile(member).read()))
            records.append(shard.read(columns=cols).to_pandas())
raw = pd.concat(records,ignore_index=True)
observed = set(raw[keys].itertuples(index=False,name=None))
assert observed==expected and len(raw)==len(expected)
assert raw.loc[raw.cap.gt(0),'rng'].is_unique
assert raw.loc[raw.cap.gt(0),'status'].eq('ok').all()
assert raw.loc[raw.method.eq('EXACT'),'status'].eq('ok').all()
failed = raw[raw.status.ne('ok')]
assert failed[['dataset','model','method']].values.tolist()==[['PD','GBT','TREE_NATIVE']]
print('Terminal rows match exact design-key set:',len(raw), 'failures:',failed[keys].to_dict('records'))

scored = pd.read_parquet(src/'trials_scored.parquet',columns=keys+['joint','signed','vector','inside','rho'])
parts = []
no_data_sensitive = 0
for (d,m), f in raw.groupby(['dataset','model']):
    exp = f[f.method.eq('EXACT')].set_index('case')
    assert exp.index.is_unique
    g = f[f.cap.gt(0)].copy()
    r = exp.loc[g.case]
    h = np.stack(g.phi); truth = np.stack(r.phi)
    assert h.shape==truth.shape and np.isfinite(h).all() and np.isfinite(truth).all()
    assert np.max(np.abs(h.sum(1)-(g.score-g.base))) <= 1e-7
    assert np.max(np.abs(g.base.to_numpy()-r.base.to_numpy())) <= 1e-7
    assert ((g['unique']>=1)&(g['unique']<=g.charged)&(g.charged<=g.cap)).all()
    def ordered(v):
        return np.argsort(-np.abs(v),axis=1,kind='stable')
    def signatures(v):
        j=ordered(v)[:,:3]; val=np.take_along_axis(v,j,axis=1)
        # Unique code per sign+index, then sort to ignore order within top 3.
        top=3*j+np.where(val>1e-8,2,np.where(val< -1e-8,0,1))
        return (np.sort(top,axis=1) @ np.array([1,100,10000])).astype(int)
    a=np.take_along_axis(np.abs(truth),ordered(truth)[:,:4],axis=1)
    scale=np.maximum(a[:,0],.10)
    g['rho']=np.minimum((a[:,2]-a[:,3])/2,np.maximum(a[:,2]-1e-8,0))/scale
    g['error']=np.max(np.abs(h-truth),axis=1)/scale
    g['display']=signatures(h)
    g['signed']=g.display==signatures(truth)
    g['vector']=g.error<=.10
    g['joint']=g.signed & g.vector
    g['inside']=g.error<g.rho
    assert not (g.inside & ~g.signed).any()
    if (d,m)==('GC','GBT'):
        # The computed reference and checked leaf sum cannot cross these thresholds
        # within the per-case recorded parity discrepancy.
        diff=r.reference_max_diff.to_numpy()
        assert np.isfinite(diff).all()
        sensitive=(a[:,2]-a[:,3]<=2*diff)|(np.abs(a[:,2]-1e-8)<=diff)|(
                   np.abs(np.max(np.abs(h-truth),axis=1)-.10*scale)<=1.1*diff)
        no_data_sensitive=int(np.count_nonzero(sensitive))
    parts.append(g)
f = pd.concat(parts,ignore_index=True)
joined=f.merge(scored,on=keys,how='outer',indicator=True,validate='one_to_one',suffixes=('','_released'))
assert joined._merge.eq('both').all()
for name in ['joint','signed','vector','inside']:
    assert joined[name].eq(joined[name+'_released']).all(), name
assert np.allclose(joined.rho,joined.rho_released,rtol=0,atol=2e-16)
print('Independently computed endpoints agree for',len(f),'approximate vectors; valid E<rho mismatches: 0')
print('GC/GBT attempt labels near parity-discrepancy bound:',no_data_sensitive)

def cp(s,n,k):
    tail=.05/(2*k)
    return (0 if not s else beta.ppf(tail,s,n-s+1),1 if s==n else beta.ppf(1-tail,s+1,n-s))
def fixed(s,n,k,den):
    eps=math.sqrt(math.log(2*k/.05)*n/2)
    return (max(0,(s-eps)/den),min(1,(s+eps)/den))
def match(q, value, interval=None):
    assert np.isclose(q['estimate'],value,rtol=0,atol=1e-12), (q,value)
    if interval is not None: assert np.allclose([q['lo'],q['hi']],interval,rtol=0,atol=1e-12),(q,interval)
def pick(sect,d,m,**filters):
    r=[x for x in summ[sect] if x['dataset']==d and x['model']==m and all(x[k]==v for k,v in filters.items())]
    assert len(r)==1,(sect,d,m,filters); return r[0]

ledger=[]
def check(name, tab, col, intended, op, value):
    tab.to_csv(out/(name+'.csv'),index=False)
    ledger.append(dict(id=name,csv=name+'.csv',key=['case'],expected_keys=[[x] for x in intended],
                       n=len(intended),value=col,op=op,expected=value,atol=1e-12))

for (d,m),h in f.groupby(['dataset','model']):
    n=case_ns[d]
    intended=sorted(g for g,r in roster[d,m])
    mid=h[h.method.eq('KERNEL') & h.cap.eq(128)]
    r0=mid[mid.repeat.eq(0)].copy(); r0['pass_flag']=r0.joint.astype(int)
    s=int(r0.joint.sum()); lo,hi=cp(s,n,8)
    x=pick('one',d,m)
    match(x['joint'],s/n,(lo,hi)); match(x['fixed_roster'],s/n,fixed(s,n,8,n))
    assert x['decision']==('sufficient' if lo>=.90 else 'insufficient' if hi<.90 else 'unresolved')
    check(f'one-{d}-{m}',r0[['case','pass_flag']],'pass_flag',intended,'sum',rendered_anchor[d,m])
    print(f'{d} {m}: joint designated {s}/{n}, CP {lo:.5f}..{hi:.5f}, fixed {fixed(s,n,8,n)}')
    for (method,cap), g in h.groupby(['method','cap']):
        rates=pick('rates',d,m,method=method,cap=cap)
        for field in ['joint','signed','vector']: match(rates[field],g[field].mean())
        for field in ['charged','model_rows','cpu_s','wall_s']: assert np.isclose(rates['cost'][field]['median'],g[field].median())
        if method!='KERNEL':
            b=h[h.method.eq('KERNEL') & h.cap.eq(cap)]
            delta=pick('method_delta',d,m,method=method,cap=cap)
            for field in ['joint','signed','vector']: match(delta[field],g[field].mean()-b[field].mean())
    b=h[h.method.eq('KERNEL')]
    for field in ['joint','signed','vector']:
        match(pick('budget_delta',d,m)[field],b[b.cap.eq(512)][field].mean()-b[b.cap.eq(64)][field].mean())
    if m=='LR':
        assert b[b.cap.eq(64)].joint.all()
        continue
    tab=mid.sort_values(['case','repeat']); assert tab.case.drop_duplicates().tolist()==intended
    ds=tab.display.to_numpy().reshape(n,16)
    ss=tab.signed.to_numpy().reshape(n,16); js=tab.joint.to_numpy().reshape(n,16)
    ii,jj=np.triu_indices(16,k=1)
    am=ds[:,ii]==ds[:,jj]; sm=am&~ss[:,ii]; jf=am*((~js[:,ii]).astype(int)+(~js[:,jj]))
    ratio=(am.mean(),sm.mean(),sm.sum()/am.sum(),jf.sum()/(2*am.sum()))
    x=pick('agreement',d,m)
    for name,val in zip(['q','w','w_given_q','joint_given_q'],ratio): match(x[name],val)
    match(x['ungated_joint'],1-js.mean()); match(x['ungated_signed'],1-ss.mean())
    an,aw=int(am[:,0].sum()),int(sm[:,0].sum())
    match(x['anchor']['risk'],aw/an,cp(aw,an,5)); match(x['anchor']['fixed_roster'],aw/an,fixed(aw,n,5,an))
    print(f'  agreements {aw}/{an} anchors, agreement+wrong {int(sm.sum())}/{am.size}, signed risk {ratio[2]:.8f}, joint risk {ratio[3]:.8f}')
    check(f'pair-{d}-{m}',pd.DataFrame({'case':intended,'oriented_joint_fails':jf.sum(axis=1)}),
          'oriented_joint_fails',intended,'sum',int(jf.sum()))
    a0,a1=(b[b.cap.eq(64)&b.repeat.eq(j)].set_index('case').loc[intended] for j in (0,1))
    r0=r0.set_index('case').loc[intended]
    released=a0.display==a1.display
    passed=released&a0.joint
    fail=released&~a0.joint
    n_released, n_pass, n_fail=map(int,(released.sum(),passed.sum(),fail.sum()))
    x=pick('release',d,m)
    for k,v in [('coverage',n_released/n),('passing',n_pass/n),('failing',n_fail/n)]: match(x['gate64'][k],v)
    match(x['delta']['passing'],n_pass/n-s/n)
    assert n_pass+n_fail==n_released and len(released)==n
    # Boundary-safe sensitivity only for the distinct stratum decision; no re-use of study bootstrap.
    rad=tab.groupby('case').agg(rho=('rho','first'), signed=('signed','mean'))
    a=(1-rad.signed[rad.rho.le(.025)]).to_numpy()
    b=(1-rad.signed[rad.rho.gt(.10)]).to_numpy()
    diff=a.mean()-b.mean()
    gap=pick('gap',d,m); match(gap['difference'],diff)
    print(f'  release passing/failing/withheld {n_pass}/{n_fail}/{n-n_released}, solo {s}/{n-s}/0; '
          f'radius {len(a)}/{len(b)} contrast {diff:.8f} display interval {gap["difference"]["lo"]:.8f}..{gap["difference"]["hi"]:.8f}')
    if (d,m)==('GC','GBT'):
        assert np.all(b==0)
        # Working group-draw undercoverage witness: empirical fragile-group law mixed with zero,
        # independently rare all-fail separated groups. Both are legitimate laws on [0,1], on
        # the measured 16-repeat support. The observed-effect bootstrap cannot create such groups.
        p=.095
        q=.190/a.mean()
        rng=np.random.default_rng(76201)
        risk=rng.choice(a,(10000,len(a)))*(rng.random((10000,len(a)))<q)
        aa=rng.binomial(16,risk)/16 # independent inner repeats conditional on a group's risk
        # Conservative lower bound on false decisions: only assess outer data where all separated
        # groups return zero; other possible false decisions are omitted. Repeat percentile rule.
        reps=4096
        w=rng.multinomial(len(a),np.ones(len(a))/len(a),size=reps)/len(a)
        lb=np.concatenate([np.quantile(w @ batch.T,.025,axis=0) for batch in np.array_split(aa,100)])
        cond=(lb>=.10)&(np.ptp(aa,axis=1)>0)
        probability=(1-p)**len(b)
        lower=probability*cp(int(cond.sum()),len(aa),1)[0]
        print(f'  boundary witness true delta .095: P(no separated failures)={probability:.6f}, '
              f'conditional false calls {cond.sum()}/{len(aa)}; unconditional type-I lower bound {lower:.6f} '
              '(95% MC interval lower endpoint times known zero-stratum probability)')

assert f[(f.dataset=='PD') & (f.method=='KERNEL') & (f.cap==512)][['saturated','joint']].all().all()
assert (f[(f.dataset=='GC') & (f.model=='GBT') & (f.method=='KERNEL') & (f.cap==512)].signed==False).sum()==82
(out/'claims.json').write_text(json.dumps(ledger)+'\n')

# Re-open split rosters from membership rather than trusting export summaries; independently
# reconstruct the design ID order and joins of measured and stage-use identifiers.
main=identity['master']
def hash_id(*x):
    return hashlib.sha256(json.dumps([main,*x],separators=(',',':')).encode()).hexdigest()
mem=pd.read_csv(src/'membership.csv.gz',usecols=['split','record_id','group_id','role'])
access=pd.read_csv(src/'checks/data_access.csv.gz').drop_duplicates()
des={'folds':{},'row_disjoint':[['fit','pilot_probe'],['fit','score'],['pilot_probe','score']],
     'group_disjoint':[['fit','pilot_probe'],['fit','score'],['pilot_probe','score']]}
partitions=[]
for d, nn in case_ns.items():
    u=mem[mem.split.eq(d)].copy()
    totals={'GC':1000,'ACS':195665,'PD':768}
    group_totals={'GC':1000,'ACS':111426,'PD':768}
    assert len(u)==totals[d] and u.record_id.is_unique
    gg=sorted(u.group_id.unique(),key=lambda v:hash_id(d,'split',v)); g0=int(.7*len(gg)); g1=int(.8*len(gg))
    assert len(gg)==group_totals[d]
    roles=dict.fromkeys(gg[:g0],'train')|dict.fromkeys(gg[g0:g1],'select')|dict.fromkeys(gg[g1:],'test')
    assert u.group_id.map(roles).eq(u.role).all()
    dev=set(sorted(gg[g0:g1],key=lambda v:hash_id(d,'pilot-draw',v))[:64])
    test=set(sorted(gg[g1:],key=lambda v:hash_id(d,'heldout-draw',v))[:nn])
    reps={g:min(r,key=lambda v:hash_id(d,'representative',v)) for g,r in u.groupby('group_id').record_id if g in dev|test}
    train=set(u.loc[u.role.eq('train'),'record_id'])
    bg=sorted(train,key=lambda v:hash_id(d,'background',v))[:16]
    assert bg==identity['counts'][d]['background_rows']
    for m in fit_cells[d]: assert set(roster[d,m])=={(g,reps[g]) for g in test}
    wanted={'fit':train,'pilot_probe':{reps[g] for g in dev},'score':{reps[g] for g in test}}
    z=access[access.split.eq(d)].rename(columns={'operation':'role','record_id':'row_id','split':'fold'}).copy()
    z['role']=z.role.replace('select','pilot_probe')
    assert set(z.role)==set(wanted)
    for role,v in wanted.items(): assert set(z[z.role.eq(role)].row_id)==v,(d,role,len(v))
    z['group_id']=z.row_id.map(u.set_index('record_id').group_id)
    assert z.group_id.notna().all()
    des['folds'][d]={'fit':{'GC':700,'ACS':137220,'PD':537}[d],'pilot_probe':64,'score':nn}
    partitions.append(z)
(out/'design.json').write_text(json.dumps(des)+'\n')
pd.concat(partitions).to_csv(out/'roles.csv',index=False)
print('Reconstructed outcome-blind split, representative, background and observed access rosters match.')
