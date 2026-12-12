"""Turn saved analysis output into all typeset tables, figures, and text numbers."""
import csv
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'results'
GEN = ROOT / 'paper' / 'generated'
BOARD = {'HELM': 'HELM--MMLU', 'Open': 'Open LLM'}
RULE = {'mean': 'Mean', 'majority': 'Majority', 'minimum': 'Minimum', 'midpoint': 'Midpoint'}
MARK = {'mean': 'o', 'majority': 'D', 'minimum': '^'}
COLOR = {'mean': '#234b93', 'majority': '#037d67', 'minimum': '#b94723'}


def fmt(x, places=2):
    return '--' if x is None else f'{x:.{places}f}'


def pct(x, places=1):
    return fmt(100*x, places) + r'\%'


def interval(q, transform, delim=(' [', ']')):
    return delim[0] + ', '.join(map(transform, q)) + delim[1]


def tab(name, spec, heads, groups):
    sep = ' & '
    end = ' ' + '\\'*2 + '\n'
    text = (r'\begin{tabular}{'+spec+'}\n\\toprule\n' + sep.join(heads) + end + '\\midrule\n')
    for i, g in enumerate(groups):
        if i:
            text += '\\midrule\n'
        for row in g:
            text += sep.join(map(str, row)) + end
    text += '\\bottomrule\n\\end{tabular}\n'
    (GEN / (name+'.tex')).write_text(text)


def tables(d):
    core, stress, controls, cal = [], [], [], []
    for b, a in d['boards'].items():
        n = a['info']['near']
        core.append([[BOARD[b] if i == 0 else '', RULE[r],
                      fmt(z['k_med'], 1)+interval(z['k_iqr'], lambda y: fmt(y, 1)),
                      fmt(z['c_med'])+interval(z['c_iqr'], fmt), fmt(z['cap_half']),
                      fmt(100*z['diag_half']/n, 1), fmt(100*z['blind'], 1) +
                      (r' $\pm$ ' + fmt(1.96*100*z['blind_se'], 1) if z['blind_se'] else '')]
                     for i, (r, z) in enumerate(a['near'].items())])
        stress.append([])
        for i, (r, z) in enumerate(a['pairs'].items()):
            def pct_num(y):
                return fmt(100*y, 1)
            bands = a['deletion']['bands'][r]
            stress[-1].append([BOARD[b] if i == 0 else '', RULE[r],
                               f"{z['tradeoff']}/{n}"+interval(bands['tradeoff'], pct_num),
                               fmt(z['break_even_med'], 1),
                               pct_num(z['diagnostic_diff'])+interval(bands['diag_diff'], pct_num),
                               f"{z['diagnostic_gains']} / {z['diagnostic_losses']}"])
        controls.append([])
        for i, (r, z) in enumerate(a['near'].items()):
            u = a['matched'][r]
            p = a['all'][r]
            c = next(row for row in a['calibration'] if row['rule'] == r and row['scenario'] == 'equal gap +5')
            def tuple_fmt(e):
                return fmt(e['k_med'], 1)+', '+fmt(e['c_med'])
            controls[-1].append([BOARD[b] if i == 0 else '', RULE[r],
                                 tuple_fmt(c), tuple_fmt(u), tuple_fmt(p['full']),
                                 pct(p['diag']['half']/p['diag']['n']), fmt(z['price_med'])])
        cal.append([])
        kinds = ('headroom cap 0.1', 'headroom cap 0.25', 'headroom cap 0.5', 'win margin 0', 'win margin 1')
        for i, r in enumerate(a['near']):
            cols = {z['scenario']: z for z in a['calibration'] if z['rule'] == r}
            cells = [pct(cols[s]['half']/n) for s in kinds[:3]] + [tuple_fmt(cols[s]) for s in kinds[3:]]
            cal[-1].append([BOARD[b] if i == 0 else '', RULE[r], *cells])
    tab('core', 'llrrrrr', ['Board', 'Rule', r'$K^*$', r'$C^*$ (pp)', r'$c^*_{1/2}$',
                              r'Optimal (\%)', r'Blind (\%)'], core)
    tab('paired', 'llrrrr', ['Board', 'vs. mean', 'Tradeoff [\\%]', r'$\lambda^*$ (pp)',
                              r'$\Delta$ reach [pp]', 'Gains / losses'], stress)
    tab('controls', 'llrrrrr', ['Board', 'Rule', r'Equal $+5$ pp', 'Own decile', 'All median',
                                 'All reach', 'Priced cost'], controls)
    tab('calibration', 'llrrrrr', ['Board', 'Rule', r'$\rho=.10$', r'$\rho=.25$', r'$\rho=.50$',
                                    r'$\epsilon=0$ ($K,C$)', r'$\epsilon=1$ ($K,C$)'], cal)
    variants = []
    for label, rows in d['open_variants'].items():
        variants.append([[label if i == 0 else '', RULE[r], fmt(z['leader']), fmt(z['k_med'], 1),
                          fmt(z['c_med']), pct(z['diag_half']/z['n'])]
                         for i, (r, z) in enumerate(rows.items())])
    tab('variants', 'llrrrr', ['Scale/sample', 'Rule', 'Leader', r'$K^*$', r'$C^*$ (pp)', 'Reach'], variants)


