"""C6 granularity: the same models aggregated over the 6 headline tasks (raw accuracy x100, flat mean of the 6 group scores) vs the 40 sub-task scores (flat mean) of the
Open LLM `results` snapshot.  Targets: the stratified set of code/src/targets.py defined on the headline board.  Writes per-target costs, and board-level comparison statistics.
python3 code/scripts/51_granularity.py OUTDIR [LABEL UNIT]
LABEL (head6|sub40) and UNIT restrict the run to one board and one unit (the case table is then written to granularity_cases_LABEL_UNIT.csv.gz), to run the 6 combinations in parallel."""
import sys, os, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA, RES
from boards import *; from pipeline import *; from targets import oll_targets; from scipy.stats import spearmanr
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
H = load_oll(DATA + '/openllm/contents.parquet', scale='raw'); D = pd.read_parquet(DATA + '/openllm/subtask_matrix.parquet')
idx = {n: i for i, n in enumerate(H.models)}; D = D[D.fullname.isin(idx)].copy(); D['hi'] = D.fullname.map(idx); D = D.sort_values('hi')
Hs = H.S[D.hi.values]; cols = [c for c in D.columns if c not in ('fullname', 'file', 'hi')]; Ss = 100.0 * D[cols].values.astype(float)
def mk(name, S, tasks):
    o = np.argsort(-S.mean(1), kind='stable'); return Board(name, S[o], np.full(S.shape[1], 100.0), tasks, list(D.fullname.values[o]), None, None), o
B6, o6 = mk('head6', Hs, OLL_COLS); B40, o40 = mk('sub40', Ss, cols)
n = B6.n; print('models', n, 'sub-tasks', len(cols))
r6 = np.empty(n, int); r6[o6] = np.arange(n); r40 = np.empty(n, int); r40[o40] = np.arange(n)       # rank (0 = first) of each original row on each board
stats = dict(n=n, m6=6, m40=len(cols), spearman_rank_mean=float(spearmanr(r6, r40)[0]), top1_same=bool(o6[0] == o40[0]),
             top10_overlap=int(len(set(o6[:10]) & set(o40[:10]))), top50_overlap=int(len(set(o6[:50]) & set(o40[:50]))), top1_head6=B6.models[0], top1_sub40=B40.models[0])
print(stats); json.dump(stats, open(os.path.join(out, 'granularity_board_stats.json'), 'w'), indent=1)
tg = oll_targets(n); orig = o6[tg]                     # target models (rows of the original order) from the headline-board strata
rows = []
only = sys.argv[2:4]
for B, rk, lab, rules in ((B6, r6, 'head6', ['mean', 'min', 'pm-1', 'pm0', 'trim2']), (B40, r40, 'sub40', ['mean', 'min', 'pm-1', 'pm0', 'trim19'])):
    t = np.array([np.where((o6 if lab == 'head6' else o40) == q)[0][0] for q in orig])      # row index of the target in the board's own order
    if only and lab != only[0]: continue
    for unit in ('raw', 'sd', 'hr'):
        if only and unit != only[1]: continue
        for rule in rules:
            c, d = solve_score_rule(B, rule, t, unit)
            for k in range(len(t)):
                rows.append(dict(board=lab, unit=unit, rule='median' if rule in ('trim2', 'trim19') else rule, target_model=B.models[t[k]], rank_own=int(t[k]) + 1, rank_head6=int(tg[k]) + 1, cost=float(c[k]), breadth=int((d[k] > 1e-9).sum())))
        print(lab, unit, flush=True)
pd.DataFrame(rows).to_csv(os.path.join(out, 'granularity_cases' + ('_' + '_'.join(only) if only else '') + '.csv.gz'), index=False); print('HUTIAN_WAKE: granularity done', flush=True)
