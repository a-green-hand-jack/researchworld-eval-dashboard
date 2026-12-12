"""Create audit manifests from the locked protocol and measured release records."""
import csv
import json
from hashlib import sha256
from pathlib import Path

A=Path('audit'); R=Path('results'); B=Path('runs')
def put(path, obj): path.write_text(json.dumps(obj,indent=2)+'\n')

def design():
    with (B/'membership.csv').open() as f:
        units=sorted({r['group_id'] for r in csv.DictReader(f) if r['role']=='test'})
    common=dict(target='MTEB natural fixed-core archived audit cells at k=4',unit='held-out model, within namespace group',
                endpoint='100 times absolute error, equal tasks within replay and equal replays within model',
                estimand='average model-level comparator loss minus Trace loss',
                held_fixed='fitted predictor, target IDs, outcomes, probe count, split and clipping',
                falsifier='zero or negative paired improvement; practical margin not necessarily cleared',
                decision_rule='95% panel-composition range, judge sign and 0.5 separately',
                failure_policy='Do not count missing truth as error; exact shared keys for remaining predictions; fail loudly on execution errors',margin=.5,kind='effect')
    put(A/'study_plan.json',dict(revision='R1',phase='locked',split_unit='recorded group; assessment only once per board',
          splits=dict(pilot=[],evaluation=units),contrasts=[dict(common,id='C1',intervention='greedy target trace instead of seeded uniform panels')]))
    ids=['trace','prior','random','entropy','static','overlap_off','factor','knn']
    names=['Conditional-trace covariance regression','Historical median','Uniform panels','Conditional entropy','Unconditional target variance reduction','No overlap weighting','Hard rank-truncated completion','Targetwise nearest neighbors']
    roles=['focal','sanity','isolation','competitive','isolation','isolation','competitive','competitive']
    cells=[f'{p}/k{k:02d}' for p,ks in [('mteb-natural',[0,1,2,3,4,6,8,12,16,24]),('mteb-thin',[0,1,2,3,4,6,8,12,16,24]),('open-natural',[0,1,2,3,4]),('helm-natural',[0,1,2,3,4,6])] for k in ks]
    compare=[('C1','component',['random'],['mteb-natural/k04']),('C2','practical',ids[1:],cells)]
    methods=[dict(id=i,variant=v,role=r,source='scripts/methods.py + scripts/run.py') for i,v,r in zip(ids,names,roles)]
    claims=[dict(id=c,mode=m,status='active',focal='trace',references=rs,cells=cell) for c,m,rs,cell in compare]
    with (B/'terminal.csv').open() as f:
        out={ (r['panel']+'/'+r['config'],r['method'],r['case']) for r in csv.DictReader(f) if r['status']=='ok'}
    runs=[]
    for c,m,rs,cell in compare:
        for ci in cell:
            for method in ['trace',*rs]:
                status='completed' if all((ci,method,str(f)) in out for f in range(5)) else 'failed'
                runs.append(dict(claim=c,cell=ci,method=method,panel_id=ci.split('/')[0]+'-core',evaluator_id='paired-observed-MAE-R1',
                                 budget_id=ci.split('/')[1],config='audit/protocol.md',status=status,artifact='results/curve.csv',**({'reason':'missing run keys'} if status=='failed' else {})))
    put(A/'baseline_delivery.json',dict(methods=methods,claims=claims,runs=runs))
    put(A/'baseline_plan.json',dict(methods=methods,claims=claims,runs=[dict(r,status='ready') for r in runs]))

