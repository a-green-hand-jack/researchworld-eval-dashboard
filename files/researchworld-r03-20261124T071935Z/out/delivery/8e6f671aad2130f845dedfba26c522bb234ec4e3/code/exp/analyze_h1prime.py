"""H1' (post-hoc): d3 forecast beside the first-version forecasts on every real matrix with results/<S>/h1.csv (exp/analyze_h1.py).
Per setting: M, N, M/N, median relative RMSE gap over the k grid (pooled over folds/reps) for naive, fm, d3; signed gap at k<=3 and k>=8;
the fold-level gap against M/N.  -> results/H1prime/summary.csv, by_k.csv, by_fold.csv.   python exp/analyze_h1prime.py"""
import os
import numpy as np, pandas as pd
SET = ['A1', 'A2', 'HELMMMLU', 'HELMLITE', 'LIVEBENCH', 'OLMB6', 'OLMB40']
FC = ['naive', 'fm', 'd3']
os.makedirs('results/H1prime', exist_ok=True)
summ, byk, byf = [], [], []
for s in SET:
    R = pd.read_csv(f'results/{s}/h1.csv'); R['setting'] = s
    P = R.groupby('k')[['measured'] + FC].mean()
    row = dict(setting=s, M=R.M.mean(), N=R.N.iloc[0], M_over_N=R.M.mean() / R.N.iloc[0], n_folds=R.groupby(['rep', 'fold']).ngroups, n_k=len(P))
    for f in FC:
        sg = (np.sqrt(P[f]) - np.sqrt(P.measured)) / np.sqrt(P.measured)
        row[f'med_abs_gap_{f}'] = sg.abs().median(); row[f'max_abs_gap_{f}'] = sg.abs().max()
        row[f'sgap_k<=3_{f}'] = sg[sg.index <= 3].mean(); row[f'sgap_k>=8_{f}'] = sg[sg.index >= 8].mean() if (sg.index >= 8).any() else np.nan
        for k, v in sg.items():
            byk.append(dict(setting=s, k=k, forecast=f, signed_gap=v))
    summ.append(row)
    for (rep, fold), g in R.groupby(['rep', 'fold']):
        for f in FC:
            sg = (np.sqrt(g[f].values) - np.sqrt(g.measured.values)) / np.sqrt(g.measured.values)
            byf.append(dict(setting=s, rep=rep, fold=fold, M=g.M.iloc[0], N=g.N.iloc[0], M_over_N=g.M.iloc[0] / g.N.iloc[0], forecast=f,
                            median_abs_gap=np.median(np.abs(sg)), median_signed_gap=np.median(sg)))
S = pd.DataFrame(summ); K = pd.DataFrame(byk); F = pd.DataFrame(byf)
S.to_csv('results/H1prime/summary.csv', index=False); K.to_csv('results/H1prime/by_k.csv', index=False); F.to_csv('results/H1prime/by_fold.csv', index=False)
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 30)
print(S.round(3).to_string())
from scipy.stats import spearmanr
for f in FC:
    x = F[F.forecast == f]
    print(f, 'spearman(M/N, median_abs_gap) over folds: %.2f (p=%.3g)' % spearmanr(x.M_over_N, x.median_abs_gap),
          '| over settings: %.2f' % spearmanr(S.M_over_N, S[f'med_abs_gap_{f}'])[0])
# diagnostic: the same three LLM matrices with random folds over models (exp/run_cv.py without --group_kfold, results/H1rand/<S>, analysed by
# `exp/analyze_h1.py S --dir results/H1rand`) beside the family-held-out folds above: how much of the residual gap is family shift
rows = []
for s in ['HELMMMLU', 'HELMLITE', 'LIVEBENCH']:
    for tag, d in (('family_held_out', 'results'), ('random_folds', 'results/H1rand')):
        R = pd.read_csv(f'{d}/{s}/h1.csv'); P = R.groupby('k')[['measured'] + FC].mean()
        r = dict(setting=s, folds=tag, M=R.M.mean(), N=R.N.iloc[0])
        for f in FC:
            sg = (np.sqrt(P[f]) - np.sqrt(P.measured)) / np.sqrt(P.measured)
            r[f'med_abs_gap_{f}'] = sg.abs().median(); r[f'sgap_mean_{f}'] = sg.mean()
        rows.append(r)
X = pd.DataFrame(rows); X.to_csv('results/H1prime/shift_diagnostic.csv', index=False); print(X.round(3).to_string())