def macros(d):
    vals = {}
    for b, a in d['boards'].items():
        info = a['info']
        vals.update({b+'Rows': info['n'], b+'Tasks': info['m'], b+'Near': info['near'],
                     b+'All': info['common'], b+'Source': info['audit']['source_rows'],
                     b+'Drop': info['m']-a['deletion']['retained'], b+'Retain': a['deletion']['retained'],
                     b+'DeleteDraws': a['deletion']['draws']})
        for r, z in a['near'].items():
            name = b+RULE[r]
            vals.update({name+'Cost': fmt(z['c_med']), name+'Scope': fmt(z['k_med'], 1),
                         name+'Reach': pct(z['diag_half']/info['near']),
                         name+'Count': z['diag_half'],
                         name+'Gap': fmt(z['gap']),
                         name+'OneTaskPct': pct(z['ceiling_one']/info['near']),
                         name+'UniformSaving': pct(z['cheaper_uniform']),
                         name+'CapFiveHalf': z['caps']['5']['half'],
                         name+'CapTwentyFull': pct(z['caps']['20']['feasible']/info['near']),
                         name+'MatchedCost': fmt(a['matched'][r]['c_med']),
                         name+'MatchedScope': fmt(a['matched'][r]['k_med'], 1)})
        for r, z in a['pairs'].items():
            name = b+RULE[r]
            vals.update({name+'Trade': z['tradeoff'], name+'TradePct': pct(z['tradeoff']/z['n']),
                         name+'Cheaper': z['cheaper'], name+'Costlier': z['costlier'],
                         name+'Switch': fmt(z['break_even_med'], 1)})
        for r in a['near']:
            z = next(row for row in a['calibration'] if row['rule'] == r and row['scenario'] == 'equal gap +5')
            vals.update({b+RULE[r]+'EqualScope': fmt(z['k_med'], 1),
                         b+RULE[r]+'EqualCost': fmt(z['c_med'])})
    vals['OpenFlag'] = d['boards']['Open']['info']['audit']['flagged_complete']
    vals['Gate'] = fmt(d['settings']['margin'], 1)
    vals['DiagnosticCap'] = d['settings']['diagnostic_cap']
    vals['BlindDraws'] = d['settings']['helm_blind_draws']
    for scale, tag in [('display', 'Display'), ('raw', 'Raw')]:
        for r, z in d['open_variants'][scale].items():
            name = 'Open'+tag+RULE[r]
            vals[name+'Reach'] = pct(z['diag_half']/z['n'])
            vals[name+'Cost'] = fmt(z['c_med'])
            vals[name+'Scope'] = fmt(z['k_med'], 1)
    (GEN / 'numbers.tex').write_text('% Generated by scripts/render.py.\n' + ''.join(
        '\\newcommand{\\'+k+'}{'+str(v)+'}\n' for k,v in vals.items()))


