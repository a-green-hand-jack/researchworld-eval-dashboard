"""C5 pseudo-boards: sub-boards of the real data with their own features and cost ratios rule/mean per target (score rules, exact).
helm: random subsets of the 57 subjects (m in 5, 9, 15, 25, 41; NSUB each; board re-sorted by the subset mean).   oll: model subsets (size class, model type, submission window, organisation), m = 6.
Rows: one per (pseudo-board, unit, rule, target rank >= 2); features of the pseudo-board (m, mean pairwise task correlation, het = SD of log task SD, headroom of the top-10) and of the target.
python3 code/scripts/62_pseudoboards.py BOARD OUTFILE.parquet [NSUB]     (BOARD = helm | oll | oll_sub: random subsets of m of the 40 Open LLM sub-tasks, m in 3, 6, 10, 15, 25, 40, models = the 4471 matched, raw accuracy, ceiling 1)"""
import sys, os, time, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA, RES
from boards import *; from pipeline import *
board, out = sys.argv[1:3]; NSUB = int(sys.argv[3]) if len(sys.argv) > 3 else 40; rng = np.random.default_rng(7)
def make(S, U, models, name):
    o = np.argsort(-S.mean(1), kind='stable'); return Board(name, S[o], U, list(range(S.shape[1])), [models[i] for i in o], None, None)
def feats(B):
    C = np.corrcoef(B.S.T); r = C[np.triu_indices(B.m, 1)].mean(); top = B.S[:10]
    return dict(m=B.m, n=B.n, corr=float(r), het=float(np.std(np.log(B.sigma))), headroom_top10=float(((B.U[None] - top) / B.U[None]).mean()), mean_sd=float(np.mean(B.sigma / B.U)))
subs = []   # (id, kind, Board)
if board == 'helm':
    H = load_helm_board(DATA + '/helm/v1.13.0')
    Cfull = np.corrcoef(H.S.T)
    def grow(mp, mode):   # greedy: start from a random subject, add the one with the lowest (diverse) / highest (coherent) mean correlation to those chosen
        cols = [int(rng.integers(H.m))]
        while len(cols) < mp:
            rest = [j for j in range(H.m) if j not in cols]; sc = np.array([Cfull[j, cols].mean() for j in rest])
            cand = np.argsort(sc if mode == 'diverse' else -sc)[:4]; cols.append(rest[int(rng.choice(cand))])
        return np.sort(cols)
    for mp in (5, 9, 15, 25, 41):
        for s in range(NSUB):
            for mode in ('random', 'diverse', 'coherent'):
                if mp == 41 and mode != 'random' and s >= NSUB // 4: continue
                cols = np.sort(rng.choice(H.m, mp, replace=False)) if mode == 'random' else grow(mp, mode)
                subs.append((f'helm_m{mp}_{mode}_{s}', 'task_subset_' + mode, make(H.S[:, cols], H.U[cols], H.models, 'hsub')))
    subs.append(('helm_full', 'full', H))
elif board == 'oll_sub':
    M = pd.read_parquet(DATA + '/openllm/subtask_matrix.parquet'); cols = [c for c in M.columns if c not in ('fullname', 'file')]; X = M[cols].values.astype(float) * 100.0; models = M.fullname.tolist(); Cfull = np.corrcoef(X.T)
    def grow(mp, mode):
        sel = [int(rng.integers(len(cols)))]
        while len(sel) < mp:
            rest = [j for j in range(len(cols)) if j not in sel]; sc = np.array([Cfull[j, sel].mean() for j in rest]); cand = np.argsort(sc if mode == 'diverse' else -sc)[:4]; sel.append(rest[int(rng.choice(cand))])
        return np.sort(sel)
    for mp in (3, 6, 10, 15, 25, 40):
        for s in range(NSUB if mp < 40 else 1):
            for mode in ('random', 'diverse', 'coherent'):
                if mp == 40 and mode != 'random': continue
                c = np.sort(rng.choice(len(cols), mp, replace=False)) if mode == 'random' else grow(mp, mode)
                subs.append((f'ollsub_m{mp}_{mode}_{s}', 'task_subset_' + mode, make(X[:, c], np.full(mp, 100.0), models, 'osub')))
else:
    O = load_oll(DATA + '/openllm/contents.parquet'); d = O.meta; S = O.S; U = O.U; models = O.models
    def add(name, kind, mask):
        if mask.sum() >= 300: subs.append((name, kind, make(S[mask], U, [mm for mm, k in zip(models, mask) if k], name)))
    par = d['#Params (B)'].values.astype(float)
    for lo, hi in [(0, 3), (3, 9), (9, 35), (35, 1e9)]: add(f'params_{lo}-{hi}', 'size_class', (par >= lo) & (par < hi))
    for ty, c in d['Type'].value_counts().items(): add(f'type_{ty}', 'model_type', (d['Type'] == ty).values)
    dt = pd.to_datetime(d['Submission Date'], errors='coerce'); q = pd.qcut(dt.astype('int64'), 6, labels=False, duplicates='drop')
    for k in sorted(set(q)): add(f'window_{k}', 'time_window', (q == k).values)
    orgs = pd.Series([x.split('/')[0] for x in models]).value_counts()
    for o_, c in orgs.items():
        if c >= 150: add(f'org_{o_}', 'organisation', np.array([x.split('/')[0] == o_ for x in models]))
    for j in range(8): add(f'random_half_{j}', 'random_half', rng.random(len(models)) < 0.5)
    subs.append(('oll_full', 'full', O))
rows = []
for sid, kind, B in subs:
    f = feats(B); t = np.arange(1, min(B.n, {'oll': 80, 'oll_sub': 41}.get(board, B.n))); m = B.m; med = f'trim{(m - 1) // 2}'
    rules = ['mean', 'min', 'pm0', med]
    S0 = B.S; fm = S0.mean(1); gap_z = (fm[0] - fm[t]) / fm.std()
    for unit in ('raw', 'sd', 'hr'):
        c = {r: solve_score_rule(B, r, t, unit)[0] for r in rules}
        for r in rules[1:]:
            ok = np.isfinite(c[r]) & (c['mean'] > 0) & (c[r] > 0)
            rows.append(pd.DataFrame(dict(board=board, pseudo=sid, kind=kind, unit=unit, rule='median' if r == med else r, target_rank=t[ok] + 1, log_ratio=np.log(c[r][ok] / c['mean'][ok]), log_rank=np.log(t[ok] + 1),
                                           gap_z=gap_z[ok], headroom_t=((B.U[None] - S0[t[ok]]) / B.U[None]).mean(1), C1_mean=c['mean'][ok], C1_rule=c[r][ok], **{k: v for k, v in f.items()})))
    print(sid, round(f['corr'], 2), round(f['het'], 2), flush=True)
pd.concat(rows, ignore_index=True).to_parquet(out, index=False, compression='zstd'); print('HUTIAN_WAKE: pseudoboards done', board)
