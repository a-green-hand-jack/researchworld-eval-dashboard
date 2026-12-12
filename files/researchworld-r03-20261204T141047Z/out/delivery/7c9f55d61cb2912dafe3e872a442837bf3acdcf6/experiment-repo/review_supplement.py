"""Post-lock review summaries from validated curves, task support, and per-family loss vectors.

No benchmark, fit, case or locked analysis is modified. All OLL inputs to this
script are aggregate; it can be run from the released analysis files and the
MTEB cohort metadata in the released case archive.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from panels import cvar
from splits import MTEB_BUDGET, OLL_BUDGET, RANDOM_PANELS
from summarize import BOOT_SEED, B, Bootstrap, ci, qtile


def primary_blocked(csv):
    return csv.loc[csv.dataset.eq(csv.variant) & csv.regime.eq('blocked')].copy()


def operational_comparators(curves,task_support):
    """One panel/run (Monte Carlo average of single-panel runs for random)."""
    src=curves.loc[curves.replay.eq('operational') & ~curves.method.isin(['tail_no_query_same_cells','median'])]
    ts=task_support.loc[task_support.replay.eq('operational')]
    res=[]
    for ds,grid in [('mteb',MTEB_BUDGET),('oll',OLL_BUDGET)]:
        group=src.loc[src.dataset.eq(ds)]
        zero=group.loc[group.k.eq(0)].squeeze()
        assert zero.method=='none'
        keys=['rows','families','tasks','cells','prediction_cell_episodes','row_episodes']
        assert (group[['rows','families']].to_numpy()<=zero[['rows','families']].to_numpy()).all()
        for (method,k),g in group.sort_values(['method','k']).groupby(['method','k'],sort=False):
            r=g.squeeze()
            repeat=int(r.panel_repeats)
            assert k in grid and repeat==(RANDOM_PANELS if method=='random' else 1)
            assert r.n_seeds==zero.n_seeds
            assert r.row_episodes==zero.row_episodes*repeat
            q=ts.loc[ts.dataset.eq(ds) & ts.method.eq(method) & ts.k.eq(k)]
            assert len(q)==zero.tasks and not q.task.duplicated().any()
            assert q.scored_episodes.sum()==r.prediction_cell_episodes
            assert q.distinct_scored_rows.sum()==r.cells
            assert q.query_episodes.sum()==r.queried_episodes and q.returns.sum()==r.returned_episodes
            observed=q.loc[q.scored_episodes.gt(0)].sort_values('task')
            assert len(observed)==r.tasks
            res.append(dict(dataset=ds,replay='operational',regime='blocked',method=method,k=int(k),
                scope='designated_policy' if method in ('transfer_tail','none') else 'post_lock_descriptive',
                mae=r.mae,pointwise_lo=r.mae_lo,pointwise_hi=r.mae_hi,
                min_seed_mae=r.mae_min_seed,max_seed_mae=r.mae_max_seed,n_seeds=int(r.n_seeds),
                panel_repeats=repeat,mean_returned=r.returned_per_row_episode,
                target_episodes_per_panel_draw=r.prediction_cell_episodes/repeat,
                target_episode_fraction=r.prediction_cell_episodes/(repeat*zero.prediction_cell_episodes),
                **{f'{n}_union':int(r[n]) for n in keys[:4]},
                raw_target_episodes=int(r.prediction_cell_episodes),raw_row_episodes=int(r.row_episodes),
                single_scored_task=observed.task.iloc[0] if len(observed)==1 else ''))
    return pd.DataFrame(res)


def diversity_contrasts(loss,curves,stat,fams):
    """Same blocked fixed targets, paired on each family's complete prediction loss vector."""
    v=loss.query('dataset=="mteb" and replay=="common" and k==4').pivot(index='family',columns='method',values='mae')
    v=v.reindex(fams)
    assert v[['diverse','mask_row','transfer_tail']].notna().all().all()
    output=[]
    for baseline in ('transfer_tail','mask_row'):
        a,b=v.diverse.to_numpy(),v[baseline].to_numpy()
        for tail in (False,True):
            metric='tail_mae' if tail else 'mae'
            fn=cvar if tail else np.mean
            q=curves.query('dataset=="mteb" and replay=="common" and k==4').set_index('method')
            assert np.allclose([fn(a),fn(b)],q.loc[['diverse',baseline],metric],atol=1e-8,rtol=1e-9)
            i=[]
            for broad in (False,True):
                # Upper quarter is re-identified in EACH resampled policy vector, not fixed.
                i.extend(ci(stat.estimate(a,tail=tail,broad=broad)-stat.estimate(b,tail=tail,broad=broad)))
            output.append(dict(dataset='mteb',replay='common',regime='blocked',k=4,
                method_first='diverse',method_second=baseline,contrast='first_minus_second',metric=metric,
                first=fn(a),second=fn(b),estimate=fn(a)-fn(b),lo=i[0],hi=i[1],broad_lo=i[2],broad_hi=i[3],
                families=stat.n,rows=int(q.loc['diverse','rows']),target_cells=int(q.loc['diverse','cells']),
                n_seeds=int(q.loc['diverse','n_seeds']),tail_family_equiv=.25*stat.n if tail else np.nan,
                inference='post_lock_pointwise_conditional_on_realized_histories_and_recorded_targets'))
    return pd.DataFrame(output)


