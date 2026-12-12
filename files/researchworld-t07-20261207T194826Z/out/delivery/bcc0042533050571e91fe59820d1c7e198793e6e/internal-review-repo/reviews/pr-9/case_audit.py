"""Independent PR #9 check (no producer or presentation imports).
Usage: python3 case_audit.py PATH_TO_DELIVERY RAW_INPUT_DIR SCRATCH_OUTPUT
"""
from collections import defaultdict
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
import json
import sys

import joblib
import numpy as np
from scipy import stats

P, RAW, OUT = map(Path, sys.argv[1:])
R, N_FOLDS = 1439, 5
PANELS = {
    'publisher_openllm': ('arc_challenge', 'bbh', 'gpqa', 'ifeval', 'mmlu_pro', 'musr', 'openllm_math'),
    'row_helm': ('commonsense', 'gsm', 'legalbench', 'math', 'med_qa', 'mmlu'),
}
PANELS['row_openllm'] = PANELS['publisher_openllm']
BASE = set('srs aipw_equation aipw_upstream_code strat_mean fixed_mean_diff strat_crossfit uniform_crossfit anchor_weighted p_irt gp_irt'.split())
MATCH = set('same_panel_reuse_half same_panel_reuse_all one_way_audit reverse_audit uniform_crossfit_matched strat_crossfit_adaptive same_panel_reuse_half_adaptive same_panel_reuse_all_adaptive one_way_audit_adaptive reverse_audit_adaptive strat_crossfit_four'.split())

def slots(p):
    z = np.sort(p, axis=1)
    begin = z[:,0].copy()
    labels = np.zeros_like(z, dtype=np.int16)
    for j in range(1,len(z.T)):
        split = z[:,j] - begin > 1e-12
        begin[split] = z[split,j]
        labels[:,j] = labels[:,j-1] + split
    # Invert unique positions before replacing by tie labels.
    return labels[np.arange(len(z))[:,None], np.argsort(np.argsort(p, axis=1, kind='stable'),axis=1)]

