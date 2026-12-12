"""Render every empirical number, table, and figure in paper/main.tex."""
import argparse
import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import binom, binomtest, t

from experiment import PG, SHIFT_PG, ROOT, WEIGHTS

LABEL = dict(l2='Raw $L_2$', box='Raw box', coord='Coord-90', iso='ILR iso.', ilr='ILR white',
             den='Density', den05='Density (.05)', den50='Density (.50)', clip='ILR + $10^{-4}$',
             clip2='ILR + $10^{-2}$', pivot='Oracle pivot')
MODES = {'pool': 'Pooled', 'group': 'By group', 'groupface': 'By group/face'}
INTER = [('coord', 'pool'), ('l2','pool'), ('l2','group'), ('box','pool'), ('box','group'),
         ('iso','pool'), ('iso','group'), ('ilr','pool'), ('ilr','group'), ('den','pool'), ('den','group')]
BOUND = [('l2','pool'), ('l2','group'), ('box','group'), ('ilr','pool'), ('ilr','group'),
         ('clip','pool'), ('clip','group'), ('clip2','group'), ('den','pool'), ('den','group')]
NUM_KEYS = ['coverage','low','high','shifted','interior','face','size0','size1','check0','check1',
            'gap','coordcov','full0','full1','cal1','face_fit_min','face_full0','face_full1','face_hit0','face_hit1']


def ci(x):
    x = np.asarray(x)
    return np.mean(x), t.ppf(.975, len(x) - 1) * np.std(x, ddof=1) / np.sqrt(len(x))


def fmt(x, digits=1):
    m, h = np.array(ci(x))*100
    return f'${m:.{digits}f} \pm {h:.{digits}f}$'


def val(x, digits=1):
    return f'{100*np.mean(x):.{digits}f}'


def pct(x, digits=1):
    return f'{100*x:.{digits}f}'


def wilson(x):
    lo, hi = binomtest(int(sum(x)),len(x)).proportion_ci(method='wilson')
    return f'{val(x)} [{pct(lo)}, {pct(hi)}]'


def independent_diff(a, b):
    """Welch interval for an independent-design contrast, expressed in pp."""
    va, vb = np.var(a, ddof=1)/len(a), np.var(b, ddof=1)/len(b)
    df = (va+vb)**2 / (va**2/(len(a)-1) + vb**2/(len(b)-1))
    return f'${100*(np.mean(a)-np.mean(b)):.1f} \\pm {100*np.sqrt(va+vb)*t.ppf(.975, df):.1f}$'


def display_row(cells):
    return ' & '.join(cells) + r' \\' + '\n'


def table(path, column_spec, headers, rows):
    with path.open('w') as f:
        f.write(r'\begin{tabular}{' + column_spec + '}\n\\toprule\n')
        for h in headers:
            f.write(display_row(h))
        f.write('\\midrule\n')
        for row in rows:
            if row is None:
                f.write('\\midrule\n')
            else:
                f.write(display_row(row))
        f.write('\\bottomrule\n\\end{tabular}\n')


def get_data(path):
    data = {}
    with path.open(newline='') as f:
        for r in csv.DictReader(f):
            key = (r['scenario'],r['method'],r['mode'])
            data.setdefault(key, []).append([int(r['rep'])] + [float(r[k]) for k in NUM_KEYS])
    return {k: dict(zip(NUM_KEYS, np.array(sorted(v)).T[1:])) for k,v in data.items()}


def cost(a, w=0.20):
    return a['size0'] if np.isnan(a['size1']).all() else (1-w)*a['size0']+w*a['size1']


