"""Read saved results, validate endpoints, and produce every paper exhibit."""
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

from acquire import ROOT
from solver import RULES

BOARDS = ('helm', 'openllm')
B = {'helm': 'HELM', 'openllm': 'Open LLM'}
BR = {'helm': 'Helm', 'openllm': 'Open'}
LABEL = dict(zip(RULES, ('Mean', 'Median', 'Lower quartile')))
COLORS = dict(zip(RULES, ('#1b5a81', '#ae3d22', '#287956')))
LINES = dict(zip(RULES, ('-', '--', ':')))


def read(p):
    with p.open(newline='') as f:
        return list(csv.DictReader(f))


def unique(seq):
    seq = list(seq)
    assert len(seq) == 1, len(seq)
    return seq[0]


def rows_to_tex(rows):
    return ''.join(' & '.join(row) + r' \\' + '\n' for row in rows)


def pct(x):
    return f'{100*x:.1f}'


def cost(x):
    return pct(x) if np.isfinite(x) else r'$\infty$'


def medk(x):
    return f'{x:g}' if np.isfinite(x) else r'$\infty$'


def signed(p):
    return f'{100*p:+.1f}'.rstrip('0').rstrip('.') if abs(p) > 1e-10 else '0'


def ran(lo, hi):
    return f'[{signed(lo)}, {signed(hi)}]'