def band_sensitivity(loss,budget,decisions,stat,fams,info):
    """Sign of centered bootstrap error, with unchanged paired draws and eligible grid."""
    budget=budget.loc[budget.dataset.eq('mteb')].set_index('k').loc[list(MTEB_BUDGET)]
    decisions=decisions.loc[decisions.dataset.eq('mteb')].set_index('margin')
    v=loss.query('dataset=="mteb" and replay=="operational" and (method=="transfer_tail" or (method=="none" and k==0))')
    v=v.pivot(index='family',columns='k',values='mae').reindex(index=fams,columns=budget.index)
    assert len(v)==stat.n and np.allclose(v.mean(),budget.mae,atol=1e-8,rtol=1e-9)
    row_counts=info.groupby('broad_family').size()
    fam_counts=info.groupby('broad_family').family.nunique()
    big=fam_counts.idxmax()
    assert row_counts.idxmax()==big
    assert len(fam_counts)==len(row_counts)==len(stat.clusters)
    out=[]
    for ensemble in ('primary_family','broader_cluster'):
        is_broad=ensemble=='broader_cluster'
        boot=np.array([stat.estimate(v[k],broad=is_broad) for k in budget.index])
        chosen=budget.eligible_band.to_numpy(bool)
        assert np.isfinite(boot[chosen]).all()
        shifts=boot[chosen]-budget.mae.to_numpy()[chosen,None]
        for convention,sign in [('locked_upward',1),('reflected_basic',-1)]:
            adj=max(0.,qtile(np.max(sign*shifts,axis=0),.95))
            upper=budget.mae.to_numpy()+adj
            upper=np.where(chosen,upper,np.nan)
            if convention=='locked_upward':
                col='broader_cluster_upper' if is_broad else 'simul_upper'
                assert np.allclose(upper,budget[col],atol=1e-8,rtol=1e-9,equal_nan=True)
                col='broader_cluster_band_adjustment' if is_broad else 'band_adjustment'
                assert np.allclose(adj,decisions[col],atol=1e-8,rtol=1e-9)
            k2,k5=(next((int(k) for k,u in zip(budget.index,upper) if u<=tol),None) for tol in (2.,5.))
            for (k,r),u in zip(budget.iterrows(),upper):
                out.append(dict(dataset='mteb',regime='blocked',replay='operational',policy='transfer_tail',
                    resampling_unit=ensemble,construction=convention,k=int(k),mae=r.mae,simultaneous_upper=u,
                    increment=adj,first_k_upper_le_2=k2,first_k_upper_le_5=k5,estimable_budgets=int(chosen.sum()),
                    draws=B,bootstrap_seed=BOOT_SEED,resampling_units=len(stat.clusters) if is_broad else stat.n,
                    largest_cluster_families=int(fam_counts[big]) if is_broad else 1,
                    largest_cluster_rows=int(row_counts[big]) if is_broad else int(info.family.value_counts().max()),
                    target_episodes=int(r.prediction_cell_episodes),eligible=bool(r.eligible_band)))
    return pd.DataFrame(out)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--work',type=Path,default=Path('work'))
    ap.add_argument('--results',type=Path,default=Path('results'))
    ap.add_argument('--out',type=Path,help='defaults to --results; only review_*.csv files are written')
    a=ap.parse_args()
    read=lambda n:pd.read_csv(a.results/f'{n}.csv')
    info=pd.read_parquet(a.work/'mteb_cohort.parquet',columns=['family','broad_family'])
    assert info.groupby('family').broad_family.nunique().eq(1).all()
    fams=np.unique(info.family)
    stat=Bootstrap(fams,info.groupby('family').broad_family.first().reindex(fams).to_numpy())
    curves,loss,tasks=(primary_blocked(read(n)) for n in ('curves','family_losses','task_support'))
    outputs={
        'operational_comparators':operational_comparators(curves,tasks),
        'budget_band_sensitivity':band_sensitivity(loss,read('budget'),read('budget_decisions'),stat,fams,info),
        'diversity_contrasts':diversity_contrasts(loss,curves,stat,fams)}
    root=a.out or a.results
    root.mkdir(parents=True,exist_ok=True)
    for name,frame in outputs.items():
        path=root/f'review_{name}.csv'
        frame.to_csv(path,index=False,float_format='%.10g')
        print(f'{path}: {len(frame)} rows',flush=True)


if __name__=='__main__':
    main()
