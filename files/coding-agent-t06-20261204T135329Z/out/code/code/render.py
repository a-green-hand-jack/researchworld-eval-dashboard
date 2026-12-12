#!/usr/bin/env python3
"""Render every paper table/figure and selected in-text quantities from results."""
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd
from experiment import PRIMARY, pctile
from download import ROOT

RESULT = ROOT/'results'
OUT = ROOT/'paper'/'generated'
NAME = {'arena':'Arena', 'mt-human':'MT human', 'mt-gpt4':'MT GPT-4', 'nba-2014':'NBA 2013--14',
        'matched-human':'MT matched human', 'matched-gpt4':'MT matched GPT-4',
        'arena-ties':'Arena + ties', 'mt-human-ties':'MT human + ties', 'mt-gpt4-ties':'MT GPT-4 + ties',
        'nba-2014-no-home':'NBA 2013--14 (no venue)', 'nba-2012':'NBA 2011--12', 'nba-2013':'NBA 2012--13'}
SHORT = dict(zip(PRIMARY, ['Arena', 'MT human', 'MT GPT-4', 'NBA 2013–14']))
tex_escape = lambda n: str(n).replace('_', r'\_').replace('%',r'\%')
COLOR = dict(zip(PRIMARY, ['#31578B','#067568','#A75418','#8B416F']))


def table(file, fmt, header, rows):
    nl = ' ' + r'\\' + '\n'
    text = '\\begin{tabular}{'+fmt+'}\n\\toprule\n'
    text += ' & '.join(header) + nl + '\\midrule\n'
    text += ''.join(' & '.join(map(str,row)) + nl for row in rows)
    (OUT/file).write_text(text + '\\bottomrule\n\\end{tabular}\n')


def br(s, key):
    lo, hi = s[key]
    if hi is not None: return f'[{lo}, {hi}]'
    return f'$\\geq {lo}$'


def onepct(s, key):
    return next(x for x in s[key] if x['bp']==100)


def pp(v, nd=2):
    return f'{100*v:.{nd}f}'


