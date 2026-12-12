"""Validate block shards, reduce paired estimands, and generate every paper exhibit."""
import argparse
import csv
from collections import defaultdict
import json
from pathlib import Path

from experiment import BLOCKS, TEST, design, fingerprint, read_shard
import numpy as np
from scipy.stats import beta, binom, betabinom, t
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
plt.rcParams.update({'font.size':9.4,'axes.spines.top':False,'axes.spines.right':False,
                     'pdf.fonttype':42,'savefig.bbox':'tight','savefig.pad_inches':.04})
BLUE, ORANGE, PURPLE = '#1673a3', '#bc502c', '#6f4188'
METRICS = ('coverage','gaussian','dirichlet','whole')
LABELS = {'tv':'TV', 'hel':'Hellinger', 'raw_full':'Raw full', 'hel_full':'Hellinger full',
          'ilr_ball':'ILR ball', 'ilr_scalar':'ILR scalar', 'ilr_global':'ILR global',
          'ilr_full':'ILR full', 'probe_lr':'Probe LR', 'ilr_smooth':'ILR full (.01)'}


def csvout(path, keys, rows):
    with path.open('w',newline='') as f:
        w=csv.writer(f); w.writerow(keys); w.writerows(rows)


def dump(path, x):
    path.write_text(json.dumps(x, indent=2, allow_nan=False)+'\n')


def interval(x):
    x=np.array(x,dtype=float)
    y=float(x.mean()); d=float(t.ppf(.975,len(x)-1)*x.std(ddof=1)/np.sqrt(len(x)))
    return y,y-d,y+d


def binary_interval(x):
    n = len(x)
    k = int(np.sum(x)/100)
    return 100*k/n, (100*float(beta.ppf(.025,k,n+1-k)) if k else 0.), (100*float(beta.ppf(.975,k+1,n-k)) if k<n else 100.)


def rank_law(p, n):
    count = np.arange(n+1)
    mass = binom.pmf(count,n,p)
    k = (9*(count+1)+9)//10
    infinite = k>count
    return mass, k, infinite


def load(root):
    A, support, slices = defaultdict(list), defaultdict(list), {}
    K = ['coverage','gaussian','dirichlet','whole','threshold']
    expected = json.loads((root/'plan.json').read_text())
    fp = fingerprint()
    assert expected['fp'] == fp and expected['phase'] == 0 and expected['nblocks'] == BLOCKS
    assert set(root.glob('[0-9]*.json')) == {root/f'{b:03}.json' for b in range(BLOCKS)}
    for b in range(BLOCKS):
        for x in read_shard(root/f'{b:03}.json',b,0,fp)['cells']:
            c = x['cell']
            support[c].append([x['train1'],x['cal1'],*x['zero']])
            if x['slice']:
                slices[c] = x['slice']
            for m,a,g,*vals in x['data']:
                for k,v in zip(K, vals, strict=True):
                    A[c,m,a,g,k].append(v)
                if x['slice'] and g == 1 and a == 'G' and m in ('ilr_full','ilr_global'):
                    slices[c][m] = vals[-1]
    B = {k: np.asarray(v) for k,v in A.items()}
    for c in design():
        for k in list(B):
            if k[0] != c.id or k[3] != 0 or k[4] == 'threshold':
                continue
            p = .6 if c.shift else c.p
            B[k[:3]+('all',k[4])] = (1-p)*B[k]+p*B[k[:3]+(1,k[4])]
    return B, {k:np.array(v) for k,v in support.items()}, slices


def rate(B,c,m,a,g,k):
    return B[c,m,a,g,k] * (100. if k=='whole' else 100./TEST)


