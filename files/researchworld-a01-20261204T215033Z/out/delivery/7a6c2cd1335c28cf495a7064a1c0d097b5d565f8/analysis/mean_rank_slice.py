#!/usr/bin/env python3
"""Target-selection sensitivity of reversal classes; keeps all original opponents."""
import pandas as pd

records=[]
for board in ('helm','openllm'):
    e=pd.read_csv(f'results/{board}_entrants.csv').reset_index().rename(columns={'index':'index'})
    r=pd.read_csv(f'results/{board}_reversal_class.csv')
    s=e.merge(r,on=['id','index'],validate='one_to_one')
    primary=e[e.matched]
    assert len(s)==len(primary) and set(s['index'])==set(primary['index'])
    for cohort,g in [('any_rule_matched',s),('native_mean_rank_le_20',s[s.mean_rank<=20])]:
        for bound in (20,100):
            total=int(g[f'any_reversal_{bound}'].sum()); finite=int(g[f'both_finite_reversal_{bound}'].sum()); assert finite<=total
            records.append(dict(board=board,cohort=cohort,cap_domain_points=bound,n=len(g),any_reversal=total,both_finite_reversal=finite,requires_unreachability=total-finite))
    if board=='openllm':
        finite=s[s.both_finite_reversal_100]
        print('Open LLM both-finite full-domain baseline mean ranks:',sorted(finite.mean_rank.tolist()))
out=pd.DataFrame(records); out.to_csv('results/mean_rank_reversal_slice.csv',index=False);print(out.to_string(index=False))
