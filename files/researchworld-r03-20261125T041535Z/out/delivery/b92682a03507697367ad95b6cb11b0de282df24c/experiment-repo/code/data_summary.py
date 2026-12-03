"""Machine-readable counts for the paper's protocol/compute text -> results/data_summary.json. Reads only derived data and the main-grid pickles."""
import sys, os, json, glob, pickle
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, pandas as pd
import data as D
OUT = os.path.join(os.path.dirname(__file__), '..', 'results', 'data_summary.json'); RES = '/hutian/data/results'

def funnel_mteb():
    A = pd.read_parquet(f'{D.DER}/mteb_A.parquet'); Mk = A.notna().values
    f = dict(models_with_any_score=int(Mk.any(1).sum()), tasks_with_any_score=int(Mk.any(0).sum()), cells_observed=int(Mk.sum()))
    c0 = Mk.sum(0) >= 60; f['tasks_covered_by_ge60_models'] = int(c0.sum())
    rows, cols = D.mteb_block(Mk, 60); f['bi_clique_models'] = int(len(rows)); f['bi_clique_tasks'] = int(len(cols))
    L = D.load_mteb(); f['models_after_min_obs_40'] = len(L['names']); f['dedupe'] = 'none for MTEB (rows are distinct model revisions)'
    return L, f

def funnel_ollb():
    S = pd.read_parquet(f'{D.DER}/ollb1_score.parquet')
    f = dict(models_parsed=int(len(S)), models_ge30_of_62=int((S.notna().sum(1) >= 30).sum()), models_complete=int(S.notna().all(1).sum()))
    L = D.load_ollb(); f['exact_duplicate_complete_rows_removed'] = int(L['n_dup']); f['models_after_filters'] = len(L['names'])
    return L, f

def block(L, f, src):
    X = L['X']; comp = ~np.isnan(X).any(1); cat = np.array(L['cat']); tf = D.target_folds(cat)
    d = dict(funnel=f, n_models_history=int(X.shape[0]), P=int(X.shape[1]), n_orgs_all=int(len(set(L['org']))), n_complete_rows=int(comp.sum()),
             n_orgs_complete_rows=int(len(set(L['org'][comp]))), mean_density=float(np.mean(~np.isnan(X))),
             benchmarks_per_category={k: int(v) for k, v in zip(*np.unique(cat, return_counts=True))},
             target_folds=[dict(fold=g, T=len(T), C=int(X.shape[1] - len(T)), T_by_category={k: int(v) for k, v in zip(*np.unique(cat[T], return_counts=True))}) for g, T in enumerate(tf)])
    dt = pd.to_datetime(pd.Series(L['date'])); d['release_date_range_history'] = [str(dt.min())[:10], str(dt.max())[:10]]; d['n_missing_release_date'] = int(dt.isna().sum())
    sch = {}
    for fn in sorted(glob.glob(f'{RES}/{src}_*_[0-9].pkl')):
        P = pickle.load(open(fn, 'rb')); m = P['meta']; key = f"{m['scheme']}_{m['outer']}"
        names = pd.Series(L['names']); idx = names.reset_index().set_index(0).loc[m['test_names'], 'index'].values; td = dt.iloc[idx]
        sch[key] = dict(n_train=m['n_train'], n_test=m['n_test'], n_test_orgs=len(m['orgs']), test_release_range=[str(td.min())[:10], str(td.max())[:10]],
                        train_density=m['n_obs_density'], rank_r_ll=m['r_ll'], outer_fit_seconds=m['outer_fit_time'], job_wall_seconds=m['runtime'],
                        n_C=len(P['folds'][0]['C']), n_T=len(P['folds'][0]['T']))
    d['outer_folds'] = sch
    rt = np.array([v['job_wall_seconds'] for v in sch.values()]); ft = np.array([v['outer_fit_seconds'] for v in sch.values()])
    d['compute_main_grid'] = dict(n_jobs=len(sch), wall_seconds_total=float(rt.sum()), wall_seconds_per_job_median=float(np.median(rt)), wall_seconds_per_job_min_max=[float(rt.min()), float(rt.max())],
                                  outer_fit_seconds_median=float(np.median(ft)), outer_fit_seconds_min_max=[float(ft.min()), float(ft.max())],
                                  note='wall-clock of one outer fold (outer fit + 5 target folds x all selectors/predictors/k) on a shared host at load ~1 per core; one job uses about one CPU (measured cpu_rate 0.74-1.04), so CPU seconds ~ wall seconds')
    return d

def main():
    Lm, fm = funnel_mteb(); Lo, fo = funnel_ollb()
    out = dict(mteb=block(Lm, fm, 'mteb'), ollb1=block(Lo, fo, 'ollb'))
    tr = Lm['train_ds']; P = list(Lm['cols']); flag = np.zeros((len(tr), len(P)), bool); has = 0
    for i, t in enumerate(tr):
        if isinstance(t, str):
            has += 1; s = set(json.loads(t)); flag[i] = [c in s for c in P]
    out['mteb']['training_data_flag'] = dict(models_with_training_datasets_metadata=int(has), models_listing_any_P_task=int(flag.any(1).sum()), cells_flagged=int(flag.sum()),
        share_cells_flagged=float(flag.mean()), note='exact task-name match between a model\'s declared training_datasets and the benchmark; undeclared training data cannot be detected; not used as a filter (models with no metadata are not known to be clean)')
    for s in ('mteb', 'ollb1'):
        c = out[s]['compute_main_grid']; c['total_jobs_main_grid_expected'] = 14
    tot = out['mteb']['compute_main_grid']['wall_seconds_total'] + out['ollb1']['compute_main_grid']['wall_seconds_total']
    out['compute_total_main_grid_wall_seconds'] = float(tot); out['compute_total_main_grid_wall_hours'] = float(tot / 3600)
    json.dump(out, open(OUT, 'w'), indent=1, default=str); print('saved', OUT, tot / 3600, 'h')

if __name__ == '__main__': main()
