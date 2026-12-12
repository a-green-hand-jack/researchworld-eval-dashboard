#!/usr/bin/env python3
"""Rebuild every empirical table, figure and numerical result macro from run traces."""
from dataclasses import dataclass
from collections import defaultdict
from pathlib import Path
import argparse
import csv
import hashlib
import json
import math

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from scipy.stats import norm

from run import Config, configs, DATA, ROOT

OUT = ROOT / 'generated'
W = (16, 32, 64, 128)
WIDTH_COLORS = dict(zip(W, ('#39478c', '#007c7c', '#cf6800', '#a4296a')))
PANEL_ORDER = [(17, .7), (17, .8), (17, .9), (23, .8)]
RESAMPLES = 20_000
BOOT_SEED = 71037


@dataclass
class Run:
    config: Config
    x: np.ndarray
    elapsed_sec: float

    @property
    def n(self):
        return math.floor(self.config.fraction * self.config.p**2)

    @property
    def train(self):
        return self.x['train_correct'] / self.n

    @property
    def test(self):
        return self.x['test_correct'] / (self.config.p**2-self.n)

    @property
    def key(self):
        c = self.config
        return c.p, c.fraction, c.width, c.decay, c.switch_step


def load(group, partial=False):
    for c in configs(group):
        base = DATA / group / c.basename
        # The configuration basename contains decimal points; append, do not replace.
        csv_path, json_path = Path(str(base)+'.csv'), Path(str(base)+'.json')
        if partial and not (csv_path.exists() and json_path.exists()):
            continue
        info = json.loads(json_path.read_text())
        elapsed = info.pop('elapsed_sec')
        if Config(**info) != c:
            raise ValueError(f'inconsistent manifest: {base}')
        x = np.genfromtxt(csv_path, delimiter=',', names=True)
        expected = np.r_[np.arange(0, c.steps, c.stride), c.steps]
        np.testing.assert_array_equal(x['step'], expected, err_msg=str(base))
        r = Run(c, x, elapsed)
        assert np.all((0 <= r.train) & (r.train <= 1))
        assert np.all((0 <= r.test) & (r.test <= 1))
        assert np.all(np.isfinite(x['train_nll_sum'])) and np.all(np.isfinite(x['test_nll_sum']))
        if group in ('main', 'late', 'scope', 'extend', 'components'):
            assert all(np.isfinite(x[n]).all() for n in x.dtype.names)
        yield r


def onset(t, a, q, persistence=6):
    if len(t)<persistence:
        return None
    idx = np.flatnonzero(sliding_window_view(a>=q,persistence).all(axis=-1))
    return int(t[idx[0]]) if len(idx) else None


def metrics(r, h=5000, q=.95):
    ix = r.x['step']<=h
    t = r.x['step'][ix]
    tr, te = r.train[ix], r.test[ix]
    f = onset(t, tr, .99)
    g = onset(t, te, q)
    has_f, has_g = f is not None, g is not None
    f = f if has_f else h
    g = g if has_g else h
    return dict(fit=f, gen=g, gap=g-f, has_fit=has_f, has_gen=has_g,
                delayed=has_f and has_g and g-f>=100,
                prompt=has_f and has_g and 0<=g-f<100,
                reverse=has_f and has_g and g<f,
                terminal=te[-1], last6=bool((te[-6:]>=q).all()),
                lost=has_g and not (te[-6:]>=q).all())


def boot(a):
    a = np.asarray(a, dtype=float)
    rng = np.random.default_rng(BOOT_SEED)
    b = a[rng.integers(a.size, size=(RESAMPLES, a.size))].mean(axis=1)
    lo, hi = np.quantile(b, [.025, .975])
    return float(a.mean()), float(lo), float(hi)


def wilson(k, n):
    z = norm.ppf(.975)
    m = (k+z*z/2)/(n+z*z)
    half = z*np.sqrt(k*(1-k/n)+z*z/4)/(n+z*z)
    return max(0,m-half),min(1,m+half)


def ci(a, fmt='.0f', scale=1):
    def s(x):
        x*=scale
        return format(0.0 if abs(x) < 1.e-10 else x, fmt)
    v, lo, hi = map(s, boot(a))
    return f'{v} [{lo}, {hi}]'


def counts(a, with_ci=True):
    k, n = int(sum(a)), len(a)
    if not with_ci:
        return f'{k}/{n}'
    lo, hi = wilson(k,n)
    return fr'{k}/{n} [{lo*100:.0f}, {hi*100:.0f}]'


def config_rows(groups):
    return [r for g in groups for r in load(g)]


