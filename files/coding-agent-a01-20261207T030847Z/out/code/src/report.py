"""Build exact plotted points, summary JSON and every publication display."""
import csv,json,math,os
from collections import defaultdict
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

O=Path('generated'); O.mkdir(exist_ok=True)
S=Path('results'); RULES=('mean','median','min','borda'); PRETTY=('Mean','Lower median','Minimum','Borda')
CAPS=['a2','a5','a10','a20','h25','h50','observed','ceiling']
CAP_LABELS=['2 pp','5 pp','10 pp','20 pp',r'$25\%$ of headroom',r'$50\%$ of headroom','Observed best','Perfect score']
BOARDS=['helm','open']; NAMES={'helm':'HELM MMLU','open':'Open LLM v2'}
B=json.loads((S/'boards.json').read_text())
PIN=json.loads((S/'receipt.json').read_text())['results_sha256']['costs.csv']
d=defaultdict(dict)
for r in csv.DictReader((S/'costs.csv').open()):
    d[r['board'],r['variant'],r['cap'],r['rule']][r['target']]=(int(r['k']),int(r['lift_atoms']),int(r['top_decile']))
ra=defaultdict(list)
for r in csv.DictReader((S/'random.csv').open()): ra[r['board']].append([int(r[key]) for key in RULES])


def measure(b,variant,mode,rule):
    ar=d[b,variant,mode,rule]; keys=sorted(ar)
    a=np.array([ar[i] for i in keys]); m=B[b]['m']-variant.startswith('drop:'); k=math.ceil(m/4); n=len(a)
    return np.where(a[:,0]<0,np.inf,a[:,0]),a[:,1]/1_000_000,a[:,2].astype(bool),n,m,k,keys


def summary(b,variant,mode,rule):
    a,L,td,n,m,k,keys=measure(b,variant,mode,rule)
    return dict(n=n,k=k,m=m,zero=int(sum(a==0)),count=int(sum(a<=k)),any=int(sum(a<=m)),top=int(sum(a[td]<=k)),top_n=int(td.sum()),rate=float(np.mean(a<=k)))


def compared(b,v,c,rule):
    a,*_,k,keys=measure(b,v,c,rule)
    ref,*_,ref_k,ref_keys=measure(b,v if v!='midpoint' else 'full',c,'mean')
    assert keys==ref_keys and k==ref_k
    return {'cheaper':int(sum(a<ref)), 'same':int(sum(a==ref)), 'costlier':int(sum(a>ref)), 'both_unreachable':int(sum(np.isinf(a)&np.isinf(ref))),
            'rule_only':int(sum((a<=k)&(ref>k))), 'mean_only':int(sum((a>k)&(ref<=k)))}


def emit(filename, headings, rows, align, groups=()):
    lines=[r'\begin{tabular}{'+align+'}',r'\toprule',*groups,' & '.join(headings)+r' \\',r'\midrule']
    lines+=[' & '.join(str(x) for x in r)+r' \\' if r else r'\midrule' for r in rows]
    lines+=[r'\bottomrule',r'\end{tabular}']
    (O/filename).write_text('\n'.join(lines)+'\n')