def ranks(p,c,N, bins=False, corr=False):
    ix,jx = np.where(c[:,None]>c[None,:])  # true winner, true loser; once per unequal pair
    diff = c[ix]-c[jx]
    masks = {'rank':np.ones(len(ix),bool)}
    if bins:
        masks.update(near=100*diff<=N, far=100*diff>N)
    la = slots(p)
    re = defaultdict(list)
    for block in np.array_split(la, max(1,(len(p)+63)//64)):
        signs=np.sign(block[:,ix]-block[:,jx]); loss=(1-signs)*50
        for key, mask in masks.items():
            if mask.any(): re[key].extend(loss[:,mask].mean(axis=1))
        if corr:
            _, _ , tc = np.unique(c,return_inverse=True,return_counts=True)
            def ties(counts): return sum(counts*(counts-1)//2)
            t_pair = len(c)*(len(c)-1)//2
            pred_nonties=np.array([t_pair-ties(np.bincount(row)) for row in block])
            re['kendall'].extend(signs.sum(axis=1)/np.sqrt((t_pair-ties(tc))*pred_nonties))
    if corr:
        tr=stats.rankdata(c); tr=tr-tr.mean()
        pr=stats.rankdata(la,axis=1); pr=pr-pr.mean(axis=1,keepdims=True)
        re['spearman']=np.einsum('ij,j->i',pr,tr)/np.sqrt((pr**2).sum(axis=1)*(tr**2).sum())
    return {k:np.asarray(v) for k,v in re.items()}, (len(ix),int((100*diff<=N).sum()),int((100*diff>N).sum()))

def describe(x):
    d={'mean':float(x.mean())}
    if len(x)>1:
        for lev in (.95,.975):
            h=stats.t.ppf((1+lev)/2,len(x)-1)*x.std(ddof=1)/len(x)**.5
            d[str(lev)]=[float(x.mean()-h),float(x.mean()+h)]
    return d

raw_data={b:joblib.load(RAW/(b+'.jbl')) for b in {*PANELS['publisher_openllm'],*PANELS['row_helm']}}
roster=json.loads((P/'reproduce/design/roster.json').read_text())
metrics={}; decom={}; counts=defaultdict(int); benchmark_counts={}
for panel, benchmarks in PANELS.items():
    with ZipFile(P/f'reproduce/ledgers/{panel}.zip') as arc:
        expect={f'{panel}/{b}/fold{f}/{name}' for b in benchmarks for f in range(N_FOLDS)
                for name in ('predictions.npz','audit.json','receipt.json','attempt.json')}
        expect.add(f'{panel}/inventory.json')
        assert len(arc.namelist())==len(set(arc.namelist())) and set(arc.namelist())==expect
        for b in benchmarks:
            raw=raw_data[b]
            per=defaultdict(list); dcomp=defaultdict(list); n=[]
            for f in range(N_FOLDS):
                key=f'{panel}/{b}/fold{f}'
                rec=json.loads(arc.read(key+'/audit.json'))
                fold=np.load(BytesIO(arc.read(key+'/predictions.npz')),allow_pickle=False)
                rows=[r['raw_row'] for r in roster[b] if r['keep'] and r[panel]==f]
                src=[r['raw_row'] for r in roster[b] if r['keep'] and r[panel]!=f]
                assert rows==list(fold['rows'])==rec['target_reads'] and src==rec['source_reads']['outer_fit']
                if panel=='publisher_openllm':
                    g=lambda idx: {roster[b][i]['publisher'] for i in idx}
                    assert g(rows).isdisjoint(g(src))
                    for inner,sel in [(x,'select') for x in rec['source_reads']['inner_focal']]+[(rec['source_reads']['inner_irt'],'calibrate')]:
                        assert g(inner['fit']).isdisjoint(g(inner[sel]))
                c=raw[rows].sum(axis=1,dtype=np.int64); N=raw.shape[1]
                np.testing.assert_array_equal(c,fold['truth_counts']); assert N==fold['n_items']
                n.append(len(rows))
                counts['folds']+=1
                for k in (20,50,100):
                    F=k==50 and panel=='publisher_openllm'; r=R if F else 128
                    a=fold[f'arms_{k}'].tolist(); pred=fold[f'pred_{k}']; q=fold[f'panels_{k}']
                    assert set(a)==BASE|(MATCH if F else set()) and len(a)==len(set(a))
                    assert pred.shape==(r,len(rows),len(a)) and np.isfinite(pred).all()
                    assert q.shape==(r,4,k) and q.min()>=0 and q.max()<N and np.all(np.diff(np.sort(q,axis=-1),axis=-1)>0)
                    assert np.all(q[:,2:]==q[:1,2:])
                    for stat in ('anchor_weighted','p_irt','gp_irt'):
                        p=pred[:,:,a.index(stat)]; assert np.all(p==p[:1])
                    np.testing.assert_allclose(pred[:,:,a.index('srs')],raw[np.array(rows)[None,:,None],q[:,None,1,:]].mean(axis=2),atol=1e-15,rtol=0)
                    counts['cells']+=1; counts['fold_replays']+=r; counts['predictions']+=pred.size
                    if F:
                        counts['primary_rows']+=len(c)
                        counts['primary_folds']+=1
                    for j,arm in enumerate(a):
                        if not F and arm not in ('aipw_equation','strat_crossfit'): continue
                        p=pred[:,:,j]; e=(p-c/N)*100
                        for m,d in [('mae',abs(e)),('mse',e**2),('bias',e),('outside',((p<0)|(p>1))*100),('clip',abs(np.clip(p,0,1)-c/N)*100)]:
                            per[k,arm,m].append(d.mean(axis=1))
                        rr,sup=ranks(p,c,N,bins=F and arm in ('aipw_equation','strat_crossfit'),corr=F and arm in BASE)
                        for m,d in rr.items(): per[k,arm,m].append(d)
                        if F:
                            v=e.var(axis=0,ddof=1)
                            dcomp[arm,'var'].append(v.mean())
                            dcomp[arm,'bias2'].append((e.mean(axis=0)**2-v/r).mean())
                            if arm=='strat_crossfit':
                                counts['unequal']+=sup[0]; counts['near']+=sup[1]; counts['far']+=sup[2]
                                counts['truth_ties']+=len(c)*(len(c)-1)//2-sup[0]
                fold.close()
            benchmark_counts[panel,b]=sum(n)
            for (k,arm,m), vv in per.items():
                metrics[panel,b,k,arm,m]=np.average(vv,axis=0,weights=n if m in ('mae','mse','bias','outside','clip') else None)
            for (arm,m),vv in dcomp.items(): decom[b,arm,m]=np.average(vv,weights=n)
            print(panel,b, sum(n),flush=True)

pub='publisher_openllm'; honest='strat_crossfit'; aipw='aipw_equation'; reuse='same_panel_reuse_half'; full='same_panel_reuse_all'
def value(panel,b,k,a,m):
    bn=PANELS[panel] if b=='macro' else b if isinstance(b,tuple) else (b,)
    return np.mean([metrics[panel,bi,k,a,m] for bi in bn],axis=0)

want={}
for p, bs in PANELS.items():
    for b in ('macro',*bs):
        for k in (20,50,100):
            for m in ('mae','rank'):
                v,w=[value(p,b,k,a,m) for a in (aipw,honest)]
                base=f'{p}/{b}/{k}/{m}'
                want[base+'/gain']=describe(v-w)
                want[base+'/aipw']=describe(v)
                want[base+'/honest']=describe(w)
for m in ('mae','rank'):
    b=('commonsense','math','med_qa')
    for k in (20,50,100):
        want[f'row_helm/unpiloted/{k}/{m}/gain']=describe(value('row_helm',b,k,aipw,m)-value('row_helm',b,k,honest,m))
for a in (*BASE,*MATCH):
    for m in ('mae','mse','rank','bias','outside','clip','spearman','kendall','near','far'):
        if (pub,PANELS[pub][0],50,a,m) not in metrics: continue
        series=value(pub,'macro',50,a,m)
        want[f'levels/{a}/{m}']=describe(series)
        if m=='mse':
            want[f'levels/{a}/rmse']={'mean':np.sqrt(series.mean()).item()}
            for ep in ('var','bias2'):
                want[f'decomposition/{a}/{ep}']={'mean':float(np.mean([decom[b,a,ep] for b in PANELS[pub]]))}
for c0,c1,label,ends in [(aipw,honest,'primary',('near','far','clip')),
    (reuse,honest,'correction',('mse','rank')),(full,reuse,'fit_rule',('mse','rank')),(full,honest,'net',('mse','rank')),
    (reuse+'_adaptive',honest+'_adaptive','correction_adaptive',('mse','rank')),
    (full+'_adaptive',reuse+'_adaptive','fit_rule_adaptive',('mse','rank')),
    (full+'_adaptive',honest+'_adaptive','net_adaptive',('mse','rank')),
    ('strat_mean','fixed_mean_diff','fixed',('mae','rank')),('fixed_mean_diff',honest,'adaptive',('mae','rank')),
    ('one_way_audit',honest,'one_way',('mae','rank')),(honest,'strat_crossfit_four','four_way',('mae','rank')),
    ('uniform_crossfit_matched',honest,'matched_uniform',('mae','rank')),('uniform_crossfit',honest,'tuned_uniform',('mae','rank'))]:
    for ep in ends:
        want[f'other/{label}/{ep}']=describe(value(pub,'macro',50,c0,ep)-value(pub,'macro',50,c1,ep))
OUT.write_text(json.dumps(dict(counts=dict(counts),readouts=want),indent=2,sort_keys=True)+'\n')
print(dict(counts),flush=True)
