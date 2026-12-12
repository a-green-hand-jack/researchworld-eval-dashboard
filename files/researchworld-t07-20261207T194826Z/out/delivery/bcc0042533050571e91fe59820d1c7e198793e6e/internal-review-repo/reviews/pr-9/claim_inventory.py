"""Map visible PR #9 scalar occurrences to independently calculated case results.
Usage: python3 claim_inventory.py LAYOUT_TEXT CASE_AUDIT_JSON SCRATCH_DIRECTORY
"""
from pathlib import Path
import csv
import json
import re
import sys

pdf, arith, out = map(Path, sys.argv[1:])
raw = json.loads(arith.read_text())
x, c = raw['readouts'], raw['counts']
text = pdf.read_text().replace('−','-')
out.mkdir(exist_ok=True,parents=True)
claims=[]
ledger={}

def record(location, shown, key, metric, method, ref, cohort, unit, n, selector='mean', sign=1, half=False):
    if key.startswith('counts/'):
        v=c[key.split('/')[-1]]
    elif half:
        lo,hi=x[key]['0.95']; v=(hi-lo)/2
    elif selector=='mean':
        v=x[key]['mean']
    else:
        level, ix=selector.split(':'); v=x[key][level][int(ix)]
    v=sign*v
    rid=f'{key}|{selector}|{sign}|{int(half)}'
    fields=dict(result_id=rid,metric=metric,method=method,reference=ref,cohort=cohort,unit=unit,n=n)
    evidence={**fields,'value':f'{v:.16f}'}
    if rid in ledger: assert ledger[rid]==evidence
    ledger[rid]=evidence
    shown=shown.strip().lstrip('+')
    claims.append(dict(**fields,claim_id=f'{len(claims):04d}',location=location,shown=shown,places=len(shown.partition('.')[2])))

pub='publisher_openllm'; H='strat_crossfit'; A='aipw_equation'; R='same_panel_reuse_half'; F='same_panel_reuse_all'
primary=(pub,'macro',50)

def registered(p=pub,b='macro',k=50,m='mae',quantity='gain'):
    q=f'{p}/{b}/{k}/{m}/{quantity}'
    return q, m, H if quantity=='honest' else A, H if quantity=='gain' else 'none',f'{p}/{b}/{k}',('pair-loss pp' if m=='rank' else 'score pp'),1439 if (p,k)==(pub,50) else 128

def trip(location, shown, reg, level='.95', sign=1):
    level='0'+level
    for idx,(s,val) in enumerate(zip(('mean',f'{level}:{0 if sign==1 else 1}',f'{level}:{1 if sign==1 else 0}'),shown,strict=True)):
        record(location+(' estimate',' lower',' upper')[idx],val,*reg,selector=s,sign=sign)

for m,abstract,p1 in [('mae','0.323',('-0.323','-0.329','-0.317')),('rank','0.688',('-0.688','-0.728','-0.649'))]:
    assert abstract in text.split('\f')[0]
    record('p. 1 abstract: increase in '+m,abstract,*registered(m=m),sign=-1)
    trip('p. 5 §5.1 primary '+m,p1,registered(m=m),level='.975')
trip('p. 5 §5.1 MuSR rank deficit',('1.801','1.666','1.935'),registered(b='musr',m='rank'),sign=-1)
for m,d,b in [('mae',('-0.027','-0.058','0.003'),'macro'),('rank',('-0.071','-0.211','0.068'),'macro'),('mae',('0.068','0.024','0.112'),'unpiloted')]:
    trip('p. 6 §5.1 HELM '+b+' '+m,d,registered(p='row_helm',b=b,m=m))

for obs,unit,shown in [('primary_rows','benchmark/model rows','2775'),('primary_folds','batches','35'),
                        ('unequal','pairs','111837'),('near','pairs','12335'),('far','pairs','99502'),('truth_ties','pairs','839')]:
    record('p. 4 §5.1; pp. 11–12 App D/Table 2: '+obs,shown,'counts/'+obs,obs,'shared','none','publisher_openllm/macro/50',unit,None)

def other(label,m,a0,a1):
    return f'other/{label}/{m}',m,a0,a1,'publisher_openllm/macro/50',dict(rank='pair-loss pp',near='pair-loss pp',far='pair-loss pp',mse='score pp squared').get(m,'score pp'),1439

trip('p. 5 §5.1 far bin rank deficit',('0.766','0.728','0.804'),other('primary','far',A,H),sign=-1)
trip('p. 11 App D clipped MAE',('-0.3184','-0.3237','-0.3131'),other('primary','clip',A,H))
for label, head, alg0, alg1 in [('correction',('1.375','1.363','1.387'),R,H),('fit_rule',('0.081','0.076','0.086'),F,R)]:
    trip('p. 6 §5.2 '+label+' MSE drop',head,other(label,'mse',alg0,alg1),sign=-1)
for m,s in [('mae','0.0053'),('rank','0.0343')]:
    record('p. 11 App D 95% CI halfwidth '+m,s,*registered(m=m),half=True)