def figures():
    plt.rcParams.update({'font.size': 9, 'axes.titlesize': 10, 'axes.labelsize': 9,
                         'axes.spines.right': False, 'axes.spines.top': False,
                         'pdf.fonttype': 42, 'axes.axisbelow': True, 'savefig.dpi': 160})
    with (OUT/'paired_changes.csv').open() as f:
        rows = list(csv.DictReader(f))
    fig, axes = plt.subplots(2, 2, figsize=(6.45, 3.8), sharex=False, sharey=False, layout='constrained')
    for i, b in enumerate(BOARD):
        same_y = [float(z['points_saved']) for z in rows if z['board'] == b]
        same_x = [100*float(z['scope_change']) for z in rows if z['board'] == b]
        lims = (min(-1, min(same_x)-3), max(same_x)+4)
        yl = (min(-0.25, min(same_y)-0.15), max(same_y)*1.11)
        for j, r in enumerate(('majority', 'minimum')):
            ax = axes[i, j]
            data = [z for z in rows if z['board'] == b and z['rule'] == r]
            ax.set(xlim=lims, ylim=yl, title=BOARD[b]+' / '+RULE[r])
            ax.axvspan(0., lims[1], ymin=(0-yl[0])/(yl[1]-yl[0]), color='#efede1', zorder=0)
            ax.axvline(0, lw=.75, color='.45')
            ax.axhline(0, lw=.75, color='.45')
            ax.scatter([100*float(z['scope_change']) for z in data],
                       [float(z['points_saved']) for z in data], color=COLOR[r],
                       marker=MARK[r], alpha=.53 if b == 'Open' else .82,
                       s=11 if b == 'Open' else 26, linewidths=.0)
    fig.supxlabel('Extra scope relative to mean (percentage points of tasks)')
    fig.supylabel('Score effort saved vs. mean (pp)')
    fig.savefig(GEN/'paired_changes.pdf', metadata={'CreationDate': None, 'ModDate': None})
    plt.close(fig)

    with (OUT/'reachability.csv').open() as f:
        rows = list(csv.DictReader(f))
    data = {}
    for row in rows:
        b, r, c = row['board'], row['rule'], int(row['cap'])
        data.setdefault((b,r,c), []).append((int(row['k']), float(row['fraction'])))
    fig, axes = plt.subplots(2, 3, figsize=(6.45, 3.45), sharex=True, sharey=True, layout='constrained')
    for i, b in enumerate(BOARD):
        for j, c in enumerate((5, 10, 100)):
            ax = axes[i, j]
            if i == 0:
                ax.set_title(f'Cap {c} pp' if c != 100 else 'Ceiling only')
            ax.grid(alpha=.23)
            ax.set(xlim=(-.015,1.02), ylim=(-.025,1.045), yticks=(0,.5,1), xticks=(0,.5,1),
                   xticklabels=('0','50','100'), yticklabels=('0','50','100'))
            if j == 0:
                ax.set_ylabel(BOARD[b])
            for r in ('mean','majority','minimum'):
                xy = np.array(data[b,r,c])
                # Exact scores for integer support budgets. End with an open-to-left step.
                ax.step(xy[:,0]/xy[-1,0], xy[:,1], color=COLOR[r], where='post',
                        lw=1.55, ls={'mean':'-', 'majority':'--', 'minimum':':'}[r], label=RULE[r])
            if (i, j) == (0, 0):
                ax.legend(loc='lower right', frameon=False, fontsize=7, handlelength=1.55)
    fig.supxlabel('Maximum fraction of tasks changed (%)')
    fig.supylabel('Challengers able to win (%)')
    fig.savefig(GEN/'reachability.pdf', metadata={'CreationDate': None, 'ModDate': None})
    plt.close(fig)


if __name__ == '__main__':
    GEN.mkdir(exist_ok=True)
    d = json.loads((OUT/'summary.json').read_text())
    tables(d)
    macros(d)
    figures()
