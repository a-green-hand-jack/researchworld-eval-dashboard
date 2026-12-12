"""Descriptive claim checks and like-target random summaries; no extra fitting."""
import argparse
from collections import Counter
from pathlib import Path
from itertools import product
import numpy as np
from scipy.stats import spearmanr
from common import write_json
from resample import mean_band
from ingest import PRIMARY_SEED
from summarize import read


def arena_diagnostics(audit,resample,out):
    arena=read(audit/'arena.json')
    pairs=[p for p in arena['pairs'] if 'stable_k' in p]
    rnd=read(resample/'arena_random.json')
    families={'all_strict':np.array([p['pair'] for p in arena['pairs'] if p['baseline_sign'] in (-1,1)])}
    for s in ('adjacent','leader','union'):
        families[s]=np.array([p['pair'] for p in pairs if s in p['families']])
    signs=np.array([p['baseline_sign'] for p in arena['pairs']]); N=arena['N']; M=arena['eligible']
    like=[]
    for r in rnd['global_rows']:
        if 'file' not in r: continue
        with np.load(resample/r['file']) as f:
            z=f['signs']
        for s,ids in families.items():
            p=z[:,ids]
            unk=p==2
            loss=(~unk)&(p!=signs[ids]); reverse=p==-signs[ids]
            like.append(dict(family=s,N=N,eligible=M,k=r['k'],n_pairs=len(ids),draws=len(z),
                             loss=mean_band(loss.mean(axis=1),(loss|unk).mean(axis=1)),
                             reversal=mean_band(reverse.mean(axis=1),(reverse|unk).mean(axis=1)),
                             unknown=int(unk.sum())))
    write_json(out/'arena_family_random.json',like)
    modes=['row','stratified']; b={m:{p['pair']:p for p in read(resample/f'arena_{m}.json')['pairs']} for m in modes}
    sup_pairs=[]
    for p in pairs:
        q=p['pair']; d={m:b[m][q]['lo']>0 for m in modes}
        sup_pairs.append(dict(pair=q,supported=d,loss_k=p['loss_k'],stable_k=p['stable_k'],
                              families=p['families'],margins={m:[b[m][q]['lo'],b[m][q]['hi']] for m in modes}))
    counts=[]
    for name,k in product(('adjacent','leader','union'),arena['budgets']):
        d=[p for p in sup_pairs if name in p['families']]
        for m in [*modes,'both']:
            e=[p for p in d if (all(p['supported'].values()) if m=='both' else p['supported'][m])]
            counts.append(dict(family=name,k=k,N=N,bootstrap=m,n=len(d),positive=len(e),
                               positive_witnessed=sum(p['loss_k'] is not None and p['loss_k']<=k for p in e),
                               positive_stable=sum(p['stable_k']>=k for p in e)))
    write_json(out/'arena_sampling_overlap.json',dict(counts=counts,pairs=sup_pairs))
    # These Spearman coefficients describe the 125 selected snapshot orders. No
    # p-values: contrasts share items/matchups and witness counts are upper bounds.
    D=[]
    for family in ('adjacent','leader','union'):
        d=[p for p in pairs if family in p['families']]
        assert all(p['loss_k'] is not None for p in d)
        factors=dict(baseline_margin=[p['baseline_margin'] for p in d],
                     pooled_reference_margin=[p['pooled_reference_margin'] for p in d],
                     exposure_l1=[p['imbalance_l1'] for p in d],h2h=[p['h2h'] for p in d],
                     adverse_h2h=[p['structural']['pooled']['adverse_h2h'] for p in d],
                     adverse_other=[p['structural']['pooled']['adverse_other_decisive'] for p in d])
        resp=dict(loss_upper=[p['loss_k'] for p in d],integer_bracket_width=[p['loss_k']-p['lower_k'] for p in d])
        for f,r in product(factors,resp):
            co=float(spearmanr(factors[f],resp[r]).statistic)
            D.append(dict(family=family,factor=f,response=r,spearman=co if np.isfinite(co) else None,n=len(d)))
    checks=Counter(j['status'] for p in pairs for j in p['checks']['verified'])
    nonincident=[dict(pair=p['pair'],a=p['a'],b=p['b'],witness=p['methods']['nonincident']['loss'],
                      unrestricted_k=p['loss_k'],incident_stable_k=p['restricted_stable']['incident'])
                 for p in pairs if p['methods']['nonincident']['loss'] is not None]
    write_json(out/'arena_diagnostics.json',dict(descriptive_spearman=D,interval_attempts=dict(checks),
                                               exact_brackets=sum(p['loss_k']==p['lower_k'] for p in pairs),
                                               nonincident_witnesses=nonincident))


def mt_diagnostics(resample,out):
    h='mt_common_human'; g='mt_common_gpt'
    paths=[resample/f'{name}_question_-1.npz' for name in (h,g)]
    with np.load(paths[0]) as a,np.load(paths[1]) as b:
        rows=[]
        for x in read(out/'paired_mt.json')['directions']:
            if x['relation']!='concordant': continue
            q=x['pair']; i,j=a['pair_i'][q],a['pair_j'][q]
            ah=(a['scores'][:,i]-a['scores'][:,j])*x['human_sign']; bg=(b['scores'][:,i]-b['scores'][:,j])*x['gpt_sign']
            lo,med,hi=np.quantile(ah-bg,[.025,.5,.975])
            rows.append(dict(difference='human_minus_gpt_own_margin_concordant',pair=x['pair'],lo=lo,median=med,hi=hi,draws=len(ah)))
    write_json(out/'mt_paired_margin_bootstrap.json',rows)
    repeat=read(out/'mt_repeats.json')
    dec=[]
    for key in ('common','balanced','natural'):
        d=[r for r in repeat if r['scheme']==key and r['seed']!=PRIMARY_SEED]
        rows=[r for x in d for r in x['by_budget']]
        for fam,k in sorted(set((r['family'],r['k']) for r in rows)):
            s=[r for r in rows if r['family']==fam and r['k']==k]
            span=[r['n'] for r in s]
            dec.append(dict(scheme=key,k=k,family=fam,repeats=len(s),n_min=min(span),n_max=max(span),
                            decisions=dict(Counter(r['decision'] for r in s)),
                            L_min=min(r['L'] for r in s if r['L'] is not None),U_max=max(r['U'] for r in s if r['U'] is not None)))
    write_json(out/'mt_repeat_decisions.json',dec)


def main():
    a=argparse.ArgumentParser(__doc__); a.add_argument('--raw',type=Path,default=Path('work')); args=a.parse_args()
    root=args.raw; out=root/'summary'
    arena_diagnostics(root/'audit',root/'resample',out)
    mt_diagnostics(root/'resample',out)

if __name__=='__main__': main()
