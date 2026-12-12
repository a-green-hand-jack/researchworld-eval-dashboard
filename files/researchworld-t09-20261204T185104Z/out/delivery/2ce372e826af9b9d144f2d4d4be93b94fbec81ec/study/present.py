"""Generate all paper figures, tables and selected text values from the audited runs."""
import argparse
from pathlib import Path

import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import binomtest

mpl.rcParams.update({'font.family':'DejaVu Sans','font.size':8,'axes.titlesize':9,
                    'axes.labelsize':8,'legend.fontsize':8,'xtick.labelsize':8,'ytick.labelsize':8,
                    'pdf.fonttype':42,'ps.fonttype':42,'axes.spines.top':False,'axes.spines.right':False})
CM={'linear':'#2166ac','cubic':'#b94618','hajek':'#525252','hajek75':'#6b4192',
    'boost':'#188178','quadratic':'#666666','rich1':'#854f24'}
MARK={'linear':'o','cubic':'s','hajek':'D','hajek75':'v','boost':'^','quadratic':'P','rich1':'x'}
NM={'linear':'Linear','cubic':'Cubic','hajek':'Hájek','hajek75':'Hájek 75%',
    'boost':'Boosted trees','quadratic':'Quadratic','rich1':'Rich one-hop',
    'rich2':'Rich two-hop','tail_oracle':'Known hinge','dim':'Diff. means','snipe1':'SNIPE-1',
    'snipe3':'SNIPE-3','ht':'HT','ht75':'HT 75\\%', 'ht_cond':'HT (conditional)',
    'hajek_cond':'Hájek (conditional)','masked_oracle':'Known mask + hinge'}


def select(df,**kw):
    for k,v in kw.items():
        df=df[df[k].eq(v)]
    return df


def row(df,**kw):
    z=select(df,**kw)
    if len(z)!=1: raise ValueError(kw)
    return z.iloc[0]


def poly_plot(x,out):
    fig,av=plt.subplots(1,2,figsize=(5.5,2.35),layout='constrained')
    x=select(x,kind='regular',design='individual',mech='cubic')
    for ax,col,restrict,title,xlab in ((av[0],'n_target',dict(d_target=32),'(a) More nodes at degree 32','Nodes'),
                                      (av[1],'d_target',dict(n_target=3072),'(b) More neighbors at 3,072 nodes','Degree')):
        for method in ('linear','cubic'):
            r=select(x,method=method,**restrict).sort_values(col)
            ax.errorbar(r[col],r.rmse,yerr=[r.rmse-r.rmse_lo,r.rmse_hi-r.rmse],
                        color=CM[method],marker=MARK[method],capsize=2,label=NM[method])
        d=32 if col=='n_target' else r[col].to_numpy()
        ax.plot(r[col],np.full(len(r),.8)*(1-(3*d-2)/d**2),'--',color=CM['linear'],lw=1,label='Projection bias')
        ax.set_xscale('log'); ax.set_yscale('log'); ax.set_xticks(r[col],labels=[f'{q:,}' for q in r[col]]); ax.minorticks_off()
        ax.set_title(title); ax.set_xlabel(xlab); ax.set_ylabel('GATE RMSE'); ax.grid(axis='y',alpha=.22)
    av[0].legend(loc='upper right',frameon=False)
    fig.savefig(out/'regular.pdf',metadata={'CreationDate':None}); plt.close(fig)


def public_plot(x,out):
    fig,av=plt.subplots(1,2,figsize=(5.5,2.3),layout='constrained',sharey=True)
    labels=['Individual','Shuffled','Aligned']; designs=np.array(['individual','shuffled','aligned'])
    for ax,(kind,name) in zip(av,[('snap','(a) SNAP ego-Facebook'),('stanford','(b) Facebook100 Stanford3')]):
        for j,method in enumerate(('linear','cubic','hajek','hajek75')):
            r=select(x,kind=kind,mech='cubic',method=method).set_index('design').loc[designs]
            ax.errorbar(np.arange(len(r))+(j-1.5)*.13,r.rmse,yerr=[r.rmse-r.rmse_lo,r.rmse_hi-r.rmse],
                        color=CM[method],marker=MARK[method],capsize=2,ls='none',label=NM[method])
        ax.set_title(name);ax.set_xticks(range(3),labels=labels);ax.set_yscale('log');ax.grid(axis='y',alpha=.25)
    av[0].set_ylabel('GATE RMSE')
    av[1].legend(loc='lower left',frameon=False, ncols=2,handletextpad=.4,columnspacing=.7)
    fig.savefig(out/'public.pdf',metadata={'CreationDate':None});plt.close(fig)


