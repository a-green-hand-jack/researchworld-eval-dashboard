"""Generate all paper numbers, tables and figures from saved experiments."""
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from scipy.special import ndtri

ROOT = Path('results')
Z = ndtri(.975)
DISPLAY = {
    'Strong-40': 'Strong / 40', 'Strong-160': 'Strong / 160', 'Strong-600': 'Strong / 600',
    'Moderate': 'Moderate', 'Flat': 'Flat', 'Rare': 'Rare', 'U-median': 'U / median',
    'U-tails': 'U / tails', 'Wine-median': 'Wine / median', 'Wine-top': 'Wine / top',
}
TEXMETHOD = {'Sidak': r'\v{S}id\'{a}k'}


def wilson(p, R):
    den = 1+Z**2/R
    mid = (p+Z**2/(2*R))/den
    delta = Z*np.sqrt(p*(1-p)/R+Z**2/(4*R**2))/den
    return np.maximum(0,mid-delta), np.minimum(1,mid+delta)


def line(*items):
    return ' & '.join(map(str,items))+r' \\'


def write(filename, lines):
    (ROOT/filename).write_text('\n'.join(lines)+'\n')


def main():
    info = json.loads((ROOT/'metadata.json').read_text())
    for cfg in info:
        a = np.load(ROOT/f"{cfg['name']}.npz")
        width = np.diff(a['bounds'],axis=2).squeeze(axis=2)
        lower, upper = a['bounds'][:,:,0], a['bounds'][:,:,1]
        cov = ((lower<=cfg['truth'])&(upper>=cfg['truth'])).mean(axis=0)
        R = cfg['R']
        mean, err = width.mean(axis=0), Z*width.std(axis=0,ddof=1)/np.sqrt(R)
        low, high = wilson(cov,R)
        methods = a['methods'].tolist()
        cfg['stats'] = {m:dict(width=w,dwidth=e,cov=p,cov_lo=l,cov_hi=u) for m,w,e,p,l,u in
                        zip(methods,mean,err,cov,low,high)}
        j = methods.index('Local')
        for base in ['HG','Sidak','Unres','BetPPI','BetBin']:
            b = methods.index(base)
            r = mean[j]/mean[b]
            cfg['gain'+base] = 1-r
            cfg['gainerr'+base] = (Z*(width[:,j]-r*width[:,b]).std(ddof=1)/np.sqrt(R))/mean[b]
        cfg['narrow_fraction'] = float((width[:,j]<width[:,0]-1e-12).mean())
        w = np.array(cfg['m'])/cfg['M']
        rates = np.array(cfg['T'])/cfg['m']
        cfg['oracle'] = float(np.sqrt(w@(rates*(1-rates))/(cfg['truth']*(1-cfg['truth']))))

    exact = ['HG','Sidak','Unres','BetPPI','BetBin','Local']
    write('tab_exact.tex', [r'\begin{tabular}{lrrrrrrr}\toprule',
                           line('Pool / partition','$n$',*[TEXMETHOD.get(m,m) for m in exact]),r'\midrule'] +
          [line(DISPLAY[c['name']],c['n'],*[('\\textbf{'+f"{100*c['stats'][m]['width']:.2f}"+'}') if
                                            m==min(exact,key=lambda k:c['stats'][k]['width']) else
                                            f"{100*c['stats'][m]['width']:.2f}" for m in exact]) for c in info]+
          [r'\bottomrule\end{tabular}'])

    write('tab_design.tex', [r'\begin{tabular}{lrrrrrr}\toprule',
          line('Pool / partition','$M$','$M_1$','$K_0$','$K_1$','AUC',r'Oracle gain (\%)'),r'\midrule']+
          [line(DISPLAY[c['name']],c['M'],c['m'][1],*c['T'],f"{c['auc']:.3f}",f"{100*(1-c['oracle']):.1f}")
           for c in info]+[r'\bottomrule\end{tabular}'])

    def split_summary(cfgs, filename):
        rows = [r'\begin{tabular}{llrrrr}\toprule',
                line('Pool / partition','Method','Coverage',r'95\% MC interval','Mean width','MC half-width'),r'\midrule']
        for c in cfgs:
            for i,(m,a) in enumerate(c['stats'].items()):
                rows.append(line(DISPLAY[c['name']] if i==0 else '', TEXMETHOD.get(m,m),
                                 f"{100*a['cov']:.2f}",f"[{100*a['cov_lo']:.2f}, {100*a['cov_hi']:.2f}]",
                                 f"{100*a['width']:.3f}",f"{100*a['dwidth']:.3f}"))
            rows.append(r'\addlinespace[3pt]')
        write(filename,rows+[r'\bottomrule\end{tabular}'])
    # Four pages of legible, easily copied paper supplementary tables.
    for i,j in enumerate([info[:3],info[3:6],info[6:8],info[8:]],1):
        split_summary(j,f'tab_mc{i}.tex')

    csvrows = []
    for c in info:
        for m,a in c['stats'].items():
            csvrows.append({'scenario':c['name'],'method':m,**a})
    with (ROOT/'summary.csv').open('w',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=list(csvrows[0]))
        writer.writeheader()
        writer.writerows(csvrows)
    (ROOT/'summary.json').write_text(json.dumps(info,indent=2)+'\n')

    plt.rcParams.update({'font.size':9,'pdf.fonttype':42})
    fig, (a,b) = plt.subplots(1,2,figsize=(8.35,3.85), gridspec_kw={'width_ratios':[1,1.17]}, sharey=True)
    y = np.arange(len(info))
    a.axvline(0,color='.5',lw=.9,linestyle='--')
    a.plot([100*(1-c['oracle']) for c in info],y,ls='',marker='x',mec='0.38',ms=4,label='First-order reference')
    a.errorbar([100*c['gainHG'] for c in info],y,
               xerr=[100*c['gainerrHG'] for c in info],fmt='o',color='#15738e',ms=3.6,capsize=2,label='Local vs. HG')
    a.set_yticks(y,[DISPLAY[c['name']] for c in info]); a.invert_yaxis()
    a.set_xlim(-10,80); a.set_xticks([0,20,40,60,80]); a.set_xlabel('Mean width reduction (%)')
    a.set_title('(a) Width versus label-only exact', loc='left',fontsize=10)
    for i,(m,c,marker) in enumerate([('Local','#15738e','o'),('PPI++','#bc6327','^'),('PostWald','#68449a','s')]):
        v = np.array([[100*u['stats'][m][k] for u in info] for k in ['cov_lo','cov','cov_hi']])
        b.errorbar(v[1],y+(i-1)*.22,xerr=[v[1]-v[0],v[2]-v[1]],fmt=marker,ms=3.4,color=c,capsize=1.8,label=m)
    b.axvline(95,color='.5',lw=.9,linestyle='--')
    b.set_xlim(60,101); b.set_xticks([60,70,80,90,95,100]); b.set_xlabel('Empirical coverage (%)')
    b.set_title('(b) Coverage versus Wald methods', loc='left',fontsize=10)
    for ax in (a,b):
        ax.spines[['top','right']].set_visible(False)
        ax.set_axisbelow(True); ax.yaxis.grid(alpha=.18)
        ax.margins(y=.08)
    a.legend(loc='upper left',bbox_to_anchor=(-.03,-.15),frameon=False,ncol=2,fontsize=7.3,
             columnspacing=.6,handletextpad=.35)
    b.legend(loc='upper left',bbox_to_anchor=(.02,-.15),frameon=False,ncol=3,fontsize=7.3,
             columnspacing=.6,handletextpad=.35)
    fig.tight_layout(pad=.7,w_pad=1.0); fig.savefig(ROOT/'paired.pdf',bbox_inches='tight'); plt.close(fig)

    names = ['StrongSmall','StrongMid','StrongBig','Moderate','Flat','Rare','UMedian','UTails','WineMed','WineTop']
    commands = {}
    for c,name in zip(info,names):
        for base in ['HG','Sidak','Unres','BetBin','BetPPI']:
            mod=base.title() if base != 'HG' else 'HG'
            commands[name+'Gain'+mod] = f"{100*c['gain'+base]:.1f}"
            if base=='HG':
                g,e=c['gainHG'],c['gainerrHG']
                commands[name+'GainHGCI'] = f"[{100*(g-e):.1f},\u2009{100*(g+e):.1f}]".replace('\u2009',r'\,')
        commands[name+'OracleGain'] = f"{100*(1-c['oracle']):.1f}"
        commands[name+'LocalCov'] = f"{100*c['stats']['Local']['cov']:.2f}"
        commands[name+'PpCov'] = f"{100*c['stats']['PPI++']['cov']:.2f}"
        commands[name+'PostCov'] = f"{100*c['stats']['PostWald']['cov']:.2f}"
    commands.update(RareEmpty=f"{100*info[5]['empty']/info[5]['R']:.2f}",
                    WinePrevalence=f"{100*info[-1]['truth']:.2f}",
                    WineAUC=f"{info[-1]['auc']:.3f}",
                    WineTrain=f"{info[-1]['train']:,}", WinePool=f"{info[-1]['M']:,}",
                    NumReps=f"{info[0]['R']:,}",
                    ExperimentCPU=f"{sum(c['cpu_seconds'] for c in info):.1f}",
                    ExperimentMaxMem=f"{max(c['max_rss_mib'] for c in info):.0f}")
    r = json.loads((ROOT/'audit.json').read_text())
    commands.update(AuditCases=str(r['configurations']),AuditComparisons=f"{r['comparisons']:,}",
                    AuditCells=f"{r['weighted_cells']:,}",AuditMin=f"{100*r['primary_minimum'][0]:.2f}")
    write('numbers.tex',['\\newcommand{\\'+k+'}{'+v+'}' for k,v in commands.items()])


if __name__=='__main__':
    main()
