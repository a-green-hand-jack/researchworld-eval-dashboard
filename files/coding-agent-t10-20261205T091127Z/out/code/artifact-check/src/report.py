"""Reduce keyed saved draws to reusable summaries, tables and a figure."""
import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
matplotlib.rcParams['pdf.fonttype'] = 42
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import norm

from intervals import METHODS, fisher_cutoff

Z = norm.ppf(.975)
LABEL = {'perfect':'Perfect', 'strong':'Strong', 'moderate':'Moderate',
         'edge':'Near crossover', 'null':'No signal', 'reverse':'Reversed',
         'constant':'Constant', 'rare':'Rare score', 'white':'White wine',
         'red':'Red wine', 'quota':'Quota', 'biased':'Biased'}

def wilson(x, n):
    p = x/n
    center = (p+Z*Z/(2*n))/(1+Z*Z/n)
    half = Z*np.sqrt((p*(1-p)+Z*Z/(4*n))/n)/(1+Z*Z/n)
    return p, max(0., center-half), min(1., center+half)


def mean_ci(x):
    mu = x.mean()
    h = Z*x.std(ddof=1)/np.sqrt(len(x)) if len(x) > 1 else np.nan
    return mu, mu-h, mu+h


def relative(a, b):
    assert a.shape == b.shape
    mu, den = a.mean(), b.mean()
    if den == 0:
        return None
    theta = 1-mu/den
    influence = (mu*b/den-a)/den
    h = Z*influence.std(ddof=1)/np.sqrt(len(a)) if len(a) > 1 else np.nan
    return theta, theta-h, theta+h


def reduction(run):
    meta = json.loads((run/'COMPLETE.json').read_text())
    methods = meta['methods']
    assert list(methods) == list(METHODS)
    groups = {}
    for cell in meta['cells']:
        key = cell['key']
        assert key not in groups
        with np.load(run/(key+'.npz')) as d:
            pairs, xs, ns, tuned = (d[k] for k in ('endpoints','xs','ns','tuned_center'))
        assert len(pairs) == len(xs) == len(ns) == meta['R']
        assert pairs.shape == (meta['R'], len(methods), 2) and np.isfinite(pairs).all()
        assert (xs <= ns).all() and (xs >= 0).all() and (ns.sum(axis=1) == cell['n']).all()
        m, k = sum(cell['M']), sum(cell['K'])
        theta = k/m
        # The 1e-12 tolerance is for comparing binary floating representations.
        cov = (pairs[:,:,0] <= theta+1e-12) & (pairs[:,:,1] >= theta-1e-12)
        empty = pairs[:,:,0] > pairs[:,:,1]
        cov &= ~empty
        widths = np.maximum(0., pairs[:,:,1]-pairs[:,:,0])
        q = cell['M'][1]/m
        if 0 < q < 1 and 0 < theta < 1:
            p0,p1 = np.array(cell['K'])/np.array(cell['M'])
            r2 = q*(1-q)*(p1-p0)**2/(theta*(1-theta))
            oracle = np.sqrt(max(0., 1-r2))
        else:
            r2, oracle = None, None
        masks = {'all': np.ones(len(xs), bool)}
        if cell['name'] == 'rare':
            masks.update(empty=(ns == 0).any(axis=1), both=(ns > 0).all(axis=1))
        for subset, sel in masks.items():
            r = int(sel.sum())
            row = dict(**cell, subset=subset, reps=r, theta=theta, r2=r2, oracle=oracle)
            if r:
                naive = xs[sel].sum(axis=1)/cell['n']
                row['naive_sd'] = naive.std(ddof=1) if r>1 else None
                row['tuned_sd'] = tuned[sel].std(ddof=1) if r>1 else None
                va, vb = tuned[sel].var(), naive.var()
                if r > 1 and min(va, vb) > 0:
                    s = np.sqrt(va/vb)
                    u = s/2*((tuned[sel]-tuned[sel].mean())**2/va-(naive-naive.mean())**2/vb)
                    hw = Z*u.std(ddof=1)/np.sqrt(r)
                    row['sd_ratio'] = (s, s-hw, s+hw)
                row['intervals'] = {method: dict(cov=wilson(cov[sel,j].sum(), r),
                                                 width=mean_ci(widths[sel,j]),
                                                 empty=int(empty[sel,j].sum()),
                                                 covered=int(cov[sel,j].sum()))
                                    for j, method in enumerate(methods)}
                row['save'] = {method: relative(widths[sel,methods.index('fisher')], widths[sel,j])
                               for j, method in enumerate(methods) if method != 'fisher'}
            groups[key if subset == 'all' else key+'/'+subset] = row
    return groups