def figure_slices(out,slices):
    f, axs=plt.subplots(1,2,figsize=(6.4,2.73),sharex=True,sharey=True,layout='constrained')
    theta=np.linspace(0,2*np.pi,481)
    unit=np.array([np.cos(theta),np.sin(theta)])
    for ax,(r,name) in zip(axs, enumerate(('Aligned','Rotated')), strict=True):
        d=slices[f'ln6-r{r}s0-n799']
        ax.scatter(*np.array(d['points']).T,s=8,color='0.50',alpha=.50,edgecolors='none',rasterized=False)
        for suffix,m,style,color in [('pool','ilr_global','--',ORANGE),('local','ilr_full','-',BLUE)]:
            v,U = np.linalg.eigh(np.asarray(d['prec_'+suffix])); xy=U@((np.sqrt(d[m]/v))[:,None]*unit)
            ax.plot(*xy,style,color=color,lw=2)
        ax.axhline(0,color='.87',lw=.6,zorder=0); ax.axvline(0,color='.87',lw=.6,zorder=0)
        ax.set_title(f'({chr(97+r)}) {name} noise'); ax.set_xlabel('ILR residual 1')
        ax.set_aspect('equal'); ax.set_xlim(-2.65,2.65); ax.set_ylim(-2.55,2.55)
    axs[0].set_ylabel('ILR residual 2')
    axs[0].legend([Line2D([],[],color=ORANGE,ls='--'),Line2D([],[],color=BLUE)],
                  ['Pooled shape','Group shape'],loc='upper left',frameon=False,fontsize=8.3)
    f.savefig(out/'slice.pdf',metadata={'CreationDate':None,'ModDate':None}); plt.close(f)
    dump(out/'slice.json',slices)


def figure_factor(out,B):
    fig, axs=plt.subplots(1,2,figsize=(6.4,2.55),sharey=True,layout='constrained')
    panels=[]
    for d, ax in zip((6,15),axs,strict=True):
        ax.axhline(0,color='.45',lw=.9,ls=':')
        panel=dict(id=f'D{d}', axis={'x':dict(scale='linear',min=-.42,max=3.42,unit='factorial index'),
                                    'y':dict(scale='linear',min=-4,max=38,unit='percentage points')}, marks=[])
        for n, dx, symbol, color in [(159,-.12,'s',ORANGE),(799,.12,'o',BLUE)]:
            for i,(r,s) in enumerate(((0,0),(1,0),(0,1),(1,1))):
                cell=f'ln{d}-r{r}s{s}-n{n}'
                z = rate(B,cell,'ilr_global','G',1,'gaussian')-rate(B,cell,'ilr_full','G',1,'gaussian')
                y,lo,hi=interval(z)
                mark=dict(id=cell,x=i+dx,y=y,lo=lo,hi=hi,unit='percentage points',series=str(n),
                          slice='group 1',layer='observed',uncertainty='ci',method='95% paired block-t',
                          display='main',note='',events=None,planned=BLOCKS,eligible=BLOCKS,attempted=BLOCKS,used=BLOCKS)
                panel['marks'].append(mark)
                ax.errorbar(i+dx,y,yerr=np.array([[y-lo],[hi-y]]),fmt=symbol,color=color,ms=4,capsize=2)
        ax.set_xticks(range(4),['Neither','Rotate','Scale','Both']); ax.set_title(f'{d} components')
        ax.set_xlim(-.42,3.42); ax.set_ylim(-4,38)
        panels.append(panel)
    axs[0].set_ylabel('Less Gaussian acceptance (pp)')
    axs[1].legend([Line2D([],[],color=ORANGE,marker='s',ls=''),Line2D([],[],color=BLUE,marker='o',ls='')],
                  ['159 calibration','799 calibration'],loc='upper left',frameon=False,fontsize=8.5)
    fig.savefig(out/'factor.pdf',metadata={'CreationDate':None,'ModDate':None}); plt.close(fig)
    dump(out/'panel-observed.json',{'panels':[p|{'caption':p['marks']} for p in panels]})


def figure_rank(out,B):
    f, axs=plt.subplots(1,2,figsize=(6.4,2.46),sharex=True,sharey=True,layout='constrained')
    roster=[]
    for ax, n in zip(axs,(119,799),strict=True):
        cell=f'rare15-n{n}'
        y = np.sort(B[cell,'ilr_full','G',1,'coverage'])
        grid = np.arange(TEST+1)
        mass,k,inf = rank_law(.06,n)
        pmf = np.zeros(len(grid)); pmf[-1] = mass[inf].sum()
        for i in np.flatnonzero(~inf & (mass > 1e-15)):
            pmf += mass[i]*betabinom.pmf(grid,TEST,k[i],i+1-k[i])
        cdf=np.cumsum(pmf)
        assert abs(cdf[-1]-1)<1e-9
        ax.plot(grid/10,cdf,color=ORANGE,ls='--',lw=2,label='Rank theory')
        ax.step(np.r_[0,y]/10,np.arange(len(y)+1)/len(y),where='post',lw=1.35,color=BLUE,label='Observed blocks')
        ax.set_title(f'{n} calibration rows'); ax.set_xlabel('Group-1 test coverage (%)')
        ax.set_xlim(min(65, min(y)/10),100.5); ax.set_ylim(-.02,1.03); ax.set_xticks([65,75,85,95,100]);
        roster += [(cell,int(v),float(cdf[j]),int(np.sum(y<=v))/BLOCKS) for j,v in enumerate(grid)]
    axs[0].set_ylabel('Fraction of blocks at or below'); axs[0].legend(loc='upper left',frameon=False,fontsize=8.5)
    f.savefig(out/'rank.pdf',metadata={'CreationDate':None,'ModDate':None}); plt.close(f)
    csvout(out/'rank-cdf.csv',['cell','coverage_count','reference_cdf','empirical_cdf'],roster)