def latex_table(name, specs, header, rows):
    body = '\\begin{tabular}{'+specs+'}\n\\toprule\n'
    body += ' & '.join(header) + r' \\' + '\n\\midrule\n'
    body += '\n'.join(' & '.join(map(str,row))+r' \\' for row in rows)
    body += '\n\\bottomrule\n\\end{tabular}\n'
    (OUT / f'{name}.tex').write_text(body)


def values(cell, field, h=5000, q=.95):
    return np.array([metrics(r,h=h,q=q)[field] for r in cell], dtype=float)


def comparison(a,b,field,h=5000,q=.95):
    assert [r.config.seed for r in a]==[r.config.seed for r in b]
    return values(a,field,h,q)-values(b,field,h,q)


def equiv(cell, t, name='equiv_energy'):
    return np.array([r.x[name][np.searchsorted(r.x['step'],t)] for r in cell])


def verify_prefix(a,b):
    assert a.key==b.key and a.config.seed==b.config.seed
    for name in b.x.dtype.names:
        np.testing.assert_array_equal(a.x[name][:len(b.x)],b.x[name],
                                      err_msg=f'Trace mismatch in {a.config.basename}: {name}')


def followup(get, macro):
    extended=defaultdict(list)
    for r in load('extend'):
        extended[r.key].append(r)
    rows=[]
    stats={}
    for w in (16,64,128):
        old=get(17,.8,w,1)
        new=sorted(extended[old[0].key],key=lambda r:r.config.seed)
        for a,b in zip(new,old,strict=True):
            verify_prefix(a,b)
        for h in (5000,20000):
            by_window={}
            for window in (6,101):
                first=[]
                last=[]
                for r in new:
                    ix=r.x['step']<=h
                    t, acc=r.x['step'][ix], r.test[ix]
                    first.append(onset(t,acc,.95,window))
                    last.append(bool((acc[-window:]>=.95).all()))
                by_window[window]=(first,last)
            stats[w,h]=by_window
            row=(w,f'{h:,}',*(counts(a) for window in (6,101)
                              for a in ([x is not None for x in by_window[window][0]],by_window[window][1])))
            rows.append(row)
    latex_table('extend','rrllll',(r'$w$',r'$H$','Ever (50)','Ends (50)','Ever (1,000)','Ends (1,000)'),rows)
    for w,k in [(16,'Narrow'),(64,'Wide'),(128,'Widest')]:
        for window,span in [(6,'Short'),(101,'Long')]:
            first,last=stats[w,20000][window]
            macro(f'Extend{k}{span}Ever',counts([v is not None for v in first],False))
            macro(f'Extend{k}{span}Ends',counts(last,False))
    short64,last=stats[64,20000][6]
    short128,last=stats[128,20000][6]
    macro('ExtendLargestClockContrast',ci(np.array([20000 if v is None else v for v in short128])
                                           -np.array([20000 if v is None else v for v in short64])))
    macro('ExtendLongContrast',ci(np.array([v is not None for v in stats[128,20000][101][0]],dtype=float)
                                   -np.array([v is not None for v in stats[64,20000][101][0]]),'.1f',100))

    components=defaultdict(list)
    for r in load('components'):
        components[r.key].append(r)
    rows=[]
    for w in (16,64):
        by_regime={}
        for d,s,label in [(0,0,'Off'),(1,0,'From start'),(1,500,'After 500')]:
            old=get(17,.8,w,d,s)
            new=sorted(components[old[0].key],key=lambda r:r.config.seed)
            for a,b in zip(new,old,strict=True):
                verify_prefix(a,b)
            by_regime[d,s]=new
            rows.append((w,label,ci(equiv(new,1500,'equiv_rms'),'.3f'),
                         ci(equiv(new,1500,'resid_rms'),'.3f'),ci(equiv(new,1500),'.3f')))
        for field,name in [('equiv_rms','EquivRms'),('resid_rms','ResidRms')]:
            z=equiv(by_regime[1,500],1500,field)-equiv(by_regime[0,0],1500,field)
            macro(('Wide' if w==64 else 'Narrow')+name+'Contrast',ci(z,'.3f'))
    latex_table('components','rllll',(r'$w$','Decay',r'RMS($P\widetilde{L}$)',
                                     r'RMS($R$)',r'$S$'),rows)
    return [r for c in extended.values() for r in c]+[r for c in components.values() for r in c]