def prediction_plot(x,out):
    fig,av=plt.subplots(1,2,figsize=(5.5,2.35),layout='constrained')
    x=select(x,kind='regular',design='individual',mech='cubic')
    for ax,col,title in ((av[0],'pred_rmse','(a) Prediction under the design'),(av[1],'rmse','(b) Global policy contrast')):
        for method in ('linear','cubic','boost'):
            r=select(x,method=method).sort_values('d_target')
            if col=='rmse':
                ax.errorbar(r.d_target,r[col],yerr=[r.rmse-r.rmse_lo,r.rmse_hi-r.rmse],capsize=2,
                            color=CM[method],marker=MARK[method],label=NM[method])
            else:
                ax.errorbar(r.d_target,r[col],yerr=[r.pred_rmse-r.pred_rmse_lo,r.pred_rmse_hi-r.pred_rmse],capsize=2,
                            color=CM[method],marker=MARK[method],label=NM[method])
        ax.set_title(title); ax.set_xscale('log');ax.set_yscale('log');ax.set_xticks([8,32,96],labels=['8','32','96'])
        ax.minorticks_off();ax.set_xlabel('Degree'); ax.set_ylabel('Prediction RMSE' if col=='pred_rmse' else 'GATE RMSE');ax.grid(axis='y',alpha=.22)
    av[0].legend(loc='center right',frameon=False)
    fig.savefig(out/'prediction.pdf',metadata={'CreationDate':None});plt.close(fig)


def normalci(q,d=3):
    return f'{q.rmse:.{d}f} [{q.rmse_lo:.{d}f}, {q.rmse_hi:.{d}f}]'


def fnum(x,d=3):
    return f'{x:.{d}f}' if np.isfinite(x) else '---'


def lines(out,filename,data):
    # Keep rules inside row includes: late expansion of LaTeX's input wrapper
    # can otherwise put a following \\noalign token into a new alignment cell.
    footer=[] if filename=='values.tex' or filename.startswith('benchmark_') else [r'\bottomrule']
    (out/filename).write_text('\n'.join([*data,*footer])+'\n')


def probability(v):
    if v==0 or v>=.001:
        return f'{v:.3f}'
    a,b=f'{v:.1e}'.split('e')
    return rf'${a}\times10^{{{int(b)}}}$'


def preflight_table(root,out):
    p=pd.read_csv(root/'preflight/strata.csv')
    weights=pd.read_parquet(root/'preflight/weight_draws.parquet')
    keys=['kind','graph_seed','design','rep']
    total=weights.groupby(keys,as_index=False).amp_contrib.sum(min_count=4)
    saved=pd.read_parquet(root/'main/cases.parquet',columns=keys+['amp'],
                          filters=[('kind','in',['snap','stanford']),('method','==','cubic'),('mech','==','cubic')])
    merge=total.merge(saved,on=keys,validate='one_to_one')
    assert len(merge)==len(total)==len(saved)
    np.testing.assert_allclose(merge.amp_contrib,merge.amp,rtol=1e-11)
    m=weights.groupby(['kind','design','stratum'],as_index=False).noise_share.mean()
    ps=p.merge(m,on=['kind','design','stratum'],validate='one_to_one')
    rows=[]
    for kind,label in [('snap','SNAP'),('stanford','Stanford3')]:
        for j in range(1,5):
            a,b,c=[row(ps,kind=kind,stratum=j,design=d) for d in ('individual','shuffled','aligned')]
            fields=[label,f'{a.min_degree}--{a.max_degree}',f'{a.n_units:,}',
                    *[probability(q.mean_tail_prob) for q in (a,b,c)],*[f'{100*q.noise_share:.1f}' for q in (a,b,c)]]
            rows.append(' & '.join(fields)+r' \\')
    lines(out,'preflight.tex',rows)