def render(out, dst):
    dst.mkdir(parents=True, exist_ok=True)
    t, p, a, random, g = (read(out / (name + '.csv')) for name in
                         ('targets', 'perturbations', 'ablations', 'random', 'profiles'))
    meta = json.loads((out / 'metadata.json').read_text())
    summary, robust, extra, total, scoretab, deletion, headline = [], [], [], [], [], [], []
    macros = {}
    for board in BOARDS:
        m = meta[board]
        n, d, b, n0 = m['main'], m['d'], m['b'], m['census']
        word = BR[board]
        macros.update({word+k: str(m[v]) for k,v in [('Roster','n'),('Cols','d'),('Breadth','b'),('Census','census'),
                                                      ('LeaderCount', 'leader_distinct')]})
        scoretab.append([B[board], f'{m["source_rows"]:,}', f'{m["n"]:,}', str(d), str(n0),
                         *(pct(m['thresholds'][r]) for r in RULES)])
        members = {r: sorted((z for z in t if z['board'] == board and z['rule'] == r),
                             key=lambda a: int(a['cohort_order'])) for r in RULES}
        assert all(len(x) == n0 for x in members.values())
        assert len({tuple(z['target'] for z in x) for x in members.values()}) == 1
        w = {r: np.asarray([int(z['success']) for z in x[:n]], dtype=bool) for r,x in members.items()}
        v = {r: np.array([float(z['min_total_gain']) for z in x[:n]]) for r,x in members.items()}
        for r in RULES:
            x = members[r][:n]
            failpass = int(w[r].sum())
            k = np.array([float(z['min_tasks_at_cap']) for z in x])
            c = np.array([float(z['min_abs_cap_at_b']) for z in x])
            assert np.array_equal(k <= b, w[r]) and np.array_equal(np.isfinite(v[r]), w[r])
            rr = unique(s for s in random if s['board'] == board and s['rule'] == r)
            pp = float(rr['fraction'])
            assert pp <= failpass / n + 1e-12
            rand = pct(pp)
            if board == 'helm':
                rand += f" [{pct(float(rr['low']))}, {pct(float(rr['high']))}]"
            any_k = int(np.isfinite(k).sum()); any_c = int(np.isfinite(c).sum())
            summary.append([B[board] if r == 'mean' else '', LABEL[r], f'{failpass}/{n}',
                            medk(np.median(k)), cost(np.median(c)), rand])
            all_w = sum(int(z['success']) for z in members[r])
            total.append([B[board] if r == 'mean' else '', LABEL[r], f'{all_w}/{n0}',
                          f'{any_k}/{n}', f'{any_c}/{n}', cost(np.median(v[r][w[r]])) if failpass else '--'])
            base = unique(z for z in a if z['board'] == board and z['setting'] == 'base' and z['rule'] == r)
            assert failpass == int(base['wins']) and int(base['already']) == 0
            mname = r.title()
            macros[word+mname+'Wins'] = str(failpass)
            macros[word+mname+'Rand'] = pct(pp)
            macros[word+mname+'AllBreadth'] = str(any_k)
            macros[word+mname+'AllCap'] = str(any_c)
            macros[word+mname+'MinK'] = medk(np.median(k))
            macros[word+mname+'MinC'] = cost(np.median(c))
            macros[word+mname+'CensusWins'] = str(all_w)
            for axis, xv in [('breadth', b), ('abs_cap', m['cap'])]:
                z = unique(z for z in g if z['board'] == board and z['axis'] == axis and z['rule'] == r and float(z['value']) == xv)
                assert int(z['wins']) == failpass
            metrics = {'board': board, 'subset': 'fixed_top20_nonwinners', 'rule': r, 'b': b,
                       'cap_unit': m['cap'], 'rank_margin_unit': m['margin'], 'n': n, 'first': failpass,
                       'median_min_tasks_at_cap': float(np.median(k)),
                       'median_min_cap_at_b_unit': float(np.median(c)),
                       'random_mean_fraction': pp, 'random_low': rr['low'], 'random_high': rr['high'],
                       'census_n': n0, 'census_first': all_w}
            if r != 'mean':
                diff = float(w[r].mean() - w['mean'].mean())
                plus, minus = (int(np.sum(w[i] & ~w[j])) for i,j in [(r,'mean'),('mean',r)])
                assert abs(diff - (plus-minus)/n) < 1e-12
                drop = [z for z in p if z['board'] == board and z['rule'] == r and z['design'] == 'drop_one']
                assert len(drop) == d
                for z in drop:
                    assert abs(float(z['contrast'])-(int(z['plus'])-int(z['minus']))/n)<1e-12
                x = [float(z['contrast']) for z in drop]
                large = [float(z['contrast']) for z in p if z['board'] == board and z['rule'] == r and z['design'] == 'drop_11']
                assert len(large) == (400 if board == 'helm' else 0)
                large_range = ran(*np.quantile(large, [.05,.95])) if large else '--'
                robust.append([B[board] if r == 'median' else '', LABEL[r], f'{plus}/{minus}', signed(diff),
                               signed(np.median(x)), ran(min(x),max(x)), large_range])
                macros[word+mname+'Diff'] = signed(diff)
                macros[word+mname+'DropRange'] = ran(min(x),max(x))
                macros[word+mname+'DropWide'] = large_range
                common = w[r] & w['mean']
                macros[word+mname+'Joint'] = str(int(common.sum()))
                macros[word+mname+'JointGain'] = pct(np.median((v[r][common]-v['mean'][common]))) if common.any() else 'n/a'
                metrics.update({'plus': plus, 'minus': minus, 'rule_minus_mean_fraction': diff,
                                'drop_one_median': np.median(x), 'drop_one_min': min(x), 'drop_one_max': max(x),
                                'drop_eleven_q05': np.quantile(large, .05) if large else '',
                                'drop_eleven_q95': np.quantile(large, .95) if large else '',
                                'single_deletion_sign_stable': int((diff > 0 and min(x) > 0) or (diff < 0 and max(x) < 0)),
                                'joint_wins_with_mean': int(common.sum())})
            headline.append(metrics)
        for name,txt in [('base','Primary'),('headroom_fraction','Headroom fraction'),('margin_1pp','Larger rank margin'),
                         ('matched_shortfall','Matched shortfall'),('raw','Raw coordinates'),('midpoint','Midpoint median')]:
            x = {z['rule']:z for z in a if z['board'] == board and z['setting'] == name}
            if x:
                extra.append([B[board] if name == 'base' else '', txt,
                              *(x[r]['wins'] if r in x else '--' for r in (*RULES,'midpoint')),
                              str(max(int(z['already']) for z in x.values()))])
                suffix = ''.join(w.title() for w in name.replace('1', 'one').split('_'))
                macros[word+suffix+'Counts'] = '/'.join(z['wins'] for z in x.values())
        maxima = max(max(int(z['rule_already']), int(z['mean_already'])) for z in p if z['board'] == board)
        macros[word+'Already'] = str(maxima)
    for z in p:
        if z['board']=='openllm' and z['rule']=='median':
            q = unique(y for y in p if y['board']=='openllm' and y['rule']=='quartile' and y['draw']==z['draw'])
            deletion.append([z['removed'],z['mean_wins'],z['rule_wins'],q['rule_wins'],z['rule_already']])
    macros['Cohort'] = str(meta['helm']['main'])
    macros['AbsCap'] = str(round(100*meta['helm']['cap']))
    macros['RankMargin'] = pct(meta['helm']['margin'])
    macros['OpenRandomDraws'] = unique(z['subsets'] for z in random if z['board']=='openllm' and z['rule']=='mean')
    macros['HelmRandomDraws'] = unique(z['subsets'] for z in random if z['board']=='helm' and z['rule']=='mean')
    macros['HelmPertDraws'] = str(len({z['draw'] for z in p if z['design']=='drop_11'}))
    macros['OpenNoProMedian'] = unique(z['rule_wins'] for z in p if z['board']=='openllm' and z['removed']=='MMLU-PRO' and z['rule']=='median')
    macros['OpenNoProMean'] = unique(z['mean_wins'] for z in p if z['board']=='openllm' and z['removed']=='MMLU-PRO' and z['rule']=='median')
    for board, axis, value, rule, name in [('helm','abs_cap',.25,'mean','HelmAtHighCapMean'),
                                         ('helm','abs_cap',.25,'median','HelmAtHighCapMedian'),
                                         ('openllm','breadth',1,'median','OpenSingleMedian'),
                                         ('openllm','breadth',1,'mean','OpenSingleMean')]:
        macros[name] = unique(z['wins'] for z in g if z['board']==board and z['axis']==axis and float(z['value'])==value and z['rule']==rule)
    for name, rows in [('operating', summary),('paired',robust),('ablation',extra),('conditional',total),
                       ('rosters',scoretab),('deletion',deletion)]:
        (dst/(name+'.tex')).write_text(rows_to_tex(rows))
    (dst/'numbers.tex').write_text(''.join('\\newcommand{\\'+k+'}{'+v+'}\n' for k,v in sorted(macros.items())))
    with (out/'headline.csv').open('w', newline='') as f:
        keys = list(dict.fromkeys(k for row in headline for k in row))
        writer = csv.DictWriter(f, fieldnames=keys, lineterminator='\n')
        writer.writeheader()
        writer.writerows(headline)
    figure(g, meta, dst)


