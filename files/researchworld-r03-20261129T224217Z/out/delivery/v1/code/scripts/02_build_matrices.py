"""Build the score matrices from the extracted MTEB tables.  Uses ONLY missingness patterns (never score values)
to decide which models/tasks enter a setting; score values are only aggregated per cell.

Cell rule (declared before any error is computed; see docs/protocol.md):
  * model identity = model_dir; if several revision dirs exist, the revision with the most distinct tasks (ties: last by name).
  * per task, the evaluation split = the split listed in the task's eval_splits that has the most models.
  * per task, canonical subsets = subsets present for >= 50% of the models that have the task in that split.
    A model's cell is valid only if it covers every canonical subset; value = mean main_score over canonical subsets.
  * cost of a (model, task) = evaluation_time of the task file (seconds); task cost = median over models.
Settings:
  A  dense block: peeling (repeatedly delete the row or column with the lowest fraction of observed cells, ties by
     lowest count then name) until the sub-matrix is fully observed; the stopping point on the peeling trajectory is the
     fully observed block with the largest M*N.
  B  sparse: tasks with >= 40 models, then models with >= 20 of those tasks.
Usage: python scripts/02_build_matrices.py <tables dir> <out dir>   (reads tables/shards/*.parquet written by 01_extract_mteb.py)
"""
import sys, os, json
import numpy as np, pandas as pd

tab, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
import glob
models = pd.read_parquet(os.path.join(tab, 'mteb_models.parquet'))
tasks = pd.read_parquet(os.path.join(tab, 'mteb_tasks.parquet'))
log = {}
es = tasks.set_index('task').eval_splits.map(lambda s: json.loads(s) if isinstance(s, str) else [])

def read_model(fn):
    """One model's rows, restricted to its chosen revision (most distinct tasks; ties: last by name)."""
    d = pd.read_parquet(fn)
    d = d[d.main_score.notna()]
    d = d.astype({c: str for c in ('model_dir', 'revision_dir', 'task', 'split', 'hf_subset')})
    nt = d.groupby('revision_dir').task.nunique().sort_index(kind='stable')
    rev = nt[nt == nt.max()].index[-1]
    return d[d.revision_dir == rev], len(nt)

files = sorted(glob.glob(os.path.join(tab, 'shards', '*.parquet')))
# ---- pass 1: counts of models per (task, split) and per (task, split, subset)
cs, cb, nmulti = {}, {}, 0
for fn in files:
    d, nrev = read_model(fn)
    nmulti += nrev > 1
    for key in d[['task', 'split']].drop_duplicates().itertuples(index=False):
        cs[tuple(key)] = cs.get(tuple(key), 0) + 1
    for key in d[['task', 'split', 'hf_subset']].drop_duplicates().itertuples(index=False):
        cb[tuple(key)] = cb.get(tuple(key), 0) + 1
log['models_with_multiple_revisions'] = int(nmulti); log['n_models_dirs'] = len(files)
# evaluation split per task: among the task's eval_splits (metadata) the split with the most models; ties by name
tsplit = {}
for (t, sp), n in sorted(cs.items()):
    allowed = es.get(t, []) if t in es.index else []
    pri = (sp in allowed, n)
    if t not in tsplit or pri > tsplit[t][0]:
        tsplit[t] = (pri, sp)
tsplit = {t: v[1] for t, v in tsplit.items()}
# canonical subsets: those present for >= 50% of the models that have the task in its evaluation split
canon = {}
for (t, sp, sb), n in cb.items():
    if tsplit.get(t) == sp and n >= 0.5 * cs[(t, sp)]:
        canon.setdefault(t, set()).add(sb)
# ---- pass 2: cell values
cells = []
for fn in files:
    d, _ = read_model(fn)
    d = d[d.split == d.task.map(tsplit)]
    d = d[[sb in canon.get(t, ()) for t, sb in zip(d.task, d.hf_subset)]]
    g = d.groupby(['model_dir', 'task']).agg(score=('main_score', 'mean'), ns=('hf_subset', 'nunique'), rep_sd=('rep_sd', 'mean'),
                                              time=('evaluation_time', 'first')).reset_index()
    g['ncanon'] = g.task.map(lambda t: len(canon[t]))
    cells.append(g[g.ns == g.ncanon])
g = pd.concat(cells, ignore_index=True)
log['n_tasks_raw'] = len(tsplit)
log['valid_cells'] = int(len(g))
S = g.pivot(index='model_dir', columns='task', values='score')
T = g.pivot(index='model_dir', columns='task', values='time')
R = g.pivot(index='model_dir', columns='task', values='rep_sd')
log['full_matrix'] = list(S.shape); log['density'] = float(S.notna().mean().mean())
S.to_parquet(os.path.join(out, 'mteb_full_score.parquet')); T.to_parquet(os.path.join(out, 'mteb_full_time.parquet'))
R.to_parquet(os.path.join(out, 'mteb_full_repsd.parquet'))

# --- Setting A: peeling
O = S.notna().values.copy()
rows = np.arange(O.shape[0]); cols = np.arange(O.shape[1])
rn, cn = np.array(S.index), np.array(S.columns)
traj = []
r_alive = np.ones(O.shape[0], bool); c_alive = np.ones(O.shape[1], bool)
while True:
    sub = O[np.ix_(r_alive, c_alive)]
    M, N = sub.shape
    full = bool(sub.all())
    traj.append((M, N, full, M * N))
    if full or M == 0 or N == 0:
        break
    rf = sub.mean(1); cf = sub.mean(0)
    # row/col with the lowest observed fraction; ties by lowest count, then name
    ri = np.lexsort((rn[r_alive], sub.sum(1), rf))[0]; ci = np.lexsort((cn[c_alive], sub.sum(0), cf))[0]
    if (rf[ri], sub.sum(1)[ri]) <= (cf[ci], sub.sum(0)[ci]):
        r_alive[np.where(r_alive)[0][ri]] = False
    else:
        c_alive[np.where(c_alive)[0][ci]] = False
A = S.loc[r_alive, c_alive]
log['settingA_peel'] = dict(M=int(A.shape[0]), N=int(A.shape[1]), steps=len(traj))
pd.DataFrame(traj, columns=['M', 'N', 'full', 'area']).to_csv(os.path.join(out, 'mteb_peel_trajectory.csv'), index=False)
A.to_parquet(os.path.join(out, 'mteb_A_score.parquet')); T.loc[A.index, A.columns].to_parquet(os.path.join(out, 'mteb_A_time.parquet'))
# --- Setting B
tcount = S.notna().sum(0)
Bt = S.loc[:, tcount >= 40]
mcount = Bt.notna().sum(1)
B = Bt.loc[mcount >= 20]
B = B.loc[:, B.notna().sum(0) >= 40]
log['settingB'] = dict(M=int(B.shape[0]), N=int(B.shape[1]), density=float(B.notna().mean().mean()))
B.to_parquet(os.path.join(out, 'mteb_B_score.parquet')); T.loc[B.index, B.columns].to_parquet(os.path.join(out, 'mteb_B_time.parquet'))
# task type table for kept tasks
tt = tasks.set_index('task')
pd.DataFrame({'task': S.columns, 'type': [tt.type.get(t) for t in S.columns], 'n_models': tcount.values,
              'in_A': S.columns.isin(A.columns), 'in_B': S.columns.isin(B.columns),
              'median_time': T.median(0).values}).to_csv(os.path.join(out, 'mteb_tasks_kept.csv'), index=False)
json.dump(log, open(os.path.join(out, 'build_log.json'), 'w'), indent=1)
print(json.dumps(log, indent=1))
