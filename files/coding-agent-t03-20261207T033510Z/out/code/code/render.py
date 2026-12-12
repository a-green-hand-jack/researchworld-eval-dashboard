"""Build all numbered exhibits and numeric provenance from frozen summaries."""
from pathlib import Path
import math
import json
import csv
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from study_data import ROOT,DSETS,MODELS
from run import CAPS,METHODS,N,R,OUT

PAPER=ROOT/'paper'; GEN=PAPER/'generated'; AUD=ROOT/'audit'
D={'german':'German','acs':'ACS','pima':'Pima'}
M={'lr':'Logistic','rf':'Forest'}
A={'kernel':'Kernel','leverage':'Leverage','perm':'Permutation'}
PALETTE=['#15578b','#b5461b','#248153']


def main():
    GEN.mkdir(exist_ok=True)
    a=pd.read_csv(OUT/'estimates.csv'); t=pd.read_csv(OUT/'timing.csv'); meta=json.loads((OUT/'meta.json').read_text())
    native=pd.read_json(OUT/'native-tree.json'); examples=json.loads((OUT/'examples.json').read_text())
    cells=[x['dataset']+'-'+x['model'] for x in meta]; md={k:x for k,x in zip(cells,meta,strict=True)}
    def row(k,ct,met,**filters):
        q=a[(a.cell==k)&(a.contrast==ct)&(a.metric==met)]
        for col,v in filters.items(): q=q[q[col]==v]
        assert len(q)==1,(k,ct,met,filters)
        return q.iloc[0]
    def title(k):
        d,m=k.split('-'); return f'{D[d]} / {M[m]}'
    def grid(k,metric,method,cap): return row(k,'grid',metric,method=method,budget=cap)
    tbl=[]; fmt=[]
    def cell(table,k,col,x,n,unit='pct',prec=1):
        v={'table':table,'row':k,'column':col,'unit':unit,'status':'observed','value':float(x),'used':n,'planned':n,'prec':prec}
        s=f'{x:.{prec}f}'; s=s[1:] if s.startswith('-') and float(s)==0 else s
        tbl.append(v); fmt.append(dict(v,value=s)); return s
    def stat(table,k,col,r,delta=False):
        v=[cell(table,k,col+suffix,100*r[el],int(r.n),'pp' if delta else 'pct') for el,suffix in [('mean',''),('lo','_lo'),('hi','_hi')]]
        return f'{v[0]} [{v[1]}, {v[2]}]'
    def table(file,columns,headers,rows):
        assert all(len(r)==len(headers) for r in rows)
        tex='\\begin{tabular}{'+columns+'}\n\\toprule\n'+' & '.join(headers)+r' \\'+'\n\\midrule\n'
        tex+=''.join(' & '.join(r)+r' \\'+'\n' for r in rows)+'\\bottomrule\n\\end{tabular}\n'
        (GEN/f'{file}.tex').write_text(tex)
    td=[]
    for d in DSETS:
        mm=md[d+'-lr']; mk=lambda k,v:cell('data',d,k,v,mm['rows'],'rows' if k!='p' else 'features',0)
        td.append([D[d],mk('p',len(mm['features'])),mk('fit',mm['train']),mk('test',mm['test']),mk('unique',mm['unique']),
                   *[cell('data',d,'auc_'+m,md[d+'-'+m]['auc'],mm['test'],'AUC',3) for m in MODELS]])
    table('data','lrrrrrr',['Data','$p$','Fit rows','Test rows','Distinct draws','AUC (LR)','AUC (RF)'],td)
    td=[]
    for k in cells:
        p=row(k,'C1','top1'); improvement=row(k,'C2','delta_256_64'); g=grid(k,'agree','kernel',64); j=grid(k,'joint','kernel',64)
        td.append([title(k),stat('primary',k,'hit',p),p.verdict,stat('primary',k,'gain',improvement,True),
                   cell('primary',k,'agree',100*g['mean'],N),cell('primary',k,'joint',100*j['mean'],N)])
    table('primary','lll lrr',['Cell','Top-1 at 64 (\\%)','90\\% rule','Gain at 256 (pp)','Repeat (\\%)','Joint (\\%)'],td)
    td=[]
    for k in cells:
        g=lambda m: row(k,'C4',m); wa=g('wrong_cond')
        td.append([title(k),stat('gate',k,'issued',g('issued')),stat('gate',k,'wrong_cond',wa),
                   stat('gate',k,'delta_wrong',g('delta_wrong'),True),stat('gate',k,'delta_correct',g('delta_correct'),True)])
    table('gate','lllll',['Cell','Issued (\\%)','Wrong among issued (\\%)','$\\Delta$ wrong (pp)','$\\Delta$ correct (pp)'],td)
    td=[]
    for k in cells:
        g=lambda e: row(k,'C5','top1',group=e)
        b=row(k,'C5','alternate_change'); mat=grid(k,'material','kernel',64)
        td.append([title(k),cell('gap',k,'small_n',g('small').n,N,'cases',0),stat('gap',k,'small',g('small')),
                   stat('gap',k,'large',g('large')),stat('gap',k,'material',mat),stat('gap',k,'alt',b)])
    table('gap','lrllll',['Cell','$n$ small','Small gap (\\%)','Large gap (\\%)','Material (\\%)','Alt. change (\\%)'],td)
    td=[]
    for k in cells:
        tt=t[(t.cell==k)&(t.budget==256)]
        values=[]
        for method in METHODS:
            u=tt[tt.method==method]; assert len(u)==8
            values.append(cell('timing',k,method,u.cpu_ms.median(),8,'ms'))
        if k.endswith('-rf'):
            nn=native[native.dataset==k.split('-')[0]]; assert len(nn)==8
            values += [cell('timing',k,'tree',nn.cpu_ms.median(),8,'ms'),cell('timing',k,'setup',nn.setup_cpu_ms.iloc[0],1,'ms'),
                       cell('timing',k,'parity',nn.parity_ok.sum(),8,'cases',0)+'/8']
        else: values+=['--','--','--']
        td.append([title(k),*values])
    table('timing','lrrrrrr',['Cell','Kernel','Leverage','Perm.','TreeSHAP','Tree setup','Parity'],td)
    for d in DSETS:
        td=[]
        for m in MODELS:
            k=f'{d}-{m}'
            for b in CAPS:
                for method in METHODS:
                    kk=f'{k}-{method}-{b}'
                    hit=grid(k,'top1',method,b); jointly=grid(k,'joint',method,b); loss=grid(k,'nmae',method,b)
                    av=grid(k,'available',method,b)
                    times=t[(t.cell==k)&(t.method==method)&(t.budget==b)]
                    call=cell(f'full_{d}',kk,'calls',times.queries.median(),8,'coalitions',0)
                    td.append([M[m],str(b),A[method],call,stat(f'full_{d}',kk,'hit',hit),
                               cell(f'full_{d}',kk,'joint',100*jointly['mean'],N),cell(f'full_{d}',kk,'nl1',loss['mean'],N,'ratio',3),
                               cell(f'full_{d}',kk,'ms',times.cpu_ms.median(),8,'ms'),
                               cell(f'full_{d}',kk,'failed',round((1-av['mean'])*N*R),N*R,'attempts',0)])
        table(f'full_{d}','lrlrlrrrr',['Model','Cap','Method','Calls','Top-1 (\\%)','Joint (\\%)','nL1','CPU ms','Failed'],td)
    for precision in (0,1,3):
        pd.DataFrame([v for v in tbl if v['prec']==precision]).to_csv(AUD/f'cells-source-{precision}.csv',index=False)
        pd.DataFrame([v for v in fmt if v['prec']==precision]).to_csv(AUD/f'cells-rendered-{precision}.csv',index=False)
    mf=[]; macrows=[]; sites=[]
    def macro(name,val,unit,scope,ref):
        macrows.append(dict(claim_id=name,display=val,unit=unit,scope=scope,source_ref=ref))
        sites.append(dict(claim_id=name,site='macro',path='paper/generated/numbers.tex'))
        mf.append('\\newcommand{\\'+name+r'}{\numclaim{'+name+'}{macro}{'+val+'}{'+unit+'}{'+scope+'}}')
    def claim(name,r,ref,pct=True):
        macro(name,f'{100*r["mean"]:.1f}' if pct else str(r['mean']),'percent' if pct else 'unit','conditional',ref)
    for k,nm in zip(cells,['GermanLR','GermanRF','ACSLR','ACSRF','PimaLR','PimaRF'],strict=True):
        for lab,rr in [('Low',row(k,'C1','top1')),('Joint',grid(k,'joint','kernel',64)),('Gain',row(k,'C2','delta_256_64')),
                       ('Wrong',row(k,'C4','wrong_cond')),('Alt',row(k,'C5','alternate_change'))]:
            claim(nm+lab,rr,f'results/estimates.csv:{k}/{rr.contrast}/{rr.metric}/{rr.method if isinstance(rr.method,str) else "all"}/{rr.budget}')
    ag=a[(a.contrast=='grid')&(a.method=='kernel')&(a.budget==64)&(a.metric=='agree_minus_top1')]
    maxag=ag.loc[ag['mean'].idxmax()]; claim('MaxOveragreement',maxag,f'results/estimates.csv:{maxag.cell}/grid/agree_minus_top1/kernel/64')
    failures=int(round(N*R*(1-a[(a.contrast=='grid')&(a.metric=='available')]['mean']).sum()));
    macro('RunFailures',str(failures),'runs','all','results/estimates.csv:grid/available')
    macro('TotalRuns',f'{len(cells)*len(CAPS)*len(METHODS)*N*R:,}','runs','all','results/expected.json')
    macro('TotalCPU',f'{sum(x["process_cpu_s"] for x in meta)/60:.1f}','minutes','six completed cells','results/meta.json:process_cpu_s')
    maxerror=max(x['reference_maxerror'] for x in meta)
    macro('OracleError',f'{maxerror:.2e}','probability','reference','results/meta.json:reference_maxerror')
    macro('DrawN',str(N),'draws','per cell','results/design.json')
    macro('RepeatR',str(R),'runs','per draw','results/expected.json')
    macro('GermanRFLevJoint',f'{100*grid("german-rf","joint","leverage",64)["mean"]:.1f}','percent','conditional','results/estimates.csv:german-rf/grid/joint/leverage/64')
    macro('PimaParityMiss',str(int((~native[native.dataset=="pima"].parity_ok).sum())),'cases','native validation','results/native-tree.json:pima/parity_ok')
    ex=examples[0]; macro('ExampleDraw',str(ex['draw']),'draw','worked trace','results/examples.json:first')
    (GEN/'numbers.tex').write_text('\n'.join(mf)+'\n')
    pd.DataFrame(macrows).to_csv(AUD/'numbers.csv',index=False)
    (AUD/'number-sites.json').write_text(json.dumps(dict(exports=['audit/numbers.csv'],sites=sites),indent=2))
    plt.rcParams.update({'font.size':10,'pdf.fonttype':42,'pdf.compression':6})
    fig, axs=plt.subplots(2,3,figsize=(8.2,4),sharex=True,sharey=True)
    offsets=(-.055,0.,.055); marks=['o','s','^']; panels=[]; rendered=[]
    for ax,k in zip(axs.ravel(),cells,strict=True):
        tics=np.log2(CAPS)-6; ax.axhline(90,color='0.45',linestyle=':',lw=.9,zorder=0)
        try_offset=dict(zip(METHODS,offsets))
        panel=dict(id=k,axis=dict(x=dict(scale='linear',min=-.26,max=4.26,unit='log2(cap/64)'),y=dict(scale='linear',min=89,max=100.7,unit='percent')),marks=[])
        seen=[]; labels=[]
        for ai,method in enumerate(METHODS):
            rr=[grid(k,'top1',method,b) for b in CAPS]; point=np.array([q['mean'] for q in rr])*100
            lo=np.array([q.lo for q in rr])*100; hi=np.array([q.hi for q in rr])*100
            xs=tics+offsets[ai]
            ax.plot(xs,point,marker=marks[ai],linestyle=['-','--','-.'][ai],color=PALETTE[ai],lw=1.2,ms=4,label=A[method])
            for x,y,l,h,b,r in zip(xs,point,lo,hi,CAPS,rr,strict=True):
                line=ax.vlines(x,l,h,color=PALETTE[ai],lw=1,alpha=.7)
                mk=dict(id=f'{method}-{b}',planned=N,eligible=N,attempted=N,used=N,unit='draw',series=method,slice=k,
                        layer='observed',events=None,x=float(x),y=float(y),lo=float(l),hi=float(h),uncertainty='ci',method=f'pointwise 95% {r.ci}',display='main')
                panel['marks'].append(mk)
                seg=line.get_segments()[0][:,1]; seen.append(dict(mk,lo=float(seg[0]),hi=float(seg[1])))
                labels.append({col:mk[col] for col in ('id','planned','eligible','attempted','used','unit','series','slice','layer','events','uncertainty','method','display')})
        panels.append(panel); rendered.append(dict(panel,marks=seen,caption=labels))
        ax.set(title=title(k),ylim=(89,100.7),xlim=(-.26,4.26),xticks=tics,xticklabels=CAPS,yticks=[90,92,94,96,98,100]); ax.grid(alpha=.15,axis='y')
    handles,labels=axs[0,0].get_legend_handles_labels()
    fig.legend(handles,labels,ncol=3,loc='upper center',frameon=False,bbox_to_anchor=(.52,1.005))
    fig.supxlabel('Coalition evaluation cap',y=.035); fig.supylabel('Signed top feature match (%)',x=.008)
    fig.subplots_adjust(left=.085,right=.989,top=.88,bottom=.16,wspace=.15,hspace=.33)
    fig.savefig(GEN/'accuracy.pdf',metadata={'CreationDate':None}); plt.close(fig)
    for nm,ss in [('expected',panels),('rendered',rendered)]: (AUD/f'accuracy-{nm}.json').write_text(json.dumps({'panels':ss},indent=2))
    ex=examples[0]
    vals=np.array([ex['exact'],*ex['repeats']]); ix=list(dict.fromkeys([*np.argmax(np.abs(vals),axis=1),*np.argsort(-np.abs(vals[0]),kind='stable')[:4]]))
    fig,ax=plt.subplots(figsize=(7.5,2.24),layout='constrained'); ww=.24; x=np.arange(len(ix))
    for j,y in enumerate(vals[:,ix]):
        xx=x+(j-1)*ww
        ax.bar(xx,y,ww,color=PALETTE[j],hatch=['','//','..'][j],label=['Exact','Kernel run A','Kernel run B'][j])
        best=int(np.argmax(np.abs(y)))
        ax.plot(xx[best],y[best],marker='*',color='black',markersize=5,clip_on=False,zorder=4)
    ax.set_xticks(x,labels=[ex['feature_names'][i].replace('_',' ') for i in ix]); ax.axhline(0,color='.3',lw=.6)
    ax.set_ylabel('Probability attribution'); ax.legend(frameon=False,ncol=3,loc='lower center',bbox_to_anchor=(.5,1.00))
    fig.savefig(GEN/'example.pdf',metadata={'CreationDate':None}); plt.close(fig)
    print('Rendered exhibits; first wrong-agreement example:',ex['cell'],ex['draw'],ex['first_repeat'])


if __name__=='__main__':
    main()
