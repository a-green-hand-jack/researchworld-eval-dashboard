"""Data profile (Tab 1 inputs): size, coverage, complete blocks, families, spectra. usage: python -m src.profile_data OUT_DIR"""
import sys, json, os, collections
import numpy as np, pandas as pd
from . import data, fa

out = sys.argv[1]; os.makedirs(out, exist_ok=True)
P = {}
L = data.load_mteb_long(); X = L.pivot_table(index='model', columns='task', values='score')
cov = X.notna().sum()
P['mteb'] = dict(models_with_any=int(X.shape[0]), tasks=int(X.shape[1]), cells=int(X.notna().sum().sum()),
                 density=float(X.notna().mean().mean()),
                 tasks_cov_ge={str(t): int((cov >= t).sum()) for t in (20, 40, 60, 80, 100, 150, 200)},
                 models_cells_median=float(X.notna().sum(1).median()))
P['mteb']['greedy_complete_block'] = {}
for N in (20, 30, 40, 50, 60, 80):
    ch, ms = data.complete_block(X, N)
    P['mteb']['greedy_complete_block'][N] = dict(n_complete_models=len(ms), n_families=len({data.mteb_family(m) for m in ms}), n_orgs=len({m.partition('__')[0] for m in ms}))
B = json.load(open(data.BENCH)); ob = {}
for n, ts in B.items():
    ts = [t for t in ts if t in X.columns]; S = X[ts]
    ob[n] = dict(n_tasks=len(ts), models_any=int((S.notna().sum(axis=1) > 0).sum()), models_80pct=int((S.notna().mean(axis=1) >= .8).sum()),
                 complete=int(S.notna().all(axis=1).sum()), density=float(S.notna().mean().mean()))
P['mteb']['official_benchmarks'] = ob
spec = {}
for name in ('block60', 'block40', 'eng_v2'):
    Xs, meta = data.load_mteb(name)
    comp = Xs.notna().all(axis=1)
    Z = Xs[comp]; Z = (Z - Z.mean()) / Z.std()
    ev = np.linalg.svd(Z.values, compute_uv=False) ** 2; ev = ev / ev.sum()
    T = data.mteb_task_types(); ty = collections.Counter(data.task_type(T, c) for c in Xs.columns)
    spec[name] = dict(n_models_history=int(Xs.shape[0]), n_tasks=int(Xs.shape[1]), density=float(Xs.notna().mean().mean()),
                      n_complete=int(comp.sum()), n_families_complete=int(meta[comp.values].family.nunique()),
                      n_orgs_complete=int(meta[comp.values].org.nunique()), max_family_size_complete=int(meta[comp.values].family.value_counts().max()),
                      date_min=str(meta.date.min().date()), date_max=str(meta.date.max().date()), date_known_frac=float(meta.date.notna().mean()),
                      var_explained_top10=[round(float(x), 4) for x in ev[:10]], task_types=dict(ty))
P['mteb_matrices'] = spec
Xh, mh = data.load_helm_mmlu(); Z = (Xh - Xh.mean()) / Xh.std(); ev = np.linalg.svd(Z.values, compute_uv=False) ** 2; ev /= ev.sum()
P['helm_mmlu'] = dict(models=Xh.shape[0], subjects=Xh.shape[1], density=1.0, n_families=int(mh.family.nunique()), var_explained_top10=[round(float(x), 4) for x in ev[:10]])
lb = pd.read_parquet(os.path.join(data.DATA, 'livebench', 'lb.parquet'))
P['livebench_pinned'] = dict(rows=len(lb), models=int(lb.model.nunique()), tasks=int(lb.task.nunique()), categories=int(lb.category.nunique()),
                             note='only 7 tasks: cannot support N>=30; question-level columns would be items inside benchmarks, not benchmarks')
ol = pd.read_parquet(os.path.join(data.DATA, 'olb', 'train.parquet'))
P['open_llm_leaderboard_pinned'] = dict(rows=len(ol), benchmarks=6, note='k<=5 only')
json.dump(P, open(os.path.join(out, 'data_profile.json'), 'w'), indent=1)
print(json.dumps(P, indent=1)[:6000])
