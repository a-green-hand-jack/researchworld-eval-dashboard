"""Regenerate CSV exhibits inputs for the paired audit experiment from its per-audit NPZ files."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
from scipy.stats import beta, hypergeom, t

from design import N_PUBLIC, N_SYNTHETIC, PUBLIC, SYNTHETIC, digest
from run import METHODS


METHOD_INFO = {
    'priority': ('Clean-priority exact', 'exact_conditional'),
    'half_priority': ('Half-priority sensitivity', 'exact_conditional'),
    'equal_tail': ('Exact poststratified equal-tail', 'exact_conditional'),
    'centered': ('Exact poststratified centered', 'exact_conditional'),
    'disagreement': ('Exact hard-disagreement', 'exact_marginal'),
    'gold_only': ('Gold-only exact', 'exact_marginal'),
    'bonferroni': ('Exact stratum Bonferroni sum', 'exact_conditional'),
    'ppi_raw': ('Finite-population PPI (raw score)', 'exact_marginal'),
    'ppi_hard': ('Finite-population PPI (hard call)', 'exact_marginal'),
    'wald_raw': ('FPC PPI Wald analogue (raw score)', 'wald'),
    'wald_raw_tuned': ('FPC PPI++ Wald analogue (raw score)', 'wald'),
    'wald_hard': ('FPC PPI Wald analogue (hard call)', 'wald'),
    'wald_hard_tuned': ('FPC PPI++ Wald analogue (hard call)', 'wald'),
}
COHORT_NAMES = {
    'forest': 'Forest', 'galaxies': 'Galaxies',
    'perfect': 'Perfect', 'near_balanced': 'Near-perfect, symmetric',
    'near_one_way': 'Near-perfect, one-way', 'near_rare': 'Near-perfect, rare calls',
    'moderate': 'Moderate accuracy', 'uninformative': 'Uninformative',
    'reversed': 'Reversed',
}


def binomial_ci(k,n):
    if n == 0:
        return None, None, None
    return k/n, (beta.ppf(.025,k,n-k+1) if k else 0.), (beta.ppf(.975,k+1,n-k) if k < n else 1.)


def mean_ci(v):
    n = len(v)
    if n == 0:
        return None, None, None
    avg = v.mean()
    if n == 1:
        return avg, None, None
    err = t.ppf(.975,n-1)*v.std(ddof=1)/np.sqrt(n)
    return avg, avg-err, avg+err


def with_ci(key,out):
    mu,lo,hi = out
    return {key:mu, key+'_lo':lo, key+'_hi':hi}


def infer_rows(meta, obj):
    name,n,R,M = (meta[k] for k in ('cohort','n','reps','M'))
    is_public = name in PUBLIC
    fmt = dict(cell_id=f'{name}-n{n}',cohort=name,cohort_name=COHORT_NAMES[name],
               study='public' if is_public else 'synthetic',n=n,M=M,reps=R,estimation='monte_carlo')
    if meta['phase'] != 1 or R != (8000 if is_public else 4000):
        raise ValueError(f'not a full prespecified run: {fmt}')
    if list(obj['methods']) != list(METHODS) or tuple(obj['bounds'].shape) != (R,len(METHODS),2):
        raise ValueError(f'schema mismatch: {fmt}')
    clean = obj['clean']
    m0,m1 = obj['m0'],obj['m1']
    FN,FP = meta['FN'],meta['FP']
    M0,M1 = meta['M0'],meta['M1']
    rare_name = 'hard_positive' if M1 < M0 else 'hard_negative'
    rare_m = m1 if M1 < M0 else m0
    bounds = obj['bounds']
    truth = meta['truth']
    cov = obj['covered']
    expected_coverage = (bounds[:,:,0] <= truth+4e-15) & (bounds[:,:,1] >= truth-4e-15)
    assert np.array_equal(cov,expected_coverage)
    expected_clean = (obj['x0'] == 0) & (obj['x1'] == m1)
    assert np.array_equal(clean,expected_clean) and np.all(m0+m1 == n)
    aud = np.sort(obj['audit_ids'],axis=1)
    assert (aud.shape == (R,n) and np.all(np.diff(aud,axis=1)>0) and
            np.all((aud>=0)&(aud<M)))
    fallback = obj['fallback']
    w = bounds[:,:,1]-bounds[:,:,0]
    w0 = w[:,METHODS.index('priority')]
    zeros = w <= 1e-14
    # Exact design calculation with a stable SciPy hypergeometric pmf, not MC.
    exact_clean = float(hypergeom.pmf(0,M,FN+FP,n))
    k_clean = int(clean.sum())
    cohort_row = dict(fmt, M0=M0,M1=M1,FN=FN,FP=FP,truth=truth,truth_count=meta['truth_count'],
                      disagreement_fraction=(FN+FP)/M,clean_count=k_clean,dirty_count=R-k_clean,
                      clean_probability_exact=exact_clean,rare_stratum=rare_name,
                      rare_stratum_size=min(M0,M1),rare_unaudited_count=int((rare_m==0).sum()),
                      unique_count_states=meta['unique_count_states'], score_distinct=meta['score_distinct'],
                      **with_ci('clean_fraction', binomial_ci(k_clean,R)))
    methods, pairs, arms, rare = [], [], [], []
    for j, method in enumerate(METHODS):
        display, validity = METHOD_INFO[method]
        mf = dict(fmt,method=method,method_name=display,validity_class=validity)
        gain = w[:,j]-w0
        methods.append(dict(mf,covered_count=int(cov[:,j].sum()),zero_width_count=int(zeros[:,j].sum()),
                            fallback_count=int(fallback[:,j].sum()),
                            **with_ci('coverage',binomial_ci(int(cov[:,j].sum()),R)),
                            **with_ci('mean_width',mean_ci(w[:,j]))))
        if method != 'priority':
            pairs.append(dict(mf,priority_method='priority',
                              priority_mean_width=w0.mean(), reference_mean_width=w[:,j].mean(),
                              same_width_count=int((np.abs(gain) <= 1e-14).sum()),
                              priority_narrower_count=int((gain > 1e-14).sum()),
                              priority_wider_count=int((gain < -1e-14).sum()),
                              relative_mean_width_gain=gain.mean()/w[:,j].mean() if w[:,j].mean() else None,
                              **with_ci('gain',mean_ci(gain))))
        for arm, mask in (('clean',clean),('dirty',~clean)):
            count = int(mask.sum())
            arms.append(dict(mf,arm=arm,arm_count=count,arm_fraction=count/R,
                             priority_mean_width=w0[mask].mean() if count else None,
                             reference_mean_width=w[mask,j].mean() if count else None,
                             covered_count=int(cov[mask,j].sum()),
                             zero_width_count=int(zeros[mask,j].sum()),
                             fallback_count=int(fallback[mask,j].sum()),
                             **with_ci('coverage_descriptive',binomial_ci(int(cov[mask,j].sum()),count)),
                             **with_ci('arm_gain',mean_ci(gain[mask])),
                             **with_ci('contribution',mean_ci(gain*mask))))
        # Exact realized rare-stratum audit count groups, including an empty zero group if absent.
        for m in sorted(set(rare_m.tolist()) | {0}):
            mask = rare_m == m
            count = int(mask.sum())
            rare.append(dict(mf,rare_stratum=rare_name,rare_audit_count=m,group_count=count,
                             group_fraction=count/R,clean_count=int(clean[mask].sum()),
                             covered_count=int(cov[mask,j].sum()),
                             **with_ci('coverage',binomial_ci(int(cov[mask,j].sum()),count)),
                             **with_ci('mean_width',mean_ci(w[mask,j])),
                             **with_ci('gain',mean_ci(gain[mask]))))
    return [cohort_row],methods,pairs,arms,rare


def write_csv(path,rows):
    with path.open('w', newline='') as fh:
        writer = csv.DictWriter(fh,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def summarize(runs,out):
    out.mkdir(parents=True,exist_ok=True)
    sections = [[] for _ in range(5)]
    ledger = []
    for name in list(PUBLIC)+list(SYNTHETIC):
        for n in (N_PUBLIC if name in PUBLIC else N_SYNTHETIC):
            base = f'{name}-n{n}'
            meta = json.loads((runs/f'{base}.json').read_text())
            path = runs/f'{base}.npz'
            with np.load(path,allow_pickle=False) as run:
                updates = infer_rows(meta,run)
            for rows, upd in zip(sections,updates):
                rows.extend(upd)
            ledger.append(dict(meta,per_audit_file=f'per_audit/{path.name}',sha256=digest(path)))
    for filename,rows in zip(('cells.csv','methods.csv','paired.csv','arms.csv','rare_counts.csv'), sections):
        write_csv(out/filename,rows)
    (out/'run_ledger.json').write_text(json.dumps(ledger,indent=2)+'\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--runs',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    args = p.parse_args()
    summarize(args.runs,args.out)