def figures(get):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family':'DejaVu Sans', 'font.size':9, 'axes.spines.top':False,
                         'axes.spines.right':False, 'axes.labelsize':9, 'axes.titlesize':10,
                         'legend.fontsize':8, 'pdf.fonttype':42, 'ps.fonttype':42,
                         'figure.dpi':130, 'savefig.bbox':'tight', 'savefig.pad_inches':.035})
    t=get(17,.8,16,1)[0].x['step']
    t0 = t.copy(); t0[0]=5
    linestyles=['-', '--', '-.', ':']

    def curve(ax, a, color, ls='-', label=None, alpha=.1):
        lo, y, hi = np.quantile(a,[.25,.5,.75],axis=0)
        if alpha:
            ax.fill_between(t0,lo,hi,color=color,alpha=alpha,lw=0)
        return ax.plot(t0,y,color=color,ls=ls,label=label,lw=1.45)[0]

    def setup(ax, ylabel, title, xmin=8, xmax=5100):
        ax.set(xscale='log',xlim=(xmin,xmax),xlabel='AdamW updates',ylabel=ylabel,title=title)
        ax.grid(axis='y',lw=.35,c='#d8d9dc')

    fig, ax = plt.subplots(1,3,figsize=(7.0,2.35),layout='constrained')
    handles=[]
    for w,ls in zip(W,linestyles):
        cell=get(17,.8,w,1)
        kw=dict(color=WIDTH_COLORS[w],ls=ls)
        handles.append(curve(ax[0],[r.train for r in cell],label=str(w),**kw))
        curve(ax[1],[r.test for r in cell],**kw)
        for d, shade in [(0,.45),(1,1.)]:
            g = values(get(17,.8,w,d),'gen')
            y = ((t[:,None]>=g) & (g<5000)).mean(axis=1)
            ax[2].step(t0,y,where='post',alpha=shade,lw=1.4,**kw)
    for a,y,s,xmin,xmax in zip(ax,['Train accuracy','Held-out accuracy','Share crossing'],
                               ['(a) Fit, $\\lambda=1$','(b) Held-out, $\\lambda=1$',
                                '(c) First confirmed 95%'],[8,8,80],[410,5100,5100]):
        setup(a,y,s,xmin,xmax)
        a.set_ylim(-.02,1.025)
    ax[1].axhline(.95,ls=':',lw=.7,color='gray',zorder=0)
    ax[0].axhline(.99,ls=':',lw=.7,color='gray',zorder=0)
    ax[0].legend(handles=handles,title='Width',loc='lower right',ncol=2,frameon=False,
                 columnspacing=.6, handlelength=1.8, borderpad=.1)
    fig.savefig(OUT/'trajectories.pdf', metadata={'CreationDate':None})
    plt.close(fig)

    fig, ax=plt.subplots(1,2,figsize=(6.8,2.3),layout='constrained')
    for d, s, col, ls, label in [(0,0,'#39478c','--','No decay'),(1,0,'#007c7c','-','Decay from start'),
                                (1,500,'#cf6800','-.','Decay after 500')]:
        cell=get(17,.8,64,d,s)
        curve(ax[0],[r.test for r in cell],col,ls,label)
        curve(ax[1],[r.x['equiv_energy'] for r in cell],col,ls,label)
    setup(ax[0],'Held-out accuracy','(a) Held-out behavior',20)
    setup(ax[1],'Equivariant energy fraction','(b) Logit structure',20)
    for a in ax:
        a.axvline(500,ls=':',lw=.8,c='#555555',zorder=0)
    ax[0].axhline(.95,ls=':',lw=.7,color='gray',zorder=0)
    ax[0].legend(loc='lower right', frameon=False)
    fig.savefig(OUT/'intervention.pdf', metadata={'CreationDate':None})
    plt.close(fig)

    fig, ax=plt.subplots(2,2,figsize=(6.6,4.25),layout='constrained',sharex=True,sharey=True)
    for a,(p,f) in zip(ax.flat,PANEL_ORDER):
        for w in (16,64):
            for d in (0,1):
                cell=get(p,f,w,d)
                curve(a,[r.test for r in cell],WIDTH_COLORS[w],'-' if d else '--',
                      f'{w}, $\\lambda={d}$',alpha=.08)
        setup(a,'Held-out accuracy',f'$p={p}$, {f:.0%} train')
        a.axhline(.95,ls=':',lw=.7,color='gray',zorder=0)
    ax[0,0].legend(loc='upper left',frameon=False,fontsize=7, ncol=2,
                   columnspacing=.7,handlelength=1.5)
    fig.savefig(OUT/'scope.pdf', metadata={'CreationDate':None})
    plt.close(fig)