def tables(out,B):
    src,obs=[],[]
    def v(table,row,col,value,unit='%'):
        text=f'{value:.2f}'
        src.append([table,row,col,unit,'observed',value,BLOCKS,BLOCKS]); obs.append(src[-1][:5]+[text,BLOCKS,BLOCKS]); return text
    cell=['ln6-r1s0-n799','count6-m60','count15-m12']
    rows=[]
    for m in LABELS:
        tokens=[]
        for c in cell:
            for k in METRICS[:3]:
                if (c,m,'G',1,k) in B:
                    tokens.append(v('stress',m,c+'-'+k,rate(B,c,m,'G',1,k).mean()))
                else:
                    src.append(['stress',m,c+'-'+k,'%','ineligible','',0,0]); obs.append(src[-1]); tokens.append('---')
        rows.append(LABELS[m]+' & '+' & '.join(tokens)+r' \\')
    (out/'table-stress.tex').write_text('\n'.join(rows+[r'\bottomrule'])+'\n')
    rows=[]
    for m in ('tv','hel_full','ilr_full'):
        for a in ('P','W','G'):
            tokens=[]
            for c in ('ln6-r1s1-n799','shift6-1','shift6-2'):
                for g in ('all',1):
                    col=f'{c}-{g}'
                    if (c,m,a,g,'coverage') not in B:
                        src.append(['shift',m+a,col,'%','ineligible','',0,0]); obs.append(src[-1]); tokens.append('---'); continue
                    val = rate(B,c,m,a,g,'coverage').mean()
                    tokens.append(v('shift',m+a,col,val))
            rows.append(LABELS[m]+' & '+a+' & '+' & '.join(tokens)+r' \\')
        if m != 'ilr_full': rows.append(r'\midrule')
    (out/'table-shift.tex').write_text('\n'.join(rows+[r'\bottomrule'])+'\n')
    for filename,arr in [('table-source.csv',src),('table-cells.csv',obs)]:
        csvout(out/filename,('table','row','column','unit','status','value','used','planned'),arr)