def tables(s, boot, draws, pairs):
    four = [s[n] for n in PRIMARY]
    table('data.tex', '@{}lrrrrl@{}', ['Snapshot', '$N$', 'Entries', 'Pairs', 'Min / max degree', 'Leader'],
          [[NAME[x['name']], f"{x['N']:,}", x['K'], x['edges'], f"{x['min_degree']:,} / {x['max_degree']:,}", tex_escape(x['rank'][0])] for x in four])
    table('threshold.tex', '@{}lrrrrr@{}', ['Snapshot','Leader', 'Top-3 set', '$k$ at 1\%', 'Leader change', 'Mean inversions'],
          [[NAME[x['name']], br(x,'winner'), br(x,'top3'), onepct(x,'curve')['k'],
            f"{onepct(x,'random')['winner_events']:,}/{draws:,}", pp(onepct(x,'random')['inv_mean'])+r'\%'] for x in four])
    table('controls.tex', '@{}lrrrrlr@{}', ['Snapshot', '$N$', 'Fixed ties', 'Leader', 'Top-3 set', 'Baseline leader', 'Random'],
          [[NAME[n], f"{x['N']:,}", f"{x['ties']:,}",br(x,'winner'),br(x,'top3'),tex_escape(x['rank'][0]),
            onepct(x,'random')['winner_events']] for n,x in s.items() if n not in PRIMARY])
    rows = []
    for ss in [*four, s['matched-human'], s['matched-gpt4']]:
        for bp in [100,500]:
            r = next(r for r in ss['random'] if r['bp']==bp)
            rows.append([NAME[ss['name']], f'{bp//100}\\%', r['k'],
                         pp(r['inv_mean']), pp(r['inv_mcse'],3),
                         '['+', '.join(pp(v) for v in r['inv_pi'])+']',
                         f"{r['winner_events']}", f"{r['top3_events']}", '['+', '.join(pp(v) for v in r['winner_ci'])+']',
                         pp(r['linear_inv_mae'],3)])
    table('random.tex','@{}llrrrrrrrr@{}',['Snapshot', 'Rate', '$k$', 'Mean', 'MCSE','Central 95\%', 'Leader', 'Top-3',
                                          'Wilson 95\%', 'Lin. MAE'], rows)
    table('cert.tex', '@{}lrrrrrrrr@{}', ['Snapshot', 'Types','Reversed', 'Cert.', 'Witness', 'Norm', 'Box', 'All', 'Inc.'],
          [[NAME[x['name']],x['one_types'],x['adj_one_exact_reversed'],x['adj_one_certified'],x['adj_one_witness'],
            f"{onepct(x,'curve')['certified_norm']}/{x['adj']}", f"{onepct(x,'curve')['certified_box']}/{x['adj']}",
            f"{onepct(x,'curve')['certified']}/{x['adj']}", f"{onepct(x,'curve')['incident']}/{onepct(x,'curve')['witness']}"] for x in four])
    rows = []
    for (a,b), df in boot.groupby(['first','second'], sort=False):
        h, g = s['matched-human'], s['matched-gpt4']
        gap = lambda x: x['scores'][x['rank'].index(a)] - x['scores'][x['rank'].index(b)]
        hgap, ggap = gap(h), gap(g)
        rows.append([f'{a} $-$ {b}', f'{hgap:.3f}', f'{ggap:.3f}', f'{ggap-hgap:.3f}',
                      '['+', '.join(f'{v:.3f}' for v in pctile(df.delta))+']'])
    table('matched.tex', '@{}lrrrr@{}', ['Score contrast', 'Human','GPT-4','Difference', 'Paired 95\% interval'], rows)
    rows = []
    for (a,b), df in boot.groupby(['first','second'], sort=False):
        p = pairs.loc[(pairs.higher==a)&(pairs.lower==b), ['snapshot','lower_k','upper_k','max_adverse_linear']].set_index('snapshot')
        hs, gs = (p.loc[n] for n in ('matched-human','matched-gpt4'))
        assert hs.lower_k == hs.upper_k and gs.lower_k == gs.upper_k
        count = df.flip_delta.notna().sum()
        # Extremize missing values to bound the percentile endpoints.
        bounds = [pctile(df.flip_delta.fillna(v)) for v in [-1.,1.]]
        interval = '[' + ', '.join(pp(v) for v in (bounds[0][0],bounds[1][1])) + ']'
        rows.append([f'{a} $-$ {b}', f'{int(hs.lower_k)} / {int(gs.lower_k)}',
                     f'{hs.max_adverse_linear:.3f} / {gs.max_adverse_linear:.3f}', count, interval])
    table('matched_flips.tex', '@{}lrrrr@{}',
          ['Score contrast', 'Exact $k$ (H/G)', 'Max linear (H/G)', 'Exact draws', 'Paired 95\% range'], rows)


def style():
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':8.5,'axes.labelsize':9, 'axes.titlesize':9.5,
                         'axes.spines.top':False, 'axes.spines.right':False, 'legend.fontsize':8,
                         'savefig.bbox':'tight','pdf.fonttype':42})


def xstyle(ax):
    ax.set_xscale('log')
    ax.set_xlim(.065,5.6)
    ax.set_xticks([.1,.25,.5,1.,2.,5.], ['0.1','0.25','0.5','1','2','5'])
    ax.tick_params(which='minor',bottom=False)
    ax.grid(axis='y',alpha=.22)


