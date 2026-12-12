#!/usr/bin/env python3
"""Display verified path and near-margin action counts, keeping real and simulated regimes separate."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path

import pyarrow.parquet as pq
from scipy.stats import norm

from prepare_audit_table import file_sha
from prepare_same_winner import DRAWS, SUMMARY, close, ensure, load_json, thresholds
from render_proxy import choose
from render_search_grid import ledgers, record


class Counts:
    def __init__(self, name):
        self.name = name
        self.expected, self.observed = [], []

    def cell(self, row, col, src, chk, n):
        ensure(src == chk and type(chk) is int and 0 <= chk <= n, f'{row}/{col}: {src} != {chk}')
        e, a = record(self.name, row, col, 'count', n, n, src, chk, digits=0)
        self.expected.append(e)
        self.observed.append(a)
        return a['printed']

    def save(self, out, body, revision, inputs, data):
        ledgers(out, self.name, self.expected, self.observed)
        for csv in out.glob(f'{self.name}.*.0.csv'):
            csv.write_text(csv.read_text())  # Normalize line endings in the tracked ledgers.
        (out/f'{self.name}.tex').write_text('\n'.join(body+[r'\bottomrule',r'\end{tabular*}',r'\endgroup'])+'\n')
        (out/f'{self.name}.source.json').write_text(json.dumps(dict(result_revision=revision, data=data,
            sha256={str(p):file_sha(root/p) for root,p in inputs}),indent=2,allow_nan=False)+'\n')


def start(cols):
    return [r'\begingroup',r'\setlength{\tabcolsep}{4pt}',r'\renewcommand{\arraystretch}{1.14}',
            rf'\begin{{tabular*}}{{\linewidth}}{{@{{}}l@{{\extracolsep{{\fill}}}}{cols}@{{}}}}',r'\toprule']


def paths(root, out, revision):
    summary = load_json(root/SUMMARY)
    plan = summary['settings']
    n, N = plan['main_n'], plan['draws']
    sizes = [plan['main_K'],max(plan['ks'])]
    ensure(sizes == [16,24] and n == 64, 'table labels refer to the registered main/expanded designs')
    data, cols = [], []
    path_bits = [''.join(q) for q in product('01', repeat=3)]
    table = Counts('search_threshold_paths')
    rows = pq.read_table(root/DRAWS,filters=[('n','=',n),('K','in',sizes)]).to_pylist()
    for K, cell in zip(sizes, ('R-MAIN','R-GRID'), strict=True):
        r = choose(summary['cells'],n=n,K=K,cell=cell)
        draw = [d for d in rows if d['K'] == K]
        ensure(sorted(d['search_draw'] for d in draw) == list(range(N)) and
               all((d['cell'],d['E_n'],d['F_n']) == (cell,plan['E'],plan['F']) for d in draw), f'{cell}: wrong roster')
        b = Counter(thresholds(d) for d in draw)
        ensure(set(b) <= set(path_bits) and r['n_complete'] == len(draw) == N and all(d['status']=='ok' for d in draw),
               'complete-path exhibit requires complete production records')
        c, sf = r['point_3way_SEF_all_draws'], r['point_2x2_SF_all_draws']
        ensure(Counter(c) == b, 'producer decision paths mismatch')
        endpoints = {key:sum(b[k] for k in path_bits if k[0]+k[-1] == key) for key in ('00','01','10','11')}
        ensure(endpoints == {k:sf.get(k,0) for k in endpoints}, 'producer endpoint counts mismatch')
        ident = sum(d['winner'] == 0 for d in draw)
        ensure(ident == r['prevalences']['identity']['k'] and ident <= b['000'], 'identity support mismatch')
        s, f = endpoints['10']+endpoints['11'], endpoints['01']+endpoints['11']
        p = r['prevalences']
        cols.append([table.cell(cell,k,c.get(k,0),b[k],N) for k in path_bits]+
                    [table.cell(cell,k,p[k]['k'],v,N) for k,v in [('apparent_promotion',s),('true_actionable',f)]])
        ensure(all(p[k]['n']==N for k in ('identity','apparent_promotion','true_actionable')), 'wrong full denominator')
        max_gain = max(d['count_dF'] for d in draw)
        actionable_gains = Counter(d['count_dF'] for d in draw if d['point_F'])
        ensure(sum(actionable_gains.values()) == f, 'fresh actionable count mismatch')
        data.append(dict(cell=cell,n=n,K=K,draws=N,paths={k:b[k] for k in path_bits},endpoints=endpoints,
                         incumbent=ident,known_full_paths=N,max_selected_fresh_gain=[max_gain,plan['F']],
                         actionable_fresh_gain_count_histogram=dict(sorted(actionable_gains.items()))))
    titles = [r'000: No switch throughout',r'001: Switch only on $F$',r'010: Switch only on $E$',r'011: Switch on $E$ and $F$',
              r'100: Switch only on $S$',r'101: Switch on $S$ and $F$, not $E$',r'110: Switch on $S$ and $E$',r'111: Switch throughout']
    tex = start('rr')+[r'$S/E/F$ path & Primary ($K=16$) & Expanded ($K=24$) \\',r'\midrule']
    for i,(label,p,e) in enumerate(zip(titles+[r'All switch calls on $S$',r'All switch calls on $F$'],*cols,strict=True)):
        if i == 8:
            tex.append(r'\midrule')
        tex.append(f'{label} & {p} & {e} '+r'\\')
    table.save(out,tex,revision,[(root,DRAWS),(root,SUMMARY)],data)


# Mirrors the declared lattice bin labels; check every case, not just the grouped proportions.
BINS = ('identity','nonpositive','other-null','boundary','2-5pp','5-8pp','8-12pp','>12pp')
LABELS = (r'Incumbent selected',r'$D_F\le 0$, other winner',r'Positive, below boundary',r'Null lattice boundary',
          r'$(2,5]$ pp',r'$(5,8)$ pp',r'$[8,12]$ pp',r'$>12$ pp')
ACTIONS = ('promote','decline','unresolved')


def bin_for(d):
    g,N = d['gain_count_F'],d['N']
    if d['winner'] == 0: return 'identity'
    if g <= 0: return 'nonpositive'
    if 50*g <= N: return 'boundary' if g == N//50 else 'other-null'
    if 100*g <= 5*N: return '2-5pp'
    if 100*g < 8*N: return '5-8pp'
    return '8-12pp' if 100*g <= 12*N else '>12pp'


def wilson(k,n):
    z = norm.ppf(.975)
    p = k/n
    x = z*z/n
    q = (p + x/2)/(1+x)
    r = z*(p*(1-p)/n+x/(4*n))**.5/(1+x)
    return max(0.,q-r),min(1.,q+r)


def truth_bins(root, out, revision):
    s, f = Path('methods_synthetic/summary.json'),Path('synthetic/s_proxy_helpful_stable.parquet')
    summary = load_json(root/s)
    key = dict(cell='S-ALLOC',regime='helpful_stable',n=64,K=16,slice='matched_m',cache='warm',cap_calls=256,m=256)
    cols = list(key)+['method','status','search_draw','N','winner','gain_count_F','actionable','truth_bin','joint','split']
    draw = pq.read_table(root/f,filters=[(k,'=',v) for k,v in key.items()]+[('method','in',['B-PROP','B-PLAN'])],columns=cols).to_pylist()
    table = Counts('proxy_truth_actions')
    data, matrix, common = [], {}, None
    for method in ('B-PROP','B-PLAN'):
        summ = choose(summary['cells'],**key,method=method)
        arm = sorted((d for d in draw if d['method']==method),key=lambda d:d['search_draw'])
        roster = [(d['search_draw'],d['N'],d['winner'],d['gain_count_F']) for d in arm]
        ensure(len(arm) == summ['draws'] == 2000 and [q[0] for q in roster] == list(range(2000)), 'bad synthetic roster')
        ensure(common is None or roster == common, 'paired synthetic target/winner drift')
        common = roster
        counts = Counter(bin_for(d) for d in arm)
        ensure(all(d['status']=='ok' and d['N']==1536 and bin_for(d)==d['truth_bin'] and
                   d['actionable']==(50*d['gain_count_F']>d['N']) for d in arm), 'incorrect synthetic truth bins')
        for rule in ('joint','split'):
            by_bin = choose(summ['actions'],rule=rule)['bins']
            ensure(set(counts) == set(BINS) == {r['bin'] for r in by_bin}, 'missing or extra truth bins')
            for b in BINS:
                src = choose(by_bin,bin=b)
                n = counts[b]
                checked = Counter(d[rule] for d in arm if d['truth_bin']==b)
                ensure(set(checked) <= set(ACTIONS) and src['n']==n and src['unavailable']==0, 'incomplete synthetic action inputs')
                if (method,rule)==('B-PROP','joint'):
                    matrix[b] = [table.cell(b,'eligible',src['n'],n,2000)]
                triplet, stats = [], {}
                for a in ACTIONS:
                    stat,k = src[a],checked[a]
                    ensure(stat['n']==n, 'wrong bin denominator')
                    close(stat['rate'],k/n,'point action rate')
                    for obs,exp in zip(stat['wilson95'],wilson(k,n),strict=True): close(obs,exp,'Wilson limit')
                    triplet.append(table.cell(b,f'{method}/{rule}/{a}',stat['k'],k,n))
                    stats[a] = stat
                matrix[b].append('/'.join(triplet))
                data.append(dict(**key,method=method,rule=rule,bin=b,eligible=n,stats=stats))
    tex = start('rrrrr')+[r'& & \multicolumn{2}{c}{Proportional quotas} & \multicolumn{2}{c}{Planned quotas} \\',
        r'\cmidrule(lr){3-4}\cmidrule(l){5-6}',r'Fresh gain bin & Trials & Joint & Component & Joint & Component \\',r'\midrule']
    for b,label in zip(BINS,LABELS,strict=True):
        if b == '2-5pp': tex.append(r'\midrule')
        tex.append(' & '.join([label]+matrix[b])+r' \\')
    table.save(out,tex,revision,[(root,s),(root,f)],data)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--artifacts',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--real-revision',required=True)
    p.add_argument('--synthetic-revision',required=True)
    a = p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    paths(a.artifacts/'real',a.out,a.real_revision)
    truth_bins(a.artifacts,a.out,a.synthetic_revision)


if __name__ == '__main__':
    main()