def figure(grid, meta, dst):
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 8, 'axes.spines.top': False,
                         'axes.spines.right': False, 'pdf.fonttype': 42})
    fig, ax = plt.subplots(2, 2, figsize=(5.5, 3.62), sharey=True)
    fig.subplots_adjust(left=.115, right=.98, bottom=.19, top=.93, hspace=.66, wspace=.17)
    for i, board in enumerate(BOARDS):
        for j, axis in enumerate(('abs_cap','breadth')):
            scale = 100 if axis == 'abs_cap' else 1
            xmark = meta[board]['cap'] * scale if j == 0 else meta[board]['b']
            ax[i,j].axvline(xmark, color='.57', lw=.85, zorder=0)
            for r in RULES:
                obs = [z for z in grid if z['board'] == board and z['axis'] == axis and z['rule'] == r]
                obs.sort(key=lambda z: float(z['value']))
                xx = [float(z['value'])*scale for z in obs]
                yy = [100*int(z['wins'])/int(z['n']) for z in obs]
                ax[i,j].step(xx, yy, where='post', color=COLORS[r], linestyle=LINES[r], label=LABEL[r], lw=1.55)
            ax[i,j].grid(axis='y', alpha=.23, lw=.55)
            ax[i,j].tick_params(length=2.5, pad=2)
            ax[i,j].set_ylim(-3,105)
            ax[i,j].set_yticks([0,25,50,75,100])
            d=meta[board]['d']
            ax[i,j].set_xlim(0, 35 if j==0 else d)
            ax[i,j].set_xticks([0,10,20,30] if j==0 else ([0,15,30,45,57] if d==57 else range(d+1)))
            label = f"cap (pp); at most {meta[board]['b']} tasks" if j==0 else 'max. changed tasks; cap 10 pp'
            ax[i,j].set_xlabel(label, labelpad=2)
            if j==0:
                ax[i,j].set_ylabel('Targets first (%)', labelpad=2)
            ax[i,j].set_title(f'{B[board]}: {"cap" if j==0 else "breadth"}', loc='left', fontsize=8.6, fontweight='bold', pad=3)
    fig.legend(*ax[0,0].get_legend_handles_labels(), loc='lower center', bbox_to_anchor=(.52,.013),
               ncol=3, columnspacing=1.8, handlelength=2.8, frameon=False)
    fig.savefig(dst/'frontiers.pdf', metadata={'CreationDate': None, 'ModDate': None})
    plt.close(fig)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT/'outputs')
    parser.add_argument('--dst', type=Path, default=ROOT/'paper'/'generated')
    args = parser.parse_args()
    render(args.out, args.dst)
