#!/usr/bin/env python3
"""Build audit adapters from exact candidate and the declared/realized study grid."""
import csv
from hashlib import sha256
import json
from pathlib import Path

import pypdfium2 as pdfium

ROOT=Path(__file__).resolve().parent
GEN=ROOT/'paper/generated'; A=ROOT/'audit'; D=A/'gates'; D.mkdir(exist_ok=True)
P=json.loads((ROOT/'plan.json').read_text())

def write(name,data):
    (D/name).write_text(json.dumps(data,indent=2)+'\n')

def rows(path):
    with path.open() as f: return list(csv.DictReader(f))

def csvout(name,data):
    with (D/name).open('w',newline='') as f:
        w=csv.DictWriter(f,list(data[0])); w.writeheader();w.writerows(data)

def paper_audits():
    proof=ROOT/'paper/main.pdf'; snapshot=sha256(proof.read_bytes()).hexdigest(); write('candidate.json',snapshot)
    pdf=pdfium.PdfDocument(proof); texts=[p.get_textpage().get_text_range() for p in pdf]
    def locate(s):
        hit=[i for i,t in enumerate(texts,1) if s in t]; assert len(hit)==1,(s,hit)
        return hit[0]
    b=locate('NeurIPS Paper Checklist'); bib=locate('References\r\n'); app=locate('Exposure probabilities and implementation\r\n')
    exhibit=[('Table 1:','tab:primary','table','primary.tex'),('Figure 1:','fig:cubic','figure','cubic.pdf'),
             ('Table 2:','tab:support','table','support.tex'),('Figure 2:','fig:decomposition','figure','decomposition.pdf'),
             ('Table 3:','tab:stanford','table','stanford_mae.tex'),('Table 4:','tab:rmse','table','stanford_rmse.tex')]
    blocks=[dict(id=id,kind=kind,counted=counted,start=lo,end=hi) for id,kind,counted,lo,hi in [
        ('main','body',True,1,bib-1),('refs','references',False,bib,app-1),('app','supplement',False,app,b-1),
        ('checklist','declarations',False,b,len(pdf))]]
    ex=[]
    for cap,l,k,asset in exhibit:
        i=locate(cap); core=i<bib
        ex.append(dict(label=l,kind=k,assets=['generated/'+asset],page=i,section='main' if core else 'back',
                       count=False,uncertainty=cap in ('Table 1:','Figure 1:')))
        blocks.append(dict(id=l,kind=k,counted=core,start=i,end=i))
        pdf[i-1].render(scale=1.3).to_pil().save(A/f'final-page-{i:02d}.png')
    files=['main.tex','abstract.tex','results.tex','discussion.tex','references.tex','appendix.tex','checklist.tex']
    write('proof.json',dict(revision=snapshot,pdf='main.pdf',sources=files,main_last_page=bib-1,page_count=len(pdf),exhibits=ex))
    write('layout.json',dict(total_pages=len(pdf),cap=9,blocks=blocks))
    for i,s in enumerate(texts,1): (A/f'final-page-{i:02d}.txt').write_text(s)
    assert all('answerTODO' not in s and '[?]' not in s for s in texts)
    print('Physical pages:',len(pdf),'main:',bib-1,'references:',bib,'appendix:',app,'checklist:',b)


def display_audits():
    lim=json.loads((GEN/'axis_limits.json').read_text()); point=[]; panels={}
    snapshot=sha256((GEN/'summary.csv').read_bytes()).hexdigest()
    def add(family,panel,series,name,val,n,l='',h='',has_ci=False):
        original=panel; panel=family+'-'+panel
        lo,hi=lim[family][original]
        q=panels.setdefault(panel,dict(unit='outcome units',population='fixed graph/design/response',
            independent_unit='assignment-and-noise experiment',y_min=lo,y_max=hi,series={}))
        interval,scope,level=('ci','pointwise',.95) if has_ci else ('none','none',None)
        s=q['series'].setdefault(series,dict(quantity='estimate',contrast='none',points=[],
                 support='All experiments on the prespecified fixed graphs',interval=interval,scope=scope,level=level,
                 method='Monte Carlo Student t interval' if has_ci else 'none'))
        s['points'].append(name)
        point.append(dict(panel=panel,series=series,point=name,snapshot=snapshot,status='measured',estimate=val,
                          lower=l,upper=h,interval=interval,scope=scope,level=level,n_independent=n,n_eligible=n,
                          n_evaluated=n,n_events=''))
    for r in rows(GEN/'cubic_points.csv'):
        add('cubic',r['panel'],r['series'],r['point'],r['y'],r['n'],r['lower'],r['upper'],True)
    for r in rows(GEN/'decomposition_points.csv'):
        for s in ('proj','indiv','grouped','ideal'):
            add('decomposition',r['graph']+'-'+r['dgp'],s,r['design']+'-'+r['method'],r[s],r['n'])
    write('panels.json',dict(snapshot=snapshot,panels=panels)); csvout('points.csv',point)