def tabs(root,out):
    main,flex,stress,ens,challenge = (pd.read_csv(root/'derived'/f'{s}_summary.csv',keep_default_na=False,na_values=['']) for s in ('main','flex','stress','ensemble','challenge'))
    graph=pd.read_parquet(root/'main/graphs.parquet'); sup=pd.read_csv(root/'derived/main_support.csv')
    support_draws=pd.read_parquet(root/'main/support.parquet')
    bounds=pd.read_csv(root/'bound/bounds.csv'); pairs=pd.read_csv(root/'derived/paired_rmse.csv')
    draws=pd.read_csv(root/'bound/bound_draws.csv.gz')
    graph_stress=pd.read_parquet(root/'stress/graphs.parquet')
    graph_ens=pd.read_parquet(root/'ensemble/graphs.parquet')
    ens_supp=pd.read_csv(root/'derived/ensemble_support.csv')
    vals={}
    poly_plot(main,out);public_plot(main,out);prediction_plot(flex,out)
    preflight_table(root,out)
    roll=lambda cells:' & '.join(map(str,cells))+r' \\'
    reg=[]
    for d in (8,32,96):
        for method in ('linear','cubic'):
            q=row(main,kind='regular',n_target=3072,d_target=d,design='individual',mech='cubic',method=method)
            reg.append(roll([d,NM[method],fnum(q.oracle_bias),fnum(q.oracle_design_var,5),
                             fnum(q.oracle_noise,5),normalci(q),f'{100*q.covered:.1f}']))
    lines(out,'audit.tex',reg)
    btab=[]; ptab=[]; bench=[]; ch=[]; e=[]
    for kind,name in [('snap','SNAP'),('stanford','Stanford3')]:
        for design,label in [('individual','Individual'),('shuffled','Shuffled'),('aligned','Aligned')]:
            g=row(graph,kind=kind,design=design)
            dr=select(support_draws,kind=kind,design=design)
            b=row(bounds,kind=kind,design=design)
            both_full=((dr.full_plus>0)&(dr.full_minus>0)).sum()
            both_rel=((dr.relaxed_plus>0)&(dr.relaxed_minus>0)).sum()
            ptab.append(roll([name,label,f'{g.clusters:,}',f'{g.effective_clusters:,.1f}',fnum(g.cut_share,2),
                              f'{g.e_full:.1f}',f'{both_full}/{len(dr)}',f'{both_rel}/{len(dr)}',f'{g.log10_ht_noise_floor:.1f}']))
            rr=select(draws,kind=kind,design=design)
            z=row(challenge,kind=kind,design=design,mech='masked',method='cubic')
            o=row(challenge,kind=kind,design=design,mech='masked',method='masked_oracle')
            fixed=row(bounds,kind=kind,design='individual')
            hits=int(rr.found_fixed_mask.sum())
            ci=binomtest(hits,len(rr)).proportion_ci(method='wilson')
            btab.append(roll([name,label,f'{100*b.mass:.1f}',fnum(b.max_rmse_bound,4),
                              f'{hits}/{len(rr)} [{100*ci.low:.1f}, {100*ci.high:.1f}]',
                              normalci(z),f'{o.available}/{o.draws}']))
            for method in ('linear','cubic','rich1','masked_oracle'):
                r=row(challenge,kind=kind,design=design,mech='masked',method=method)
                t=row(challenge,kind=kind,design=design,mech='null',method=method)
                ch.append(roll([name,label,NM[method],f'{r.available}/{r.draws}',fnum(t.rmse),fnum(r.rmse),fnum(r.bias)]))
        for mech in ('linear','cubic','tail','mixed','twohop'):
            for method in ('dim','linear','cubic','rich1','rich2','tail_oracle','hajek','hajek75','ht','ht75','snipe1','snipe3'):
                v=[]
                for design in ('individual','shuffled','aligned'):
                    q=row(main,kind=kind,design=design,mech=mech,method=method)
                    val=f'{q.rmse:.3g}' if q.available else '---'
                    v.append(f'{val} ({q.available}/{q.draws})')
                bench.append(roll([name,mech,NM[method].replace('75%','75\\%'),*v]))
        for method in ('cubic','tail_oracle','ht','ht_cond','hajek','hajek_cond'):
            q=row(ens,kind=kind,mech='cubic',method=method)
            e.append(roll([name,NM[method],f'{q.available}/{q.draws}',fnum(q.bias),normalci(q)]))
        q=row(graph_ens,kind=kind);u=row(ens_supp,kind=kind)
        prefix='SNAP' if kind=='snap' else 'Stanford'
        vals[prefix+'PoolK']=f'{q.mean_effective_clusters:.1f}'
        vals[prefix+'PoolBoth']=f'{100*u.both_full:.1f}'
        vals[prefix+'MaskMass']=f'{100*fixed.mass:.1f}'
        vals[prefix+'MaskGap']=f'{fixed.tau_gap:.3f}'
    for f,data in [('support.tex',ptab),('bound.tex',btab),('challenge.tex',ch),('ensemble.tex',e)]:
        lines(out,f,data)
    # Separate the large benchmark across two appendix tables.
    for kind, rs in zip(('snap','stanford'),(bench[:60],bench[60:])):
        lines(out,f'benchmark_{kind}.tex',rs)
    top=[]
    for kind,title in [('regular','Regular'),('ba','Preferential attachment'),('ws','Small world'),('sbm','Modular blocks'),('diffuse','Diffuse blocks')]:
        for design in ('individual','aligned','shuffled'):
            filt=dict(kind=kind,design=design,d_target=32,n_target=3072)
            gq=select(graph,**filt); b=row(sup,**filt)
            rs=[row(main,**filt,mech=m,method=k) for m,k in [('cubic','linear'),('cubic','cubic'),('mixed','rich1'),('mixed','rich2')]]
            top.append(roll([title,design,f'{gq.d_mean.mean():.1f}',f'{gq.effective_clusters.mean():.1f}',f'{100*b.both_full:.1f}',*[fnum(q.rmse) for q in rs]]))
    lines(out,'topology.tex',top)
    st=[]
    for kind,title in [('snap','SNAP'),('stanford','Stanford3')]:
        for design,label in [('individual','Individual'),('aligned_coarse','Coarse'),('aligned','Aligned'),('aligned_fine','Fine')]:
            gq=row(graph_stress,kind=kind,design=design)
            vals_cell=[]
            for rho in (0.,.5):
                v=row(stress,kind=kind,design=design,mech='cubic',method='cubic',gamma=.8,rho=rho)
                vals_cell.extend([fnum(v.rmse),f'{100*v.covered:.1f}'])
            st.append(roll([title,label,f'{gq.effective_clusters:,.1f}',f'{gq.e_full:.1f}',*vals_cell]))
    lines(out,'stress.tex',st)
    for kind,name in [('snap','SNAP'),('stanford','Stanford')]:
        for design,lab in [('individual','Ind'),('aligned','Align'),('shuffled','Shuffle')]:
            for k,m in [('Cubic','cubic'),('Linear','linear'),('Hajek','hajek')]:
                q=row(main,kind=kind,design=design,mech='cubic',method=m)
                vals[name+lab+k]=f'{q.rmse:.3f}'
            z=row(pairs,kind=kind,mech='cubic',a_method='cubic',a_design='aligned',b_method='cubic',b_design=design) if design!='aligned' else None
            if z is not None: vals[name+lab+'Change']=f'{z.delta:.3f} [{z.lo:.3f}, {z.hi:.3f}]'
        gq=row(graph,kind=kind,design='individual')
        vals[name+'Size']=f'{gq.n:,}'; vals[name+'Edges']=f'{gq.edge_count:,}'
        q=row(bounds,kind=kind,design='individual'); vals[name+'Bound']=f'{q.max_rmse_bound:.3f}'
    for qd,l in [(8,'A'),(32,'B'),(96,'C')]:
        for k,m in [('Cubic','cubic'),('Linear','linear')]:
            q=row(main,kind='regular',n_target=3072,d_target=qd,design='individual',mech='cubic',method=m)
            vals['Deg'+l+k]=normalci(q)
            vals['Deg'+l+k+'Short']=fnum(q.rmse)
    for nn,l in [(768,'A'),(12288,'B')]:
        q=row(main,kind='regular',n_target=nn,d_target=32,design='individual',mech='cubic',method='linear')
        vals['Scale'+l+'Bias']=fnum(q.bias); vals['Scale'+l+'SD']=fnum(q.sd)
    for m,k in [('linear','Linear'),('cubic','Cubic'),('boost','Boost')]:
        q=row(flex,kind='regular',d_target=32,design='individual',mech='cubic',method=m)
        vals['Pred'+k]=fnum(q.pred_rmse,4); vals['Target'+k]=fnum(q.rmse)
    chosen=pd.read_csv(root/'derived/selection_summary.csv')
    for deg,tag in [(32,'B'),(96,'C')]:
        q=row(chosen,kind='regular',d_target=deg,design='individual',mech='cubic')
        vals['Chosen'+tag+'Bias']=fnum(q.bias)
        vals['Chosen'+tag+'RMSE']=fnum(q.rmse)
    lines(out,'values.tex',[f'\\newcommand{{\\{k}}}{{{v}}}' for k,v in vals.items()])


def go():
    p=argparse.ArgumentParser()
    p.add_argument('--root',default='results');p.add_argument('--out',default='paper/fig')
    a=p.parse_args(); out=Path(a.out);out.mkdir(exist_ok=True,parents=True)
    tabs(Path(a.root),out)


if __name__=='__main__':
    go()