algorithms={
'Honest cross-fit':H,'AIPW (equation)':A,'AIPW (pinned code)':'aipw_upstream_code',
'Simple random mean':'srs','Stratified mean':'strat_mean','Fixed-source difference':'fixed_mean_diff',
'Uniform cross-fit':'uniform_crossfit','Weighted anchors (binary)':'anchor_weighted','p-IRT':'p_irt','g-pIRT':'gp_irt'}
contexts=('mae','rmse','bias','rank','spearman','kendall')
def level(a,m):
    return f'levels/{a}/{m}',m,a,'none','publisher_openllm/macro/50',dict(rank='pair-loss pp',mse='score pp squared',near='pair-loss pp',far='pair-loss pp',spearman='correlation',kendall='correlation').get(m,'score pp'),1439
for display, a in algorithms.items():
    suffix=r'\s+'.join([r'([+-]?\d+\.\d+)']*6)
    rr=re.findall(r'^\s*'+re.escape(display)+r'\s+'+suffix+'\s*$',text.split('\f')[4],re.M)
    row,=rr
    for m,s in zip(contexts,row,strict=True):
        record(f'p. 5 Table 1 {display}, {m}',s,*level(a,m))

for row,a in [('Tuned honest',H),('Tuned reuse-half',R),('Tuned reuse-all',F),('Adaptive honest',H+'_adaptive'),('Adaptive reuse-half',R+'_adaptive'),('Adaptive reuse-all',F+'_adaptive')]:
    suffix=r'\s+'.join([r'([+-]?\d+\.\d+)']*3)
    vals,=re.findall(r'^\s*'+row+r'\s+'+suffix+'\s*$',text.split('\f')[5],re.M)
    for m,s in zip(('mse','var','bias2'),vals,strict=True):
        key=level(a,m) if m=='mse' else (f'decomposition/{a}/{m}',m,a,'none','publisher_openllm/macro/50','score pp squared',1439)
        record(f'p. 6 Fig. 2(c) {row}, {m}',s,*key)

for row,m in [('All unequal','rank'),('Up to 1 score pp','near'),('Over 1 score pp','far')]:
    num=r'([+-]?\d+\.\d+)'
    vals,=re.findall(re.escape(row)+r'\s+\d+\s+\d+\s+'+num+r'\s+'+num+r'\s+'+num+r'\s+\['+num+r', '+num+r'\]',text.split('\f')[11])
    v,w,*delta=vals
    record('p. 12 Table 2 '+row+', honest level',v,*level(H,m))
    record('p. 12 Table 2 '+row+', AIPW level',w,*level(A,m))
    trip('p. 12 Table 2 '+row,delta,registered(m=m) if m=='rank' else other('primary',m,A,H))

bn={'Macro':'macro','Unpiloted macro':'unpiloted','ARC Challenge':'arc_challenge','BBH':'bbh','GPQA':'gpqa',
    'IFEval':'ifeval','MMLU-Pro':'mmlu_pro','MuSR':'musr','MATH (OpenLLM)':'openllm_math','Commonsense':'commonsense',
    'GSM':'gsm','LegalBench':'legalbench','MATH (HELM)':'math','MedQA':'med_qa','MMLU':'mmlu'}
num=r'([+-]?\d+\.\d+)'
app=text.split('Table 4:',1)[1].split('Table 10:',1)[0]
for i,table in enumerate(re.split(r'Table [5-9]:',app),4):
    p=(pub if i<6 else 'row_openllm' if i<8 else 'row_helm'); m='mae' if i%2==0 else 'rank'
    for k,label,h,a,est,lo,hi in re.findall(r'^\s*(20|50|100) · (.+?)\s+'+num+r'\s+'+num+r'\s+'+num+r'\s+\['+num+r', '+num+r'\]',table,re.M):
        b=bn.get(label); k=int(k)
        if b is None: assert label=='Dev.-reused macro'; continue
        anchor=f'Table {i} p. {13 if i<=5 else 14 if i<=7 else 15 if i==8 else 16}, k={k}, {label}'
        if b!='unpiloted':
            record(anchor+' honest level',h,*registered(p,b,k,m,'honest'))
            record(anchor+' AIPW level',a,*registered(p,b,k,m,'aipw'))
        trip(anchor,(est,lo,hi),registered(p,b,k,m))

for label,expected, first,second in [
    ('Stratified mean minus fixed proxy','fixed','strat_mean','fixed_mean_diff'),
    ('Fixed proxy minus honest','adaptive','fixed_mean_diff',H),
    ('Uniform minus stratified (matched)','matched_uniform','uniform_crossfit_matched',H),
    ('Uniform minus stratified (retuned)','tuned_uniform','uniform_crossfit',H),
    ('One audit direction minus reciprocal','one_way','one_way_audit',H),
    ('Two-way minus four-way audit','four_way',H,'strat_crossfit_four')]:
    row,=re.findall(re.escape(label)+r'\s+((?:.|\n)*?)\n',text.split('Table 10:',1)[1])
    v=re.findall(num,row)
    trip('p. 16 Table 10 '+label+' MAE',v[:3],other(expected,'mae',first,second))
    if expected=='fixed':
        assert '0 (identity)' in row
        record('p.16 Table 10 fixed proxy rank identity','0',*other(expected,'rank',first,second))
    else:
        trip('p. 16 Table 10 '+label+' rank',v[3:],other(expected,'rank',first,second))

(out/'claims.json').write_text(json.dumps(claims,indent=2)+'\n')
with (out/'recomputed-results.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,['result_id','metric','method','reference','cohort','unit','value','n']); w.writeheader(); w.writerows(ledger.values())
print(f'{len(claims)} visible claim occurrences; {len(ledger)} distinct scalar results')