def summarize():
    all_runs=config_rows(('main','late','scope'))
    cells=defaultdict(list)
    for r in all_runs:
        cells[r.key].append(r)
    for cell in cells.values():
        cell.sort(key=lambda r:r.config.seed)

    def get(p,f,w,d,s=0):
        return cells[p,f,w,d,s]

    def main(w,d,s=0):
        return get(17,.8,w,d,s)

    def delta(d,field,hi=64,lo=16,h=5000,q=.95):
        return comparison(main(hi,d),main(lo,d),field,h,q)

    m = {}
    def macro(k,v):
        m[k]=str(v)

    rows=[]
    for d in (0,1):
        for w in W:
            cell=main(w,d)
            has_fit=values(cell,'has_fit')
            assert has_fit.all(), 'main table assumes every run reaches interpolation'
            rows.append((d,w,3*17*w,ci(values(cell,'fit')),ci(values(cell,'gen')),
                         counts(values(cell,'has_gen')),counts(values(cell,'delayed')),
                         ci(values(cell,'terminal'),'.1f',100)))
    latex_table('main','rrrlllll',
                (r'$\lambda$',r'$w$', 'Params.','Fit clock','Held-out clock',
                 'Held-out event','Delayed event','Final acc. (\%)'),rows)

    rows=[]
    for field,label,fmt,s in [('fit','Fit clock','.0f',1),('gen','Held-out clock','.0f',1),
                              ('gap','Signed clock gap','.0f',1),('has_gen','Held-out event (pp)','.1f',100),
                              ('delayed','Delayed event (pp)','.1f',100),('terminal','Final accuracy (pp)','.1f',100)]:
        d0,d1=delta(0,field),delta(1,field)
        rows.append((label,ci(d0,fmt,s),ci(d1,fmt,s),ci(d1-d0,fmt,s)))
    latex_table('contrasts','llll',('Outcome',r'$\lambda=0$',r'$\lambda=1$',r'$\lambda{=}1$ minus $\lambda{=}0$'),rows)

    late_rows=[]
    for w in (16,64):
        x, no, early = main(w,1,500), main(w,0), main(w,1)
        for a,b in zip(x,no):
            np.testing.assert_array_equal(a.x[:51],b.x[:51])
        assert max(values(no,'fit'))+50<=500 and np.all(values(no,'has_fit'))
        for cell,label in [(no,'Off'),(early,'From start'),(x,'After 500')]:
            late_rows.append((w,label,counts(values(cell,'has_gen')),counts(values(cell,'last6'),False),
                              ci(values(cell,'gen')),ci(equiv(cell,1500),'.3f')))
    latex_table('late','rlllll',(r'$w$','Decay','Held-out event','Last six',
                               'Held-out clock',r'$S$ at 1,500'),late_rows)

    scope_rows=[]
    for p,f in PANEL_ORDER:
        for d in (0,1):
            a,b=get(p,f,64,d),get(p,f,16,d)
            scope_rows.append((p,f'{f:.0%}'.replace('%',r'\%'),d,counts(values(b,'has_gen'),False),
                               counts(values(a,'has_gen'),False),counts(values(b,'delayed'),False),
                               counts(values(a,'delayed'),False),ci(comparison(a,b,'fit')),
                               ci(comparison(a,b,'gen')),ci(comparison(a,b,'gap'))))
    latex_table('scope','rrrccccccc',
                (r'$p$','Train',r'$\lambda$', 'Event 16','Event 64','Delayed 16','Delayed 64',
                 r'$\Delta F$',r'$\Delta G$',r'$\Delta D$'),scope_rows)

    sensitivity_rows=[]
    for q,h in [(.90,5000),(.95,1000),(.95,2500),(.95,5000),(.99,5000)]:
        for d in (0,1):
            a,b=main(64,d),main(16,d)
            sensitivity_rows.append((f'{100*q:.0f}',h,d,counts(values(b,'has_gen',h,q),False),
                                     counts(values(a,'has_gen',h,q),False),counts(values(b,'delayed',h,q),False),
                                     counts(values(a,'delayed',h,q),False),ci(delta(d,'gen',h=h,q=q)),
                                     ci(delta(d,'gap',h=h,q=q))))
    latex_table('sensitivity','rrrcccccc',('Threshold (\%)','Horizon',r'$\lambda$', 'Event 16','Event 64',
                                           'Delayed 16','Delayed 64',r'$\Delta G$',r'$\Delta D$'),sensitivity_rows)

    rows=[]
    for d in (0,1):
        for w in W:
            cell=main(w,d)
            rows.append((d,w,*(counts(values(cell,k),False) for k in
                         ('prompt','reverse','last6','lost')),ci(equiv(cell,1500),'.3f'),
                         ci(equiv(cell,1500,'equiv_margin'),'.2f')))
    latex_table('persistence','rrllllll',(r'$\lambda$',r'$w$','Prompt','Reverse','Last six','Event but not last six',
                                          r'$S$ at 1,500','Margin at 1,500'),rows)

    for alphabet,d in [('On',1),('Off',0)]:
        for k,suffix in [('fit','Fit'),('gen','Gen'),('gap','Gap'),('terminal','Terminal'),('delayed','Delayed')]:
            fmt, scale = ('.1f',100) if k in ('terminal','delayed') else ('.0f',1)
            macro(alphabet+suffix,ci(delta(d,k),fmt,scale))
        for w,suffix in [(16,'Narrow'),(64,'Wide'),(128,'Widest')]:
            cell=main(w,d)
            for k,end in [('has_gen','Gens'),('delayed','Delays'),('last6','Last'),('prompt','Prompt'),('lost','Lost')]:
                macro(alphabet+suffix+end,counts(values(cell,k),False))
    gap_on, low, high = boot(-delta(1,'gap'))
    macro('GapShorter',f'{gap_on:,.0f}')
    macro('GapShorterInterval',f'{low:,.0f}--{high:,.0f}')
    macro('GenInteraction',ci(delta(1,'gen')-delta(0,'gen')))
    for p,f,label in [(17,.9,'Dense'),(23,.8,'LargerPrime')]:
        for w,suffix in [(16,'Narrow'),(64,'Wide')]:
            scope_cell=get(p,f,w,1)
            macro(label+suffix+'Event',counts(values(scope_cell,'has_gen'),False))
            macro(label+suffix+'End',counts(values(scope_cell,'last6'),False))
    for w,suffix in [(16,'Narrow'),(64,'Wide')]:
        x,b=main(w,1,500),main(w,0)
        macro('Late'+suffix+'Events',counts(values(x,'has_gen'),False))
        macro('Late'+suffix+'EventContrast',ci(comparison(x,b,'has_gen'),'.1f',100))
        macro('Late'+suffix+'GenContrast',ci(comparison(x,b,'gen')))
        macro('Late'+suffix+'EnergyContrast',ci(equiv(x,1500)-equiv(b,1500),'.3f'))
        macro('Late'+suffix+'MarginContrast',ci(equiv(x,1500,'equiv_margin')-equiv(b,1500,'equiv_margin'),'.2f'))
    macro('AtSwitchFitMax',int(max(max(values(main(w,0),'fit')) for w in (16,64))))
    macro('MainSamples',len(main(16,0)))
    macro('ConfirmRuns',len(all_runs))
    macro('ConfirmHours',f'{sum(r.elapsed_sec for r in all_runs)/3600:.2f}')
    extra=followup(get, macro)
    macro('FollowupRuns',len(extra))
    all_incl_dev=all_runs+extra+config_rows(('pilot','calibrate','screen'))
    macro('AllHours',f'{sum(r.elapsed_sec for r in all_incl_dev)/3600:.2f}')
    persistent_event_ids = [r for r in all_runs if metrics(r)['last6']]
    assert all(metrics(r)['has_gen'] for r in persistent_event_ids)
    (OUT/'numbers.tex').write_text(''.join(fr'\newcommand{{\{k}}}{{{v}}}'+'\n' for k,v in m.items()))

    with (OUT/'events.csv').open('w',newline='') as f:
        rows=[dict(vars(r.config)) | metrics(r) | {'elapsed_sec':r.elapsed_sec} for r in all_runs]
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)
    figures(get)
    with (OUT/'trace_sha256.txt').open('w') as f:
        for name in ('pilot','calibrate','screen','main','late','scope','extend','components'):
            for c in configs(name):
                path=DATA/name/(c.basename+'.csv')
                f.write(f'{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.relative_to(ROOT)}\n')


def development():
    """Summarize all exploratory runs, including failures to fit or to generalize."""
    groups=('pilot','calibrate','screen')
    with (OUT/'development.csv').open('w',newline='') as f:
        writer=None
        for g in groups:
            for r in load(g):
                row={'group':g}|dict(vars(r.config))|metrics(r,h=r.config.steps)|{'elapsed_sec':r.elapsed_sec}
                if writer is None:
                    writer=csv.DictWriter(f,fieldnames=list(row)); writer.writeheader()
                writer.writerow(row)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--development-only',action='store_true')
    a=ap.parse_args()
    OUT.mkdir(exist_ok=True)
    development()
    if not a.development_only:
        summarize()


if __name__=='__main__':
    main()