def display():
    put(A/'exhibits.json',dict(sources=['paper/paper.tex','paper/appendix.tex'],graphics=['paper/generated/'+n+'.pdf' for n in ('curves','contrasts','calibration')],
                              labels=['fig:curve','fig:delta','fig:calib','tab:data','tab:main','tab:needed','tab:complement','tab:exact','tab:pair']))
    t=json.loads((R/'tokens.json').read_text());
    put(A/'claim_exports.json',[dict(claim_id='MTEB-Gain',display=t['MGain'],unit='score points',scope='MTEB core k=4',source_ref='results/paired.csv:mteb-natural/core/4/random; audit/independent.json')])
    put(A/'claim_sites.json',dict(exports=['audit/claim_exports.json'],sites=[dict(claim_id='MTEB-Gain',site=s,path='paper/paper.tex') for s in ('abstract','results')]))
    runs='runs/production.log'
    fields={
      'inputs':('Pinned snapshots verified with SHA-256','scripts/fetch.sh','sha256sum -c data/SHA256SUMS'),
      'split':('Bin-disjoint validation and test, including fold-local catalog','scripts/run.py',"np.where(bins==f,'test'"),
      'transform':('Overlap correlations with attenuation plus PSD repair and diagonal shrinkage','scripts/methods.py','p = p*n/(n+tau+1e-14)'),
      'objective':('Select by residual audit trace decrement','scripts/methods.py','merit=(g[:m,m:]**2).sum(axis=1)/v'),
      'execution':('Finished production shards and successful ledger reduction',runs,'exit=0'),
      'evaluation':('Model-weighted loss across replays and joint method reweighting','scripts/summarize.py',"z=x.mae.unstack('method').reindex(columns=METHODS)"),
      'comparator':('Uniform nested permutation panels, same fitted Gaussian predictor','scripts/run.py',"rp=[gaussian(c[20],mu,xx[:,pp[:k]],pp[:k],t) for pp in perms]"),
      'resources':('Recorded CPU and peak resident memory at the shard boundary','scripts/run.py','resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024')}
    st={k:dict(status='confirmed',statement=s,evidence=[dict(path=p,contains=c)]) for k,(s,p,c) in fields.items()}
    rows=[dict(id='C1',path='audit/independent.json',contains='"mean_gap":'+ ' ' +str(json.loads((A/'independent.json').read_text())['mean_gap']))]
    put(A/'method_trace.json',dict(mode='executed',families=[dict(id='Trace-covariance-main',results=rows,stages=st)]))
    put(A/'published_rows.json',['C1'])

def anchors(file,marker,locator):
    x=Path(file).read_text().splitlines(); i=next(i for i,r in enumerate(x) if marker in r)
    return [dict(path=file,locator=locator,start=i+1,end=i+1,quote=x[i])]

def review():
    rev=sha256(Path('paper.pdf').read_bytes()).hexdigest()
    findings=[
     dict(id='R-FULL',claim='Cannot identify unrecorded scores or unknown run failures',severity='major',evidence='missing',status='open',
          issue='Retrospective known-score replay cannot establish generalization to missing, future or untested model-task cells.',
          impact='Approval is limited to the archived-score target and conditional group ranges.',owner='prospective evaluation owner',
          repair='Prespecify feasible tasks before live scoring and collect randomly sampled missing/future measurements on independent groups.',
          acceptance='Report prospective acquisition failures and matched-target losses under a leakage-checked, independently documented protocol.',
          anchors=anchors('paper/paper.tex','There are limits to what this replay identifies','Discussion and limitations')),
     dict(id='R-SOURCE',claim='Not all upstream licenses are explicitly specified',severity='minor',evidence='confirmed',status='open',
          issue='Open card lacks dataset license; HELM per-source terms not audited.',impact='Upstream snapshots are not redistributed in the ZIP.',owner='release owner',
          repair='Seek upstream terms and check each HELM scenario before redistribution.',acceptance='Record terms, dates, applicability and approved distribution boundary.',
          anchors=anchors('paper/checklist.tex','card does not declare a data license','Checklist licenses'))]
    put(A/'review.json',dict(revision=rev,scope='PDF and artifact replay; numerical reconciliation and design scope checked separately; no independent human review',disposition='limited',findings=findings))

if __name__=='__main__': design(); display(); review()