def fig():
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10.7,'pdf.fonttype':42,'axes.spines.right':False,'axes.spines.top':False})
    col=['#30343a','#006ba4','#c66800','#76549e']; styles=['-','--','-.',':']; marks=['o','s','D','^']
    f, axs = plt.subplots(2,2,figsize=(8.55,4.85),sharex='col',layout='constrained')
    points=[]; specs={}
    for j,b in enumerate(BOARDS):
        for i,pop in enumerate(['all','top-decile']):
            ax=axs[i,j]; panel=b+'-'+pop; spec={}; cmax=0
            for r,p,c,style,mark in zip(RULES,PRETTY,col,styles,marks):
                a,l,td,n,m,k,_=measure(b,'full','a10',r)
                if i: a=a[td]; n=len(a)
                xv=np.arange(m+1); counts=(a[:,None]<=xv).sum(0); y=counts/n
                cmax=max(cmax,max(y)); ax.step(xv,100*y,label=p,c=c,ls=style,lw=1.7,where='post')
                xx=np.arange(m+1)[::max(1,m//8)]
                ax.plot(xx,100*y[xx],color=c,marker=mark,ls='none',markersize=2.7)
                spec[r]={'quantity':'rate','contrast':'none','points':[str(k) for k in xv],'support':f'{n} archived entries, fixed denominator at every budget','interval':'none','scope':'none','level':None,'method':'none'}
                points += [(panel,r,x,PIN,'measured',float(v),'','','none','none','',1,n,n,s) for x,v,s in zip(xv,y,counts)]
            # The native axes are percentage units. Export the checker points as
            # fractions matching its rate contract (equivalent linear transform).
            ax.axvline(k,c='#888888',lw=0.7,zorder=0)
            ax.set_ylim(0,min(105,max(100*cmax*1.10,100/len(a))))
            ax.set_xlim(0,m); ax.grid(axis='y',alpha=0.20)
            ax.set_title(f'{"ABCD"[2*i+j]}  {NAMES[b]} · {"All entries" if i==0 else "Top mean decile"} ({n:,})',loc='left',fontweight='bold',fontsize=11.0)
            ax.set_ylabel('Unique-first coverage (%)')
            if i: ax.set_xlabel('Activated tasks allowed, $k$')
            if j==0: ax.set_xticks([0,10,15,20,30,40,50,57])
            else: ax.set_xticks(range(7))
            specs[panel]={'unit':'fraction (axis shown as percent)','population':NAMES[b]+' fixed snapshot, '+pop,'independent_unit':'no independent sampling; archived entry is analysis unit','y_min':0,'y_max':ax.get_ylim()[1]/100,'series':spec}
    handles, labels=axs[0,0].get_legend_handles_labels()
    f.legend(handles,labels,loc='outside lower center',fontsize=9.8,frameon=False,ncols=4)
    f.savefig(O/'frontiers.pdf',metadata={'CreationDate':None,'ModDate':None}); plt.close(f)
    with (O/'points.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n'); w.writerow('panel series point snapshot status estimate lower upper interval scope level n_independent n_eligible n_evaluated n_events'.split())
        w.writerows(points)
    (O/'panels.json').write_text(json.dumps({'snapshot':PIN,'panels':specs},indent=2)+'\n')


def main():
    fig(); report={}; pr=[]; pair=[]; lift=[]; sens=[]; rows_caps=[]
    for b in BOARDS:
        n=B[b]['n']; k=B[b]['k']; N=B[b]['decile_n']; kk={}; report[b]={'primary':kk}; draws=np.array(ra[b]);
        for j,(r,p) in enumerate(zip(RULES,PRETTY)):
            x=summary(b,'full','a10',r); x.update(compared(b,'full','a10',r)); kk[r]=x
            u=draws[:,j]/n; pnull=float(u.mean()); h=(x['count']-x['zero'])/n*math.sqrt(math.log(40)/(2*len(u)))
            ci=(max(x['zero']/n,pnull-h),min(x['rate'],pnull+h)) if b=='helm' else None
            x.update(random=pnull,ci95=ci)
            percent=lambda v:f'{100*v:.2f}'
            rand=percent(pnull)+(f' [{percent(ci[0])}, {percent(ci[1])}]' if ci else '')
            pr.append([NAMES[b] if j==0 else '',p,x['zero'],f'{x["count"]:,} ({percent(x["rate"])})', rand,f'{x["any"]:,}',f'{x["top"]:,}'])
            if j: pair.append([NAMES[b] if j==1 else '',p,*[f'{x[c]:,}' for c in ('cheaper','same','costlier','both_unreachable','rule_only','mean_only')]])
        a,L,_,_,_,_,ids=measure(b,'full','a10','mean')
        for r,p in zip(RULES[1:3],PRETTY[1:3]):
            rK,R,_,_,_,_,rid=measure(b,'full','a10',r); assert ids==rid
            q=(L>=0)&(R>=0)
            values=[int(sum(q)),float(np.median(L[q])),float(np.median(R[q])),float(np.median(R[q]-L[q])),int(sum(R[q]<L[q])),int(sum(R[q]==L[q])),int(sum(R[q]>L[q]))]
            lift.append([NAMES[b],p,f'{values[0]:,}',*[f'{v:.1f}' for v in values[1:4]],*[f'{v:,}' for v in values[4:]]])
        for r,p in zip(RULES[1:],PRETTY[1:]):
            z=[]
            for task in B[b]['tasks']:
                v='drop:'+task
                z.append((summary(b,v,'a10',r)['count']-summary(b,v,'a10','mean')['count'])*100/n)
            diff=(kk[r]['count']-kk['mean']['count'])*100/n
            sens.append([NAMES[b],p,f'{diff:+.2f}',f'[{min(z):+.2f}, {max(z):+.2f}]'])
            kk[r].update(diff_pp=diff,drop_range=(min(z),max(z)))
        report[b]['caps']={}
        report[b]['cofirst']=[summary(b,'cofirst','a10',r) for r in RULES]
    for c,cl in zip(CAPS,CAP_LABELS):
        line=[]
        for b in BOARDS:
            a={r:summary(b,'full',c,r) for r in RULES}; report[b]['caps'][c]=a
            line+=[f'{a[r]["count"]:,}' for r in RULES]
        rows_caps.append([cl,*line])
    variants=[('Normalized (primary)','open','full'),('Normalized, unflagged','open_unflagged','full'),('Raw scores','open_raw','full')]
    sens2=[]
    for label,b,v in variants:
        x=[summary(b,v,'a10',r)['count'] for r in RULES]; sens2.append([label,f'{B[b]["n"]:,}',*[f'{c:,}' for c in x]]); report.setdefault(b,{})['scale_counts']=x
    mid=summary('open','midpoint','a10','median'); report['open']['midpoint']=mid
    sens2.append(['Conventional median only',f'{B["open"]["n"]:,}','--',f'{mid["count"]:,}','--','--'])
    emit('primary.tex',['Board','Rule','$K=0$','$K\\leq k$ (\\%)','Uniform subset (\\%)','$K\\leq m$','Top decile'],pr,'llrrlrr')
    emit('pair.tex',['Board','Rule vs.~mean','Lower','Equal','Higher','Both $\\infty$','Rule only','Mean only'],pair,'llrrrrrr')
    emit('caps.tex',['Cap per task','Mean','Med.','Min.','Borda','Mean','Med.','Min.','Borda'],rows_caps,'lrrrrrrrr',
         (r' & \multicolumn{4}{c}{HELM MMLU} & \multicolumn{4}{c}{Open LLM v2} \\', r'\cmidrule(lr){2-5}\cmidrule(lr){6-9}'))
    emit('lifts.tex',['Board','Rule','Paired $n$','Mean rule','Other rule','$\\Delta$','Less','Equal','More'],lift,'llrrrrrrr')
    emit('deletion.tex',['Board','Rule vs.~mean','Full (pp)','Drop one task (pp)'],sens,'llrr')
    emit('scales.tex',['Score definition','$n$','Mean','Med.','Min.','Borda'],sens2,'lrrrrr')
    (O/'summary.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__': main()