def triple(t, signed=False, digits=1):
    if t is None:
        return '---'
    sign = '+' if signed else ''
    v = [x if abs(x)*100 >= .5*10**(-digits) else 0. for x in t]
    return f'${100*v[0]:{sign}.{digits}f}$ [{100*v[1]:{sign}.{digits}f}, {100*v[2]:{sign}.{digits}f}]'


def pct(x, digits=1):
    return f'{100*x:.{digits}f}'


def value(t):
    return pct(t[0]) if t is not None else '---'


def name(row):
    if row['subset'] != 'all':
        return 'Rare: '+row['subset']
    return LABEL[row['name']]


def lines(path, rows):
    path.write_text('\n'.join(' & '.join(map(str,row)) + r' \\' for row in rows)+'\n')


def render(out, g):
    out.mkdir(exist_ok=True, parents=True)
    (out/'summary.json').write_text(json.dumps(g, indent=2, allow_nan=False)+'\n')
    fields = ('key','subset','design','reps','method','covered','empty','cov','cov_lo','cov_hi',
              'width','width_lo','width_hi','save','save_lo','save_hi')
    with (out/'summary.csv').open('w') as f:
        w = csv.writer(f)
        w.writerow(fields)
        for r in g.values():
            for m, a in r.get('intervals',{}).items():
                saving = r['save'].get(m) or (None,)*3
                w.writerow((r['key'],r['subset'],r['design'],r['reps'],m,a['covered'],a['empty'],
                            *a['cov'],*a['width'],*saving))
    selected = ['perfect_40','strong_40','strong_120','moderate_40','edge_40','null_40',
                'reverse_40','constant_40','rare_40','white_60','white_240','red_60','red_240']
    rows = []
    for k in selected:
        a = g[k]; ints = a['intervals']
        rows.append((name(a), a['n'], value(ints['fisher']['width']), triple(a['save']['srs'],True),
                     triple(a['save']['bet'],True), triple(ints['fisher']['cov'],digits=2)))
    lines(out/'main.tex', rows)
    lines(out/'cohorts.tex', [(name(a), f"({a['M'][0]:,}, {a['M'][1]:,})", f"({a['K'][0]:,}, {a['K'][1]:,})",
                               pct(a['theta']), '---' if a['r2'] is None else pct(a['r2']))
                             for a in g.values() if a['subset']=='all' and
                             a['key']==next(k for k,b in g.items() if b['name']==a['name']) and a['design']=='srs'])
    for metric in ('width','cov'):
        def fmt(a):
            if metric=='cov':
                return rf"\covcell{{{pct(a[0],2)}}}{{{pct(a[1],2)}}}{{{pct(a[2],2)}}}"
            h = a[2]-a[0]
            h_text = '0' if h < 1e-14 else '{<}0.01' if h < 0.00005 else pct(h,2)
            return rf"${pct(a[0],2)}\,{{\scriptstyle\pm {h_text}}}$"
        for block in ('srs','stress'):
            sel = [r for r in g.values() if (r['design']=='srs' and r['subset']=='all') == (block=='srs')]
            lines(out/f'{block}-{metric}.tex', [(name(r),r['n'],*([f"{r['reps']:,}"] if block=='stress' else []),
                    *(fmt(r["intervals"][m][metric]) if r['reps'] else '---' for m in METHODS)) for r in sel])
    for block in ('srs','stress'):
        sel = [r for r in g.values() if (r['design']=='srs' and r['subset']=='all') == (block=='srs')]
        lines(out/f'{block}-paired.tex', [(name(r),r['n'],*([f"{r['reps']:,}"] if block=='stress' else []),
                    *(triple(r['save'][m],True) if r['reps'] else '---' for m in METHODS[:4])) for r in sel])
    selected = ['strong_400','moderate_400','edge_400','null_400','white_240','red_240']
    lines(out/'variance.tex', [(name(g[k]),g[k]['n'],f"{g[k]['oracle']:.3f}",
                              '{:.3f} [{:.3f}, {:.3f}]'.format(*g[k]['sd_ratio'])) for k in selected])
    a = np.sqrt(2)*norm.isf(np.sqrt(fisher_cutoff(.025)))/Z
    params = dict(ProjectionFactor=f'{a:.3f}', CrossRtwo=pct(1-1/a**2),
                  StrongSaving=f"{pct(g['strong_40']['save']['srs'][0])}",
                  StrongLo=f"{pct(g['strong_40']['save']['srs'][1])}",
                  StrongHi=f"{pct(g['strong_40']['save']['srs'][2])}",
                  NullCost=pct(-g['null_40']['save']['srs'][0]), NullLo=pct(-g['null_40']['save']['srs'][2]),
                  NullHi=pct(-g['null_40']['save']['srs'][1]),
                  NullCov=pct(g['null_40']['intervals']['fisher']['cov'][0]),
                  PerfectSaving=pct(g['perfect_40']['save']['srs'][0]),
                  ReverseSave=pct(g['reverse_40']['save']['bet'][0]),
                  StrongBetSaving=pct(g['strong_40']['save']['bet'][0]),
                  StrongMoreSaving=pct(g['strong_120']['save']['srs'][0]),
                  StrongRectSaving=pct(g['strong_120']['save']['sidak'][0]),
                  PerfectRectCost=pct(-g['perfect_40']['save']['sidak'][0]),
                  ModerateCov=triple(g['moderate_40']['intervals']['tuned']['cov'],digits=2),
                  WhiteWaldCov=triple(g['white_60']['intervals']['tuned']['cov'],digits=2),
                  RareMoreCost=pct(-g['rare_120']['save']['srs'][0]),
                  WhiteCost=pct(-g['white_240']['save']['srs'][0]),
                  RedCost=pct(-g['red_240']['save']['srs'][0]),
                  RareEmpty=f"{g['rare_40/empty']['reps']:,}",
                  RareMass=pct(g['rare_40']['M'][1]/sum(g['rare_40']['M'])),
                  QuotaCov=pct(g['quota_40']['intervals']['fisher']['cov'][0]),
                  QuotaWidth=pct(g['quota_40']['intervals']['fisher']['width'][0]),
                  BiasedCov=pct(g['biased_120']['intervals']['fisher']['cov'][0],2),
                  BiasedHi=pct(g['biased_120']['intervals']['fisher']['cov'][2],2),
                  BiasedLo=pct(g['biased_120']['intervals']['fisher']['cov'][1],2),
                  BiasedHits=str(g['biased_120']['intervals']['fisher']['covered']),
                  WhiteRtwo=pct(g['white_60']['r2']), RedRtwo=pct(g['red_60']['r2']),
                  StrongWaldCov=pct(g['strong_40']['intervals']['tuned']['cov'][0]),
                  ReverseCov=pct(g['reverse_40']['intervals']['fisher']['cov'][0]),
                  NCells=str(sum(r['subset']=='all' for r in g.values())),
                  Repeats=f"{g['strong_40']['reps']:,}")
    (out/'numbers.tex').write_text(''.join(f'\\newcommand{{\\{k}}}{{{v}}}\n' for k,v in params.items()))
    fig, ax = plt.subplots(figsize=(6.0,2.5), layout='constrained')
    r2 = np.linspace(0,.89,200)
    ax.plot(100*r2,100*(1-a*np.sqrt(1-r2)),color='#595959',ls='--',lw=1.5,label='Proportional-design limit')
    ax.axhline(0,color='black',lw=.55)
    for n, shape, color, offset in [(40,'o','#006D8F',-.75),(120,'s','#B44900',0),(400,'^','#41562b',.75)]:
        select = [g[f'{s}_{n}'] for s in ('null','edge','moderate','strong')]
        x = np.array([100*r['r2']+offset for r in select]); y, lo, hi = 100*np.array([r['save']['srs'] for r in select]).T
        ax.errorbar(x,y,yerr=[y-lo,hi-y],fmt=shape,color=color,ms=4,capsize=2,label=f'$n={n}$')
    ax.set(xlabel=r'Between-score outcome variance, $100 R^2$ (%)',ylabel='Width reduction (%)',xlim=(-3,90))
    ax.legend(fontsize=8,frameon=False,loc='upper left',ncols=2)
    fig.savefig(out/'crossover.pdf',metadata={'CreationDate':None, 'ModDate':None})
    plt.close(fig)

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('run',type=Path)
    p.add_argument('out',type=Path)
    args=p.parse_args()
    render(args.out,reduction(args.run))