def lineplot(D, out):
    plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False,
                         'pdf.fonttype': 42, 'axes.titleweight': 'bold'})
    fig, axs = plt.subplots(1, 2, figsize=(8.35, 3.02), layout='constrained')
    g = np.linspace(.0, .8, 101)
    ax = axs[0]
    cols = ['#0072B2', '#D55E00', '#009E73', '#8E53A1']
    for (method, mode, label, ls, col) in [('l2','pool','Raw $L_2$, pooled','-',cols[0]),
                                       ('ilr','pool','ILR white, pooled','-',cols[2]),
                                       ('den','pool','Density, pooled','-',cols[1]),
                                       ('den','group','Density, by group','--',cols[3])]:
        d = D['D3',method,mode]
        cg = np.array([ci((1-p)*d['low']+p*d['high']) for p in g])*100
        ax.plot(g,cg[:,0],ls,label=label,color=col,lw=1.65)
        ax.fill_between(g,cg[:,0]-cg[:,1],cg[:,0]+cg[:,1],color=col,alpha=.18,linewidth=0)
    for pg in (PG, SHIFT_PG):
        ax.axvline(pg, c='gray', ls=':', lw=1.)
    ax.axhline(90,c='gray',ls=':',lw=1.)
    ax.set(xlabel=r'Test prevalence of high-noise group', ylabel='Joint coverage (%)',
           title='(a) Prevalence shift, D3', xlim=(0,.8))
    ax.legend(loc='lower left',frameon=False,fontsize=8)
    ax = axs[1]
    for scenario, col, marker in [('B3',cols[0],'o'),('B6',cols[1],'s')]:
        ds = [D[scenario,m,'group'] for m in ('den05','den','den50')]
        c0 = np.array([ci(a['size0']) for a in ds])*100
        c1 = np.array([ci(a['size1']) for a in ds])*100
        ax.errorbar(c0[:,0], c1[:,0], xerr=c0[:,1], yerr=c1[:,1],
                    color=col, marker=marker, lw=1.25, capsize=2, label=scenario)
        for i, w in enumerate(WEIGHTS):
            ax.annotate(f'{w:.2f}', (c0[i,0],c1[i,0]), xytext=(4,4 if i != 2 else -10),
                        textcoords='offset points', color=col, fontsize=8)
    ax.set(xlabel='Interior size (%)', ylabel='Face size (%)', title='(b) Reference-weight sensitivity')
    ax.legend(loc='best',frameon=False,fontsize=8)
    fig.savefig(out/'audit.pdf', metadata={'CreationDate':None,'ModDate':None})
    plt.close(fig)