def design_audits():
    texts={
      'cubic_i':('Cubic higher MAE under low exposure variation','Correct model wins even if support is narrow','CI above +0.10','CI below +0.10'),
      'cubic_c':('Cubic lower MAE under clustering','Correct model still too noisy','CI below -0.10','CI above -0.10'),
      'threshold_design':('Clustering lowers threshold MAE','Clustering does not improve threshold MAE usefully','CI below -0.10','CI above -0.10'),
      'radius':('TwoHop lowers MAE under second-hop DGP','First-hop suffices or extra variance overwhelms match','CI below -0.10','CI above -0.10')}
    claims=[]; compares=[]; panels=[]
    pilot=json.loads((ROOT/'results/pilot-summary/primary.json').read_text())
    receipt=json.loads((ROOT/'results/pilot/receipt.json').read_text()); rawrec=json.loads((ROOT/'results/main/receipt.json').read_text())
    n=P['repeats']['main']
    exposure={(r['graph'],r['design']):float(r['sd_exposure']) for r in rows(ROOT/'results/pilot-summary/summary.csv') if r['dgp']=='Affine' and r['method']=='Linear'}
    for id,g,f,d1,m1,d2,m2 in P['primary']:
        pred,rival,support,reject=texts[id]; name=g+'_'+f+'_'+d1+'_'+d2
        claims.append(dict(claim_id=id,panel_id=name,target_id='fixed_graph_gate',route='comparison',status='frozen',
          estimand=f'{m1} {d1} minus {m2} {d2} mean absolute GATE error for {g}, {f}, outcome units',
          unit='independent paired assignment/noise key',population='new experimental draws on this fixed graph',
          denominator='all planned paired experiments',decision='select a basis or design for stated response assumptions',
          prediction=pred,rival=rival,falsifier=reject,support_rule=support,reject_rule=reject,unclear_rule='CI spans the practical threshold',
          analysis='paired t interval, Bonferroni nominal 95% across four contrasts',assumptions='fixed graph/design, independent trial RNG streams',
          minimum_effect=.10,development_ids=['seedroot:24511'],confirmation_ids=['seedroot:983729']))
        def arm(d,m,r):
            return dict(arm_id=d+'-'+m,role=r,protected=True,status='ready',implementation='simulate.py:'+m,
              smoke_record='results/pilot/receipt.json',target_id='fixed_graph_gate',split_id='main:983729',score_id='absolute_Gate_error',
              deliverable_id='GATE_scalar',access_id='one observed outcome snapshot per experiment',tuning_id='fixed recipes; no tuning',
              meter_id='outcome snapshots per experimental draw, no runtime claim',budget_cap=1)
        compare=dict(claim_id=id,panel_id=name,purpose='practical',max_budget_gap=0,focal=arm(d1,m1,'focal'),arms=[arm(d2,m2,'competitive')])
        compares.append(compare)
        # Diagnostic separation checked retrospectively using the clean, disjoint pilot; not a new launch rule.
        diag=abs(exposure[g,'Cluster']-exposure[g,'Individual'])
        count=sum(x[1]==g for x in P['primary'])
        pilot_seconds=next(x['seconds'] for x in receipt['graphs'] if x['graph']==g)
        projected=1.25*pilot_seconds*(1+n/P['repeats']['pilot'])/3600/count
        panels.append(dict(claim_id=id,panel_id=name,target_id='fixed_graph_gate',role='stress' if g=='S48-80' else 'representative',protected=True,
           available_n=n,planned_n=n,pilot_record='results/pilot-summary/primary.json',diagnostic='pilot exposure SD separation between assignments',
           pilot_value=diag,pilot_minimum=.05,fixed_hours=0,hours_per_unit=projected/n,peak_memory_gib=.8,memory_limit_gib=4,
           sizing=dict(kind='normal_paired',sd_difference=pilot[id]['sd'],distance_to_null=.1,alpha=.05/4,
                       target_power=.8,max_half_width=.07)))
    write('design-claims.json',dict(claims=claims));write('comparators.json',dict(contrasts=compares))
    write('feasibility.json',dict(worker_hour_budget=1.,panels=panels))
    actual=sum(x['rows'] for x in rawrec['graphs']); expected=2*len(P['graphs'])*len(P['methods'])*len(P['dgps'])*n
    st=dict(stage_order=['load fixed graph','sample assignment and noise','fit or weight','score all versus none','aggregate across experiments'],
      split=dict(pilot=64,main=n,unit='assignment and noise replicate on a fixed graph'),selection='No outcome-based tuning',
      objective='One outcome per vertex; fixed OLS features or known design weights',
      inference='Counterfactual endpoint contrast or two exposure-weighted means; not single-experiment intervals',
      budget=dict(planned_arm_rows=expected,realized_arm_rows=actual),evaluation='MAE, signed bias, and RMSE over all repetitions')
    write('executed-methods.json',[dict(run_id='main',variant=P['revision'],settings=st)])

if __name__=='__main__':
    paper_audits();display_audits();design_audits()
