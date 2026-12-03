"""Scope of two statements about results/ (experiment-repo#7, M1/M2): how many law-vs-realised intervals exclude 1, and which real-matrix F_hist k* cells reach the tolerance.
usage: python3 scripts/law_scope.py RESULTS_DIR   -> RESULTS_DIR/law_ratio_scope.csv, RESULTS_DIR/kstar_reached_f_hist.csv"""
import sys, os, pandas as pd
R = sys.argv[1]
d = pd.read_csv(os.path.join(R, 'law_ratio.csv'))
d['excl1'] = (d.ratio_lo > 1) | (d.ratio_hi < 1); d['above1'] = d.ratio_lo > 1; d['below1'] = d.ratio_hi < 1
d['control'] = d.matrix.str.contains('permuted|rank1')
g = d.groupby(['matrix', 'split', 'selection', 'metric']).agg(cells=('k', 'size'), excl1=('excl1', 'sum'), above1=('above1', 'sum'), below1=('below1', 'sum'),
                                                              ks_excl=('k', lambda s: ''), ).drop(columns='ks_excl')
ks = d[d.excl1].groupby(['matrix', 'split', 'selection', 'metric']).k.apply(lambda s: ' '.join(map(str, s))).rename('k_excluding_1')
g = g.join(ks).fillna({'k_excluding_1': ''}).reset_index()
g.to_csv(os.path.join(R, 'law_ratio_scope.csv'), index=False)
print('cells', len(d), 'excluding 1', int(d.excl1.sum()), 'above', int(d.above1.sum()), 'below', int(d.below1.sum()))
k = pd.read_csv(os.path.join(R, 'kstar.csv'))
r = k[(k.floor_type == 'F_hist') & k.kstar_real.notna() & ~k.matrix.str.contains('permuted|rank1')]
r.to_csv(os.path.join(R, 'kstar_reached_f_hist.csv'), index=False)
print('real-matrix F_hist cells reaching the tolerance:', len(r)); print(r.groupby(['matrix', 'split', 'target_set', 'metric', 'eps']).size())