def build(B, support, slices, out):
    seq=sorted((k for k in B if k[-1]!='threshold'),key=str)
    csvout(out/'summary.csv',['cell','method','calibration','group','metric','mean_pct','lo95','hi95','blocks','test_per_group'],
           [list(k)+list((binary_interval if k[-1]=='whole' and k[-2]!='all' else interval)(rate(B,*k)))+[BLOCKS,TEST] for k in seq])
    csvout(out/'support.csv',['cell','block','train1','cal1','zeros0','zeros1'],
           [[c,b,*r] for c,a in support.items() for b,r in enumerate(a)])
    csvout(out/'zero-summary.csv',['cell','group','mean_pct','lo95','hi95'],
           [[c,g,*interval(a[:,2+g]/10)] for c,a in support.items() if c.startswith('count') for g in (0,1)])
    def vec(c,m,a,g,k): return rate(B,c,m,a,g,k)
    def delta(c,m,a,m2,a2,g,k): return vec(c,m,a,g,k)-vec(c,m2,a2,g,k)
    base='ln6-r0s0-n799'; rot='ln6-r1s0-n799'; scale='ln6-r0s1-n799'
    eff=lambda c: delta(c,'ilr_global','G','ilr_full','G',1,'gaussian')
    claims={'interaction':eff(rot)-eff(base), 'rotation':eff(rot),'aligned':eff(base),
            'rot_second':delta(rot,'ilr_global','G','ilr_full','G',1,'dirichlet'),
            'scale_tv_pool_g1':vec(scale,'tv','P',1,'coverage'),
            'scale_tv_group_g1':vec(scale,'tv','G',1,'coverage'),
            'scale_tv_pool_all':vec(scale,'tv','P','all','coverage'),
            'scale_tv_gap':delta(scale,'tv','G','tv','P',1,'coverage'),
            'scale_scalar_gain':delta(scale,'ilr_scalar','P','ilr_ball','P',1,'coverage'),
            'highdim_acceptance':vec('ln15-r1s0-n799','ilr_global','G',1,'gaussian'),
            'smooth_gain':delta('count15-m12','ilr_full','G','ilr_smooth','G',1,'dirichlet'),
            'rot_probe':delta(rot,'ilr_full','G','probe_lr','G',1,'gaussian'),
            'count_probe2_loss':delta('count6-m60','probe_lr','G','ilr_full','G',1,'dirichlet'),
            'count_raw_vs_ilr':delta('count15-m12','ilr_full','G','raw_full','G',1,'dirichlet'),
            'rot_hel_gap':delta(rot,'hel_full','G','ilr_full','G',1,'gaussian'),
            'shift_tv_diff':delta('shift6-1','tv','W','tv','P','all','coverage'),
            'shift_drift_g':vec('shift6-2','ilr_full','G',1,'coverage'),
            'rare_whole':vec('rare15-n119','ilr_full','G',1,'whole')}
    rank=[]
    for n in (119,799):
        c=f'rare15-n{n}'; mass,k,inf=rank_law(.06,n)
        y=vec(c,'ilr_full','G',1,'coverage'); whole=vec(c,'ilr_full','G',1,'whole')
        assert np.array_equal(whole,100*(support[c][:,1]<9))
        rank.append([n,*binary_interval(whole),100*mass[inf].sum(),*interval(y),100*np.sum(np.where(inf,1,k/(np.arange(n+1)+1))*mass)])
    csvout(out/'rank.csv',['n','whole','lo','hi','whole_law','coverage','c_lo','c_hi','coverage_law'],rank)
    number={k:(binary_interval(x) if k=='rare_whole' else interval(x)) for k,x in claims.items()}
    csvout(out/'contrasts.csv',['id','mean','lo','hi','blocks'],[[k,*v,BLOCKS] for k,v in number.items()])
    # Single source of headline publication strings; literal TeX sites audited against this file.
    for k in ['interaction','rotation','aligned','scale_tv_gap']:
        y,lo,hi=number[k]; print(f'{k}: {y:.2f} [{lo:.2f}, {hi:.2f}]')
    dump(out/'headline.json',[dict(claim_id=k.replace('_','-'),display=f'{number[k][0]:.2f}',
                                  unit=('percent' if k in ('scale_tv_pool_g1','scale_tv_pool_all','rare_whole') else 'pp'),
                                  scope={'interaction':'primary rotation interaction','rotation':'rotation only','aligned':'aligned control',
                                         'scale_tv_pool_g1':'scale only group 1','scale_tv_pool_all':'scale only marginal',
                                         'rare_whole':'rare group at n=119'}[k],source_ref=f'{out / "contrasts.csv"}#{k}')
                              for k in ('interaction','rotation','aligned','scale_tv_pool_g1','scale_tv_pool_all','rare_whole')])
    # Render numerical CI tokens used in main text from the same recorded results.
    # Keep TeX control sequence names alphabetic (g1 -> GOne).
    def macro(k):
        return ''.join(part[:1].upper()+part[1:].replace('1','One').replace('2','Two') for part in k.split('_'))
    tokens=[r'\newcommand{\ci'+macro(k)+r'}{['+f'{lo:.2f}, {hi:.2f}'+']}' for k,(y,lo,hi) in number.items()]
    tokens += [r'\newcommand{\pt'+macro(k)+r'}{'+f'{y:.2f}'+'}' for k,(y,lo,hi) in number.items()]
    for n,whole,lo,hi,ref,coverage,clo,chi,cref in rank:
        label = 'Small' if n==119 else 'Large'
        for name,y in (('TheoryWhole',ref),('WholeHi',hi),('Coverage',coverage),('TheoryCoverage',cref)):
            tokens.append(r'\newcommand{\rare'+label+name+'}{'+f'{y:.2f}'+'}')
    (out/'intervals.tex').write_text('\n'.join(tokens)+'\n')
    tables(out,B); figure_slices(out,slices); figure_factor(out,B); figure_rank(out,B)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runs',type=Path,default=Path('runs/main'))
    parser.add_argument('--out',type=Path,default=Path('generated'))
    a=parser.parse_args(); a.out.mkdir(parents=True,exist_ok=True)
    build(*load(a.runs),a.out)

if __name__=='__main__': main()
