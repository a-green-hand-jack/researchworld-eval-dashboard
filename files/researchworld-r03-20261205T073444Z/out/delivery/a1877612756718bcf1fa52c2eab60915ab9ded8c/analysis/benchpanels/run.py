"""Leakage-controlled score-only outer replay. One fold per durable output directory."""
import argparse
from itertools import combinations
import json
from pathlib import Path
from time import perf_counter, process_time

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from threadpoolctl import threadpool_limits

from . import model
from .data import Bank
from .predictors import fit_factor, predict_factor, tune, Trees
from .splits import SEED, familiar_folds, group_folds, rng_for, thinning

MTEB_K = (0,1,2,3,5,8,13,21,34)
OPEN_K = tuple(range(6))
RANDOM_DRAWS = 32
FOLDS = 5
CROSSES = ('pooled','max','random')


def parquet(path, records):
    pq.write_table(pa.Table.from_pylist(records), path, compression='zstd')


def save_chunks(path, chunks, columns):
    arrays = [np.concatenate(x) for x in zip(*chunks, strict=True)]
    pq.write_table(pa.Table.from_arrays(arrays, names=columns), path, compression='zstd')


def outer_assignment(bank, split):
    ancestry = bank.rows.group.to_numpy(dtype=str)
    if split == 'familiar':
        return familiar_folds(ancestry,FOLDS,bank.name), ancestry
    if split == 'coarse':
        coarse = bank.rows.coarse_group.to_numpy(dtype=str)
        return group_folds(coarse,FOLDS,bank.name,split), coarse
    if split == 'group':
        return group_folds(ancestry,FOLDS,bank.name,split), ancestry
    raise ValueError(split)