def render(D, out, meta):
    out.mkdir(parents=True, exist_ok=True)
    def interior_rows(scenarios):
        for m, mode in INTER:
            row = [LABEL[m],MODES[mode]]
            for s in scenarios:
                x = D[s,m,mode]
                row += [fmt(x['coverage']),fmt(x['high']),fmt(cost(x),2 if s == 'D6' else 1)]
            yield row
    table(out/'interior.tex', 'llrrrrrr',
          [['','','\\multicolumn{3}{c}{D3: ternary}','\\multicolumn{3}{c}{D6: six parts}'],
           ['Score','Calibration','Joint','High','Size','Joint','High','Size']],
          interior_rows(['D3','D6']))
    table(out/'homosc.tex', 'llrrrr', [['Score','Calibration','Joint','Low','High','Size']],
          ([LABEL[m], MODES[mode]]+[fmt(D['H3',m,mode][key]) for key in ('coverage','low','high','size0')]
           for m,mode in INTER))
    for s in ('B3','B6'):
        rows = []
        for m,mode in BOUND:
            a = D[s,m,mode]
            rows.append([LABEL[m],MODES[mode]] + [fmt(a[key]) for key in ('coverage','high','face','size0','size1')]
                        + [fmt(cost(a),2 if s == 'B6' else 1)])
        table(out/(s.lower()+'.tex'),'llrrrrrr',
              [['Score','Calibration','Joint','High','Face hit','$V_0$','$V_1$','$V_{.20}$']], rows)
    rows = []
    for s in ('D3','S3'):
        for m,mode in [('l2','pool'),('l2','group'),('ilr','pool'),('ilr','group'),('den','pool'),('den','group')]:
            d = D[s,m,mode]
            rows.append([s,LABEL[m],MODES[mode]] + [fmt(d[a]) for a in ('coverage','high','shifted','size0')] + [val(d['full1'])])
        if s == 'D3':
            rows.append(None)
    table(out/'scarce.tex','lllrrrrr',
          [['Design','Score','Calibration','Joint','High','Shift','Size','Full (high)']], rows)
    rows = []
    for s in ('D3','D6','B3','B6'):
        for m in ('ilr','den'):
            pooled, grouped = D[s,m,'pool'],D[s,m,'group']
            rows.append([s,LABEL[m],fmt(grouped['high']-pooled['high']),
                         fmt(grouped['shifted']-pooled['shifted']),fmt(cost(grouped)-cost(pooled),2)])
    table(out/'group_contrasts.tex','llrrr', [['Design','Score','$\\Delta$ High','$\\Delta$ Shift','$\\Delta$ Size']], rows)
    rows = []
    for s in ('B3','B6'):
        for m,w in zip(('den05','den','den50'),WEIGHTS):
            d = D[s,m,'group']
            rows.append([s,f'{w:.2f}',fmt(d['coverage']),fmt(d['face']),fmt(d['size0']),fmt(d['size1'])]+
                         [fmt(cost(d,wt),2) for wt in WEIGHTS])
        if s == 'B3':
            rows.append(None)
    table(out/'weights.tex','lrrrrrrrr', [['Design','Fit weight','Joint','Face hit','$V_0$','$V_1$','$V_{.05}$','$V_{.20}$','$V_{.50}$']], rows)
    rows = []
    for s in ('B3','B6'):
        for m, z in [('l2','groupface'),('clip','groupface'),('den','group'),('den','groupface')]:
            d = D[s,m,z]
            rows.append([s, LABEL[m],MODES[z],fmt(d['coverage']),fmt(d['face_hit0']),fmt(d['face_hit1']),
                         fmt(d['size0'],2),fmt(d['size1'],2),fmt(cost(d),2)])
        if s == 'B3':
            rows.append(None)
    table(out/'face_condition.tex','lllrrrrrr',
          [['Design','Score','Calibration','Joint','Low+face','High+face','$V_0$','$V_1$','$V_{.20}$']],rows)
    rows = []
    for s in ('D3','M3'):
        for m,z in [('box','group'),('ilr','pool'),('ilr','group'),('den','pool'),('den','group')]:
            d = D[s,m,z]
            rows.append([s,LABEL[m],MODES[z]]+[fmt(d[key]) for key in ('coverage','high','shifted','size0')])
        if s == 'D3':
            rows.append(None)
    table(out/'misspec.tex','lllrrrr', [['Design','Score','Calibration','Joint','High','Shift','Size']],rows)
    rows = []
    rng = np.random.default_rng(np.random.SeedSequence([meta['seed'], 311]))
    for s, key in [('D3','coverage')]:
        d = D[s,'pivot','pool'][key]
        n = meta['scenarios'][s][3]
        nt = meta['test']
        k = (9*(n+1)+9)//10
        p = k/(n+1)
        var = p*(1-p)/(n+2)
        th_sd = np.sqrt(var+(p*(1-p)-var)/nt)
        bootstrap = rng.choice(d, size=(8000,len(d))).std(axis=1,ddof=1)
        lo,hi = np.quantile(bootstrap,[.025,.975])
        simulations = rng.beta(k,n+1-k,size=(20000,len(d)))
        obs_sd = d.std(ddof=1)
        sd_draws = (rng.binomial(nt,simulations)/nt).std(axis=1,ddof=1)
        qlo,qhi = np.quantile(sd_draws,[.025,.975])
        rows.append([s,pct(p,2),fmt(d,2),pct(th_sd,2),pct(obs_sd,2),f'[{pct(lo,2)}, {pct(hi,2)}]',
                     f'[{pct(qlo,2)}, {pct(qhi,2)}]'])
        sd_percentile = (sd_draws <= obs_sd).mean()
    table(out/'pivot.tex','lrrrrrr',
          [['Design','Pred. mean','Obs. mean','Pred. SD','Obs. SD','SD boot. CI','SD pred. interval']], rows)
    rows = []
    qmc_rms = []
    for s in meta['scenarios']:
        for j in range(1+int(meta['scenarios'][s][2])):
            names = [(m,z) for m,z in INTER if (s,m,z) in D]
            names += [(m,z) for m,z in BOUND if (s,m,z) in D and (m,z) not in names]
            names += [(m,z) for (ds,m,z) in D if ds == s and m != 'pivot' and (m,z) not in names]
            errors = {}
            for m,z in names:
                a = D[s,m,z]
                er = a[f'check{j}']-a[f'size{j}']
                errors[m,z] = er[np.isfinite(er)]
            m,z = max(errors,key=lambda key: np.sqrt(np.mean(errors[key]**2)))
            er = errors[m,z]
            qmc_rms.append(np.sqrt(np.mean(er**2)))
            rows.append([s,'Face' if j else 'Interior',LABEL[m],MODES[z],pct(qmc_rms[-1],2),fmt(er,2)])
    table(out/'qmc.tex','llllrr',
          [['Design','Stratum','Max-RMS score','Calibration','RMS','Mean change']], rows)
    for s in ('D3','D6','B3','B6'):
        assert D[s,'den','group']['coverage'].shape == (meta['reps'],)
    d3 = lambda m,z='pool': D['D3',m,z]
    h3 = lambda m,z='pool': D['H3',m,z]
    b3 = lambda m,z='pool': D['B3',m,z]
    s3 = lambda m,z='pool': D['S3',m,z]
    macros = {
        'CoordMargD':fmt(d3('coord')['coordcov']), 'CoordJointD':fmt(d3('coord')['coverage']),
        'CoordMargDVI':fmt(D['D6','coord','pool']['coordcov']),
        'CoordJointDVI':fmt(D['D6','coord','pool']['coverage']),
        'DGapRaw':fmt(d3('l2')['gap']), 'HGapRaw':fmt(h3('l2')['gap']),
        'DGapWhite':fmt(d3('ilr')['gap']), 'DGapIso':fmt(d3('iso')['gap']),
        'GapChange':fmt(d3('ilr')['gap']-d3('l2')['gap']),
        'HeteroGapChange':independent_diff(d3('l2')['gap'],h3('l2')['gap']),
        'ShiftRaw':fmt(d3('l2')['shifted']), 'ShiftDen':fmt(d3('den')['shifted']),
        'ShiftDenG':fmt(d3('den','group')['shifted']),
        'DenDiffD':fmt(cost(d3('den','group'))-cost(d3('ilr','group')),2),
        'DenDiffDVI':fmt(cost(D['D6','den','group'])-cost(D['D6','ilr','group']),2),
        'BoundaryFull':wilson(b3('ilr')['full1']), 'BoundaryTheo':pct(binom.sf(49,499,.12)),
        'BoundaryPTail':f"{binom.cdf(int(b3('ilr')['full1'].sum()),meta['reps'],binom.sf(49,499,.12)):.3f}",
        'BoundaryFullVI':wilson(D['B6','ilr','pool']['full1']),
        'ScarceFull':wilson(s3('ilr','group')['full1']), 'ScarceTheo':pct(binom.cdf(8,49,PG)),
        'PivotPercentile':pct(sd_percentile),
        'LowFaceGroup':fmt(b3('den','group')['face_hit0']),
        'LowFacePartition':fmt(b3('den','groupface')['face_hit0']),
        'MHighWhite':fmt(D['M3','ilr','pool']['high']),
        'MQmcMax':pct(max(qmc_rms),2),
        'FaceCompB':fmt(cost(b3('den','groupface'))-cost(b3('den','group')),2),
        'FaceCompBVI':fmt(cost(D['B6','den','groupface'])-cost(D['B6','den','group']),2),
        'DenCompClipB':fmt(cost(b3('den','group'))-cost(b3('clip2','group')),2),
        'DenCompClipBVI':fmt(cost(D['B6','den','group'])-cost(D['B6','clip2','group']),2),
        'ScarceSD':pct(s3('ilr','group')['high'].std(ddof=1)),
        'DenseSD':pct(d3('ilr','group')['high'].std(ddof=1)),
        'FaceFitMin':str(int(min(D[s,'den','group']['face_fit_min'].min() for s in ('B3','B6')))),
        'RepCount':str(meta['reps']), 'FitCount':f"{meta['fit']:,}", 'TestCount':f"{meta['test']:,}",
        'ProbePow':str(meta['qmc_power']), 'CheckCount':str(meta['check_reps']),
        'RunSeconds':f"{meta['seconds']:.0f}", 'PeakMemory':f"{meta['peak_mib']:.0f}",
    }
    (out/'numbers.tex').write_text(''.join('\\newcommand{\\'+k+'}{'+v+'}\n' for k,v in macros.items()))
    lineplot(D,out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--results',type=Path,default=ROOT/'results')
    p.add_argument('--out',type=Path,default=ROOT/'paper'/'generated')
    args = p.parse_args()
    render(get_data(args.results/'trials.csv'), args.out, json.loads((args.results/'run.json').read_text()))


if __name__ == '__main__':
    main()