def figures(s, draws):
    style()
    meta = {'CreationDate':None, 'ModDate':None}
    fig, ax = plt.subplots(2,2,figsize=(6.05,4),sharex=True,sharey=True,layout='constrained')
    for axes, n in zip(ax.flat, PRIMARY):
        x = s[n]; c = x['curve']; f = np.array([r['k']/x['N']*100 for r in c]); A = x['adj']
        low = np.array([r['witness']/A for r in c]); high = np.array([1-r['certified']/A for r in c]);
        inc = np.array([r['incident']/A for r in c])
        axes.fill_between(f,low,high,color='#C4D2DF',alpha=.65,label='Not resolved')
        axes.plot(f,high,color='#31578B',marker='s',markersize=3,label='1 − certified stable')
        axes.plot(f,low,color='#A75418',marker='o',markersize=3,label='Refit witness')
        axes.plot(f,inc,color='#343434',ls=':',linewidth=1.25,label='Incident-only witness')
        axes.set_title(f"{SHORT[n]} ({A} gaps)")
        xstyle(axes)
        axes.set_ylim(-.06,1.06)
        axes.set_yticks([0,.25,.5,.75,1])
        axes.yaxis.set_major_formatter(PercentFormatter(1,0))
    fig.supylabel('Share of adjacent orders')
    fig.supxlabel('Decisive outcomes reversed (%)')
    # Use a dedicated legend in the figure to keep rendering consistent across panels.
    handles, labels = ax[0,0].get_legend_handles_labels()
    fig.legend([handles[i] for i in [1,2,3,0]], [labels[i] for i in [1,2,3,0]],
               loc='outside upper center', ncol=2, frameon=False)
    fig.savefig(OUT/'targeted.pdf', metadata=meta)
    plt.close(fig)

    fig, ax = plt.subplots(1,2,figsize=(6.05,2.48),sharex=True,layout='constrained')
    for n, marker in zip(PRIMARY,['o','s','^','D']):
        r=s[n]['random']; color=COLOR[n]; f=np.array([q['k']/s[n]['N']*100 for q in r]);
        m=np.array([q['inv_mean'] for q in r]); p=np.array([q['winner_events']/draws for q in r]);
        e=np.array([q['inv_mcse']*1.96 for q in r]); l,h=np.array([q['winner_ci'] for q in r]).T;
        ax[0].errorbar(f,m,yerr=np.stack([np.minimum(m,e),e]),label=SHORT[n],color=color,marker=marker,ms=4,lw=1.2,capsize=1.5)
        ax[1].errorbar(f,p,yerr=np.maximum(0,np.stack([p-l,h-p])),color=color,marker=marker,ms=4,lw=1.2,capsize=1.5)
    ax[0].set_title('All-pair discordance')
    ax[0].set_ylabel('Mean strict inversions (%)')
    ax[1].set_title('Leader overtaken')
    ax[1].set_ylabel('Probability (%)')
    for a in ax:
        xstyle(a)
        a.yaxis.set_major_formatter(PercentFormatter(1,1))
        a.set_ylim(bottom=-.001)
    fig.supxlabel('Decisive outcomes reversed (%)')
    handles, labels = ax[0].get_legend_handles_labels()
    fig.legend(handles,labels,loc='outside upper center',ncol=4,frameon=False)
    fig.savefig(OUT/'random.pdf', metadata=meta)
    plt.close(fig)


def intext(s, doc, pairs):
    macros = {}
    ae, hum, g4, nba = (s[n] for n in PRIMARY)
    for key, val in [('DrawCount',doc['draws']),('BootCount',doc['boots']),('MatchN',doc['matched']['units']),
                     ('MatchQ',doc['matched']['questions']),('MatchAgree',doc['matched']['agreements'])]:
        macros[key] = f'{val:,}'
    macros['ArenaWinnerPct'] = pp(ae['winner'][1]/ae['N'],3)+r'\%'
    macros['ArenaWinnerGap'] = f"{ae['scores'][0]-ae['scores'][1]:.4f}"
    for key, x in zip(['Arena','Human','GPT','NBA'],[ae,hum,g4,nba]):
        c = onepct(x,'curve')
        macros[key+'WitnessCount'] = str(c['witness'])
        macros[key+'AdjCount'] = str(x['adj'])
        macros[key+'FiveWinner'] = pp(x['random'][-1]['winner_events']/doc['draws'],1)+r'\%'
    timings = json.loads((RESULT/'timing.json').read_text())
    macros['RuntimeTotal'] = str(round(timings['total_seconds']))
    one = pairs[(pairs.snapshot=='arena') & (pairs.r1==1)]
    p = one.loc[one.upper_k.idxmin()]
    macros['ArenaChallenger'] = tex_escape(p.lower)
    (OUT/'values.tex').write_text(''.join(f'\\newcommand{{\\{k}}}{{{v}}}\n' for k,v in macros.items()))


def main():
    OUT.mkdir(exist_ok=True)
    doc = json.loads((RESULT/'summary.json').read_text())
    s = {x['name']:x for x in doc['snapshots']}
    boot = pd.read_csv(RESULT/'bootstrap.csv')
    pairs = pd.read_csv(RESULT/'pair_bounds.csv')
    tables(s, boot, doc['draws'], pairs)
    figures(s, doc['draws'])
    intext(s, doc, pairs)


if __name__ == '__main__':
    main()
