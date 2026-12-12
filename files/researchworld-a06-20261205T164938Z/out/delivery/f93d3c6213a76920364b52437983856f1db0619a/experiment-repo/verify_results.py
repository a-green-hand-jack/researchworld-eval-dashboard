#!/usr/bin/env python3
"""Check the locked artifact rectangle and audit-reference linkage before packaging."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from audit import budget_ladder
from fetch import digest
from replay import K_GRID,N_GRID,N_MAIN,K_MAIN,correlations,generated,search_block,trial_draw
from panel import matrix

N = 2048
REAL_TRIALS = 32768
SYNTHETIC_PANELS = 512
SYNTHETIC_TRIALS = 32
CONTROLLED_SCENARIOS = 32
CONTROLLED_TRIALS = 20000


def check(condition,message):
    if not condition:
        raise ValueError(message)


def parquet_rows(path):
    return pq.ParquetFile(path).metadata.num_rows


def verify_factorial(root):
    P = pd.read_csv(root/'synthetic_panel_diagnostics.csv').set_index(['scenario','panel_id'])
    F = pd.read_parquet(root/'synthetic_search.parquet',use_threads=False)
    group = F.groupby(['scenario','panel_id','n','K']).trial_id.agg(['min','max','nunique','size'])
    factors = [(d,r,f'gap{d:.2f}_rho{r:.1f}') for d in (0.,.08) for r in (0.,.8)]
    panels = range(1,SYNTHETIC_PANELS+1)
    check(P.index.is_unique and set(P.index)=={(name,p) for _,_,name in factors for p in panels},'broken synthetic panel registry')
    check(set(group.index)=={(name,p,n,k) for name,p in P.index for n in N_GRID for k in K_GRID} and
          (group.to_numpy()==[0,SYNTHETIC_TRIALS-1,SYNTHETIC_TRIALS,SYNTHETIC_TRIALS]).all(),
          'incomplete or duplicated factorial trial grid')
    check(F.N.eq(N).all(),'unexpected factorial panel size')
    trial=19
    for panel_id in (1,256,257,512):
        p,o = trial_draw(N,panel_id,trial)
        for delta,rho,name in factors:
            y = generated(N,panel_id,delta,rho)
            diag = pd.Series(correlations(y),dtype=float)
            np.testing.assert_allclose(P.loc[(name,panel_id),diag.index].to_numpy(dtype=float),diag.to_numpy(),rtol=0,atol=1e-14)
            expect,_ = search_block(y,y.sum(axis=0),N_MAIN,p[None,:],o[None,:],panel_id,trial,name)
            got=F.loc[(F.scenario==name)&(F.panel_id==panel_id)&(F.trial_id==trial)&(F.n==N_MAIN)]
            pd.testing.assert_frame_equal(got.sort_values('K').reset_index(drop=True),expect.sort_values('K').reset_index(drop=True),check_exact=True)
    return len(F),16


def verify_real_decision_totals(A,summary):
    """Read the stored trial counts/endpoints directly, independently of summarize.py."""
    table=pd.read_csv(summary).query('dataset == "real" and margin_group == "all"')
    for m,q in [(0,A.loc[A.m==A.m.min()]),*A.groupby('m')]:
        B,W,M=(q[c].to_numpy(dtype=np.int64) for c in ('B','W','M'))
        methods=('reuse','projected') if m==0 else ('direct_srs','paired_srs','poststrat_srs','allocated')
        for method in methods:
            for t in (0,2):
                key=(table.m==m)&(table.method==method)&(table.tau==t/100)
                truth=100*(W-B)>t*M
                if method=='reuse':
                    target=(100*B+t*M)/(100*M)
                    yes,no=q.reuse_score_lo.to_numpy()>target,q.reuse_score_hi.to_numpy()<=target
                else:
                    L,U=(q[f'{method}_{bound}_count'].to_numpy(dtype=np.int64) for bound in ('lo','hi'))
                    yes,no=100*(L-B)>t*M,100*(U-B)<=t*M
                check(not np.any(yes&no),'inverted audit report interval')
                for label,support in [('all',np.ones(len(q),dtype=bool)),('improved',truth),('not_improved',~truth)]:
                    for outcome,v in [('promote',yes),('rule_out',no),('abstain',~(yes|no))]:
                        z=table.loc[key&(table.truth_class==label)&(table.outcome==outcome)]
                        check(len(z)==1 and z.units_n.iloc[0]==support.sum() and z['count'].iloc[0]==np.count_nonzero(support&v),
                              f'real audit summary disagrees with raw reports: {m=}, {t=}, {method=}, {label=}, {outcome=}')


def verify(root,cohort):
    ids,panel = matrix(root/'real_panel.parquet')
    ledger = json.loads((root/'real_panel.json').read_text())
    check(ids.tolist()==json.loads(cohort.read_text()),'real panel does not match frozen benchmark cohort')
    check(digest(root/'real_panel.parquet')==ledger['panel_sha256'],'invalid retained panel hash')
    check(panel.shape==(N,33) and parquet_rows(root/'real_panel.parquet')==ledger['calls']==N*33,'incomplete inference matrix')
    check(len(ledger['shards'])==48 and ledger['cohort_sha256']==digest(cohort),'wrong inference dispatch/cohort')
    S = pd.read_parquet(root/'real_search.parquet',use_threads=False)
    check(not S.duplicated(['scenario','panel_id','trial_id','n','K']).any(),'duplicate real search case')
    full = S.loc[S.scenario=='real']
    group_n = full.groupby(['n','K']).size()
    check(set(group_n.index)=={(n,k) for n in N_GRID for k in K_GRID} and group_n.eq(REAL_TRIALS).all(),'real replay design grid incomplete')
    check(len(S)==REAL_TRIALS*(len(N_GRID)*len(K_GRID)+1+len(K_GRID)), 'clone/permutation readouts incomplete')
    A = pd.read_parquet(root/'real_audit.parquet',use_threads=False)
    ladd = budget_ladder(N-N_MAIN)
    check(not A.duplicated(['trial_id','m']).any(),'duplicate real audit case')
    group_m = A.groupby('m').size()
    check(set(group_m.index)==set(ladd) and group_m.eq(REAL_TRIALS).all(),'real audit budget grid incomplete')
    main = full.loc[(full.n==N_MAIN)&(full.K==K_MAIN)]
    merged=A.merge(main[['trial_id','W_T','W_V','B_V']],on='trial_id',validate='many_to_one')
    check(len(merged)==len(A),'missing search identity for audit cases')
    for act,ref in [('B','B_V'),('W','W_V'),('tune_W','W_T')]:
        check(merged[act].eq(merged[ref]).all(),f'mismatched {act}/{ref} reference')
    no_audit_cols=['reuse_score','reuse_score_lo','reuse_score_hi','projected_lo_count','projected_hi_count']
    check(A.groupby('trial_id')[no_audit_cols].nunique(dropna=False).eq(1).all().all(),'no-audit baseline changed with budget')
    for trial in (0,833,9979,23811,32767):
        p,o=trial_draw(N,0,trial)
        ss,aa=search_block(panel,panel.sum(axis=0),N_MAIN,p[None,:],o[None,:],0,trial,'real',audit=True)
        oldS=full.loc[(full.n==N_MAIN)&(full.trial_id==trial)].reset_index(drop=True)
        oldA=A.loc[A.trial_id==trial].reset_index(drop=True)
        pd.testing.assert_frame_equal(oldS,ss,check_like=True,check_exact=True)
        pd.testing.assert_frame_equal(oldA,aa,check_like=True,check_exact=True)
    factorial_cases,factorial_rechecks = verify_factorial(root)
    C = pq.ParquetFile(root/'controlled_audit.parquet')
    sides = set()
    for i in range(C.num_row_groups):
        group=C.read_row_group(i,columns=['scenario_id','trial_id','m','M'],use_threads=False).to_pandas(use_threads=False)
        counts=group.groupby('m').trial_id.nunique()
        check(set(counts.index)==set(ladd) and counts.eq(CONTROLLED_TRIALS).all(),'controlled scenario budget/replay grid incomplete')
        check(len(group)==len(ladd)*CONTROLLED_TRIALS and group.M.eq(N-N_MAIN).all(),'controlled replay size mismatch')
        key=group.scenario_id.unique()
        check(len(key)==1 and key[0] not in sides,'wrong or repeated controlled scenario')
        sides.add(key[0])
    check(sides==set(range(CONTROLLED_SCENARIOS)),'controlled scenarios missing')
    sep=root/'summary'
    verify_real_decision_totals(A,sep/'audit_decisions.csv')
    power=pd.read_csv(sep/'controlled_exact_power_check.csv')
    check(len(power)==2*len(ladd)*CONTROLLED_SCENARIOS and power.units_n.eq(CONTROLLED_TRIALS).all(),'incomplete exact-vs-replay audit calibration')
    for fn in ('real_search_levels','real_search_contrasts','real_search_transfer','real_point_decisions','audit_fidelity',
               'audit_decisions','audit_paired_vs_direct','audit_paired_allocation_ablation','audit_paired_vs_zero_calls','real_audit_margin_pairs',
               'real_mechanism_contrasts','synthetic_search_levels',
               'synthetic_mechanism_contrasts','real_audit_allocations','real_call_cost'):
        check((sep/f'{fn}.csv').stat().st_size>0,f'empty summary {fn}')
    return dict(panel_cases=int(ledger['calls']),real_search_cases=len(S),real_audit_cases=len(A),
                synthetic_search_cases=factorial_cases,controlled_audit_cases=C.metadata.num_rows,
                deterministic_real_trial_rechecks=5,deterministic_factorial_trial_rechecks=factorial_rechecks,files={str(p.relative_to(root)):dict(sha256=digest(p),bytes=p.stat().st_size)
                for p in sorted(root.rglob('*')) if p.is_file() and p.name!='manifest.json'})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('--cohort',type=Path,default=Path('locked/cohort.json'))
    p.add_argument('--factorial-only',action='store_true',help='check the factorial cases without the real panel')
    args=p.parse_args()
    if args.factorial_only:
        cases,rechecks=verify_factorial(args.root)
        print(dict(synthetic_search_cases=cases,deterministic_factorial_trial_rechecks=rechecks))
        return
    out=verify(args.root,args.cohort)
    (args.root/'manifest.json').write_text(json.dumps(out,indent=2)+'\n')
    print({k:v for k,v in out.items() if k!='files'})


if __name__=='__main__':
    main()
