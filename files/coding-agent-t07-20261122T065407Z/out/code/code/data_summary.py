"""Dataset summary table + near-duplicate diagnostic. Usage: python data_summary.py OUTDIR"""
import sys, os, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, joblib
from bp import *
OUT = sys.argv[1]; os.makedirs(f'{OUT}/tables', exist_ok=True)
rows = []; info = {}
for b in BENCHMARKS:
    Yraw = np.asarray(joblib.load(f'{DATA}/{b}.jbl'))
    Y, names = load_benchmark(b)
    acc = Y.mean(1)
    Z = Y; A = (Z @ Z.T + (1 - Z) @ (1 - Z).T) / Y.shape[1]; np.fill_diagonal(A, 0)
    nn = A.max(1)
    nfam = len({family_of(n) for n in names}) if names is not None else None
    src = 'Open LLM Leaderboard' if b in OPENLLM else 'HELM'
    info[b] = dict(raw_models=int(Yraw.shape[0]), models=int(Y.shape[0]), items=int(Y.shape[1]), acc_min=float(acc.min()), acc_med=float(np.median(acc)),
                   acc_max=float(acc.max()), const_items=int(((Y.mean(0) == 0) | (Y.mean(0) == 1)).sum()), nn_agree_med=float(np.median(nn)), families=nfam,
                   sha256=hashlib.sha256(open(f'{DATA}/{b}.jbl', 'rb').read()).hexdigest())
    bn = b.replace('_', r'\_')
    rows.append(f'{bn} & {src} & {Y.shape[0]} & {Y.shape[1]} & {100*acc.min():.1f} / {100*np.median(acc):.1f} / {100*acc.max():.1f} & {100*np.median(nn):.1f} & ' + (str(nfam) if nfam else '--') + r' \\')
open(f'{OUT}/tables/data_summary.tex', 'w').write('\n'.join([r'\begin{tabular}{llrrrrr}', r'\toprule',
    r'Benchmark & Source & Models & Items $N$ & Acc. min/med/max (\%) & NN agree (\%) & Families \\', r'\midrule'] + rows + [r'\bottomrule', r'\end{tabular}']) + '\n')
json.dump(info, open(f'{OUT}/data_summary.json', 'w'), indent=1)
print({b: (v['raw_models'], v['models']) for b, v in info.items()})
