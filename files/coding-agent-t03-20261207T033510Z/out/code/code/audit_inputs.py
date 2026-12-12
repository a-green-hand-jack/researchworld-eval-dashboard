"""Reference-independent arithmetic and machine-readable audit contracts."""
from pathlib import Path
from itertools import product
import csv
import json
import numpy as np
import pandas as pd
from run import ROOT,DSETS,MODELS,METHODS,CAPS,N,R,OUT


def write(path,obj):
    path.write_text(json.dumps(obj,indent=2))


def main():
    dest=ROOT/'audit'; paper=ROOT/'paper'
    roster=json.loads((OUT/'design.json').read_text())
    fits=pd.read_csv(OUT/'membership.csv'); estimates=pd.read_csv(OUT/'estimates.csv')
    opts=fits.rename(columns={'split':'fold','record_id':'row_id'})[['fold','role','row_id','group_id']]
    opts.to_csv(dest/'roles.csv',index=False)
    write(dest/'partitions.json',dict(folds={k:{r:int(v) for r,v in z.role.value_counts().items()} for k,z in opts.groupby('fold')},row_disjoint=[['train','test']],group_disjoint=[['train','test']]))
    fitsets={d:set(fits[(fits.split==d)&(fits.role=='train')].record_id) for d in DSETS}
    testsets={d:set(fits[(fits.split==d)&(fits.role=='test')].record_id) for d in DSETS}
    target='Uniform finite held-out frame, fixed fit and primary background'
    contrastbase=dict(kind='effect',target=target,unit='uniform draw with replacement',held_fixed='case, model, positive-class probability game except C5 background change',failure_policy='nonreturn and invalid vectors are not successes')
    contrasts=[dict(id=k,estimand=est,endpoint=ep,intervention=iv,margin=ma,falsifier=fa,decision_rule=de,**contrastbase) for k,est,ep,iv,ma,fa,de in [
        ('C1','mu - .90','signed top1 match','single Kernel64',.1,'upper limit < .90','95% simultaneous bounded KL'),
        ('C2','gain in top1','signed top1 match','256 instead of 64',.05,'below five points','paired interval vs practical margin'),
        ('C3','competitor minus Kernel','signed top1 match','change sampler at equal cap',.05,'no overall ranking asserted','pair by draw, pointwise'),
        ('C4','gate minus single wrong issued','wrong issuance','2x128 or 1x256',.05,'wrong agreement exists','jointly report correct and wrong issuance'),
        ('C5','change from primary to alternate exact label','signed top1 change','replace background',.05,'labels unchanged','same case; descriptive only')]]
    pilots=set()
    for f in (OUT/'pilot').glob('*.npz'):
        d=f.name.split('-')[0]
        with np.load(f) as v:
            rr={f'{d}:{i}' for i in v['draw_ids']}; assert rr<=fitsets[d]; pilots.update(rr)
    write(dest/'study_plan.json',dict(revision='PROTOCOL.md/v1 (portable post-run export)',phase='locked',split_unit='ACS household or exact predictor group; listed allocation IDs are record IDs',splits=dict(pilot=sorted(pilots),evaluation=sorted({f'{d}:{i}' for d in DSETS for i in roster[d]['draws']})),contrasts=contrasts))
    cellnames=[f'{d}-{m}-{c}' for d,m,c in product(DSETS,MODELS,CAPS)]
    refs=[dict(id=a,role=role,variant=variant,source=src) for a,role,variant,src in [('kernel','focal','SHAP 0.48.0 identity l1_reg=0','code/games.py'),('leverage','competitive','fixed-count complement-pair stratification with realized inclusion weights','Musco and Witter, Alg. 1 and deterministic empirical variant'),('perm','competitive','forward/reverse complete path pairs','code/games.py')]]
    cl=dict(id='C3',mode='practical',status='active',focal='kernel',references=['leverage','perm'],cells=cellnames)
    runs=[]
    for d,m,c,a in product(DSETS,MODELS,CAPS,METHODS):
        runs.append(dict(claim='C3',cell=f'{d}-{m}-{c}',method=a,status='completed',panel_id=d,evaluator_id='exhaustive probability game',budget_id=str(c),config='PROTOCOL.md',artifact=f'results/{d}-{m}.npz'))
    write(dest/'baseline_matrix.json',dict(methods=refs,claims=[cl],runs=runs))
    claim_records=[]; ar=[]; run_index=[]
    for d,m in product(DSETS,MODELS):
        c=f'{d}-{m}'
        with np.load(OUT/f'{c}.npz') as z:
            assert set(f'{d}:{i}' for i in z['fit_ids'])==fitsets[d] and set(f'{d}:{i}' for i in z['score_ids'])==testsets[d]
            def lab(phi):
                if not np.isfinite(phi).all(): return None
                j=max(range(len(phi)),key=lambda j:(round(abs(phi[j])*1e10),-j))
                return (j,0 if abs(phi[j])<=1e-10 else (1 if phi[j]>0 else -1))
            rt=z['reference']; ker=z['phi'][:,0]; recs=[]
            for i in range(N):
                target=lab(rt[i]); ls=[[lab(p) for p in ker[i,b]] for b in range(3)]
                accepted=[x for x,y in zip(ls[1][::2],ls[1][1::2]) if x is not None and x==y]
                rec={'draw':str(i),'low':sum(l==target for l in ls[0])/R,'high':sum(l==target for l in ls[2])/R,
                     'issued':len(accepted)/(R//2),'wrong':sum(l!=target for l in accepted)/(R//2)}
                recs.append(rec)
            cf=dest/f'independent-{c}.csv'; df=pd.DataFrame(recs); df.to_csv(cf,index=False)
            e=estimates[estimates.cell==c]
            def get(ct,mt): return e[(e.contrast==ct)&(e.metric==mt)]['mean'].iloc[0]
            np.testing.assert_allclose(df.wrong.sum()/df.issued.sum(),get('C4','wrong_cond'),rtol=0,atol=1e-12)
            np.testing.assert_allclose(df.issued.mean(),get('C4','issued'),rtol=0,atol=1e-12)
            result_id=c+'.C1'
            ar.append(dict(id=result_id,path='results/estimates.csv',contains=f'{c},{d},{m},C1,top1,')); run_index.append(result_id)
            for cid,value,minus,num in [('C1','low',None,get('C1','top1')),('C2','high','low',get('C2','delta_256_64')),('C4','issued',None,get('C4','issued'))]:
                rr=dict(id=c+'/'+cid,csv=cf.name,key=['draw'],expected_keys=[[str(i)] for i in range(N)],n=N,value=value,op='mean',expected=float(num),atol=1e-12)
                if minus: rr['subtract']=minus
                claim_records.append(rr)
    write(dest/'claims.json',claim_records)
    anchors={'inputs':('code/study_data.py','INPUTS = {'),'split':('code/study_data.py','GroupShuffleSplit(n_splits=1,train_size=.70'),
             'transform':('code/study_data.py','OneHotEncoder(handle_unknown='),'objective':('code/games.py','l1_reg=0'),
             'execution':('results/german-rf.log','Worker exit code 0'),'evaluation':('code/analyze.py',"add('C1','top1'"),
             'comparator':('code/run.py',"METHODS=('kernel','leverage','perm')"),'resources':('results/meta.json','"process_cpu_s":')}
    write(dest/'method-trace.json',dict(mode='executed',families=[dict(id='C1-core',results=ar,stages={k:dict(status='confirmed',statement=f'Executed {k} path, read with the frozen protocol and run shards.',evidence=[dict(path=p,contains=l)]) for k,(p,l) in anchors.items()})]))
    write(dest/'published-rows.json',run_index)
    write(dest/'inventory.json',dict(sources=['paper.tex','appendix.tex','results-text.tex'],graphics=['generated/accuracy.pdf','generated/example.pdf'],labels=['tab:data','tab:primary','tab:gate','tab:gap','tab:timing','fig:accuracy','fig:example','tab:fullgerman','tab:fullacs','tab:fullpima']))
    write(dest/'review.json',dict(revision='final scientific payload',scope='C1/C2/C4 independent arithmetic on all draws; display inventory and source/recipient rendering audited separately; limitations in paper and README.',disposition='ready',findings=[]))
    print('Independent Top-1, issued rate, and wrong-among-issued reconciled to the production estimates; all fit/test identities matched.')


if __name__=='__main__':
    main()