def save_fold(bank, split, stress, fold, result, predictors):
    path = result/bank.name/split/stress/f'fold{fold}'
    path.mkdir(parents=True,exist_ok=True)
    if (path/'DONE.json').exists():
        raise FileExistsError(f'{path}; fresh output required')
    start = perf_counter()
    cpu0 = process_time()
    assignments, eval_groups = outer_assignment(bank,split)
    ancestry = bank.rows.group.to_numpy(dtype=str)
    ii,jj = assignments != fold, assignments == fold
    ids = np.flatnonzero(jj).astype(np.int32)
    if split != 'familiar':
        assert not (set(eval_groups[ii]) & set(eval_groups[jj]))
        assert not (set(ancestry[ii]) & set(ancestry[jj]))
    train_orig = bank.scores[ii]
    observed_orig = np.isfinite(train_orig)
    eligible = np.flatnonzero(observed_orig.sum(axis=0) >= 10)
    task_blocks = bank.tasks.block.to_numpy(dtype=str)[eligible]
    X,repair = thinning(train_orig[:,eligible],stress,task_blocks,rng_for('thinning',bank.name,split,fold))
    test_labels = bank.scores[np.ix_(jj,eligible)]
    groups = ancestry[ii]
    t0 = process_time()
    fit = model.fit_moments(X,groups)
    fit_cpu = process_time()-t0
    lower = bank.tasks.lower.to_numpy()[eligible]
    is_open = bank.name=='open'
    nonlinear = predictors and is_open
    training_groups = set(groups)
    control = pd.DataFrame(dict(row=ids,
                               unit=eval_groups[jj],
                               group=ancestry[jj],
                               familiar=np.isin(ancestry[jj],list(training_groups)),
                               recorded_in_bank=np.isfinite(bank.scores[jj]).sum(axis=1),
                               recorded_in_eligible=np.isfinite(test_labels).sum(axis=1)))
    control.to_parquet(path/'heldout.parquet',index=False)
    np.savez_compressed(path/'train_masks.npz', eligible=eligible, train_rows=np.flatnonzero(ii),
                        original=observed_orig[:,eligible], used=np.isfinite(X), pooled_counts=fit.counts,
                        rule_ancestry=groups, moments_group_names=list(fit.groups),
                        group_counts=np.asarray([v[1] for v in fit.groups.values()]),
                        mu=fit.mu, median=fit.median, C=fit.C,
                        group_moments=np.asarray([v[0] for v in fit.groups.values()]))
    pd.DataFrame(dict(task=eligible, mu=fit.mu, median=fit.median,
                      train_count_orig=observed_orig[:,eligible].sum(axis=0),
                      train_count_used=np.isfinite(X).sum(axis=0))).to_parquet(path/'centers.parquet',index=False)
    fit_alt_cpu = 0.
    durations = dict(fit_affine_cpu=fit_cpu,fit_alt_cpu=0.,selection_cpu=0., score_affine_cpu=0.,
                     score_alt_cpu_including_lazy_tree_fit=0.)
    tuned = {}
    if predictors:
        t0 = process_time()
        rank1, ranked, treed, grid = tune(X,groups,task_blocks,lower,bank.name,nonlinear,bank.name,split,fold)
        parquet(path/'tuning.parquet',grid)
        one, fac = fit_factor(X,*rank1), fit_factor(X,*ranked)
        trees = Trees(X,treed,77) if nonlinear else None
        tuned = dict(rank1=rank1, rank_tuned=ranked, trees=treed if nonlinear else None,
                     rank1_converged=one.converged, rank1_iterations=one.iterations,
                     factor_converged=fac.converged, factor_iterations=fac.iterations)
        durations['fit_alt_cpu'] = process_time()-t0
    cases, replay, panels, fits, scenarios_audit, exact_audits = [],[],[],[],[],[]
    all_local = tuple(range(len(eligible)))
    values_present = np.isfinite(test_labels)
    for block in ('@complement',)+tuple(sorted(np.unique(task_blocks))):
        T = None if block=='@complement' else tuple(np.flatnonzero(task_blocks==block))
        P = tuple(j for j in all_local if T is None or j not in T)
        limit = len(P)-1 if T is None else len(P)
        grid = [k for k in (OPEN_K if is_open else MTEB_K) if k<=limit and (T is None or is_open or k<=21)]
        scenarios, details = model.select_scenarios(fit,P,T)
        scenarios_audit.extend(dict(block=block,**d) for d in details)
        count_pairs = fit.counts[np.ix_(P,P if T is None else T)]
        pairs = count_pairs[np.asarray(P)[:,None] != np.asarray(P if T is None else T)[None,:]]
        fits.append(dict(block=block, eligible_probes=eligible[list(P)].tolist(),
                         fixed_targets=None if T is None else eligible[list(T)].tolist(), budgets=grid,
                         fallback=len(scenarios)<3, supported_scenarios=list(scenarios),
                         median_joint=float(np.median(pairs)), min_joint=int(np.min(pairs)),
                         fraction_pairs_ge5=float(np.mean(pairs>=5)), mean_pool_weight=float(model.shrink_weight(pairs,model.POOL_PRIOR).mean())))
        sel_start = process_time()
        max_k = max(grid)
        chosen = model.greedy(fit,P,T,scenarios,max_k)
        chosen['popular'] = tuple(sorted(P,key=lambda j:(-fit.counts[j,j],j))[:max_k])
        chosen['diverse'] = model.diverse(fit,P,max_k)
        if not is_open:
            draws = [tuple(map(int,rng_for('uniform',bank.name,split,fold,block,i).permutation(P)))
                     for i in range(RANDOM_DRAWS)]
        for k in grid:
            if is_open:
                exact_audits.extend(dict(block=block,**r) for r in model.exact_audit(fit,P,T,scenarios,k,chosen))
        durations['selection_cpu'] += process_time()-sel_start
        for k in grid:
            if is_open:
                random_panels = list(combinations(P,k))
            else:
                random_panels = [order[:k] for order in (draws if k else draws[:1])]
            arms = [(s,0,chosen[s][:k]) for s in model.ACQ if s!='random']
            arms += [('random',i,S) for i,S in enumerate(random_panels)]
            if k==0:
                arms += [('centre_median',0,())]
            for selector,draw,S in arms:
                pid = len(panels)
                # Sort coordinates inside predictor so tied panels are bit-identical no matter the order bought.
                A_plan = tuple(sorted(S))
                targets = model.target_set(P,T,A_plan)
                pred_idx = np.ix_(np.arange(len(ids)),targets)
                truth = test_labels[pred_idx]
                rr,tt = np.where(np.isfinite(truth))
                global_t = eligible[np.asarray(targets,dtype=int)]
                global_s = eligible[list(S)]
                risks = model.panel_risk(fit,A_plan,targets,scenarios)
                panels.append(dict(panel_id=pid,block=block,k=k,selector=selector,draw=draw,
                                   panel=global_s.tolist(),targets=global_t.tolist(),
                                   risk_pool=risks[0],scenario_risks=list(risks[1:]),
                                   risk_mean_scenario=float(np.mean(risks[1:])) if len(risks)>1 else None,
                                   risk_max_scenario=max(risks[1:]) if len(risks)>1 else None,
                                   risk_objectives=list(model.scores_for_objectives(risks))))
                flags = values_present[:,list(S)]
                mask = flags.astype(np.uint64) @ (np.uint64(1)<<global_s.astype(np.uint64))
                n_returns = flags.sum(axis=1,dtype=np.uint8)
                replay.append((np.full(len(ids),pid,np.int32),ids,mask,n_returns,
                               np.isfinite(truth).sum(axis=1,dtype=np.uint8)))
                # Explicitly pass a new-row array inaccessible outside the planned panel.
                new_row = np.full_like(test_labels,np.nan)
                new_row[:,A_plan] = test_labels[:,A_plan]
                returned = model.subset_groups(new_row,A_plan)
                t0 = process_time()
                pred = (np.broadcast_to(fit.median[list(targets)],truth.shape) if selector=='centre_median' else
                        model.predict_affine(fit,new_row,A_plan,targets,returned))
                durations['score_affine_cpu'] += process_time()-t0
                models = [('centre_median' if selector=='centre_median' else 'affine',pred)]
                if predictors and (selector in CROSSES or k==0 and selector=='mean'):
                    t0 = process_time()
                    models += [('rank1',predict_factor(one,new_row,A_plan,targets,returned)),
                               ('factor',predict_factor(fac,new_row,A_plan,targets,returned))]
                    if nonlinear:
                        models.append(('trees',trees.predict(new_row,A_plan,targets)))
                    durations['score_alt_cpu_including_lazy_tree_fit'] += process_time()-t0
                for name,pred in models:
                    cases.append((np.full(len(rr),pid,np.int32),np.full(len(rr),name),ids[rr],
                                  global_t[tt].astype(np.int16),truth[rr,tt],pred[rr,tt]))
    save_chunks(path/'cases.parquet',cases,('panel_id','predictor','row','task','truth','raw_prediction'))
    save_chunks(path/'returns.parquet',replay,('panel_id','row','returned_mask','n_returns','n_targets'))
    parquet(path/'panels.parquet',panels)
    parquet(path/'fits.parquet',fits)
    if scenarios_audit:
        parquet(path/'scenarios.parquet',scenarios_audit)
    if exact_audits:
        parquet(path/'exact_train.parquet',exact_audits)
    result_meta = dict(bank=bank.name,split=split,stress=stress,fold=fold,n_train=int(ii.sum()),n_test=int(jj.sum()),
                       n_tasks=int(len(eligible)),eligible_tasks=eligible.tolist(),repaired_columns=repair,seed=SEED,
                       train_labels_used=int(np.isfinite(X).sum()),train_labels_original=int(observed_orig[:,eligible].sum()),
                       pool_eigenvalues_floored=fit.pool_floored,n_panels=len(panels),n_predictions=sum(len(a[0]) for a in cases),
                       timings=durations,tuned=tuned,wall_seconds=perf_counter()-start,cpu_seconds=process_time()-cpu0)
    (path/'DONE.json').write_text(json.dumps(result_meta,indent=2,sort_keys=True)+'\n')
    print(result_meta,flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('prepared',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--bank',required=True,choices=['mteb','open'])
    parser.add_argument('--split',default='group',choices=['group','familiar','coarse'])
    parser.add_argument('--stress',default='natural',choices=['natural','iid65','iid35','block65'])
    parser.add_argument('--fold',type=int,choices=range(FOLDS))
    parser.add_argument('--affine-only',action='store_true')
    args = parser.parse_args()
    bank = Bank.load(args.prepared,args.bank)
    predictors = not args.affine_only and args.stress=='natural' and args.split=='group'
    with threadpool_limits(limits=1):
        for fold in range(FOLDS) if args.fold is None else [args.fold]:
            save_fold(bank,args.split,args.stress,fold,args.output,predictors)


if __name__=='__main__':
    main()
