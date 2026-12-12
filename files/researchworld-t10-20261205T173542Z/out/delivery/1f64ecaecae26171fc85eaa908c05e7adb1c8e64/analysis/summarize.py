"""Verify complete matched draws and reduce raw attempts to display-ready MC statistics."""
from argparse import ArgumentParser
import csv
import json
import os
from pathlib import Path
import resource
import time

for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ.setdefault(key,'1')

import numpy as np
import pyarrow.parquet as pq
from scipy.special import betaincinv, ndtri

from acquire import sha256
from design import F, grid

Z = ndtri(.975)
A_PRIMARY = .05/4
Z_PRIMARY = ndtri(1-A_PRIMARY)  # Endpoints are one-sided .0125 bounds for four primary combinations.
Z_RISK_AUDIT = ndtri(1-.05/(2*22))  # Two planned risk contrasts in eleven controlled cells.
Z_GAP_AUDIT = ndtri(1-.05/(2*33))  # Three planned gap checks in eleven controlled cells.
TARGET, TOL, MATERIAL = .95,.005,.02


def basic(x, stem, z=Z, offset=0.):
    x = np.asarray(x)
    x = x[np.isfinite(x)]
    n = len(x)
    v = x.mean()+offset if n else np.nan
    se = x.std(ddof=1)/np.sqrt(n) if n>1 else np.nan
    return {stem:v,stem+'_mcse':se,stem+'_lo':v-z*se,stem+'_hi':v+z*se}


def binomial_1s(k,n,alpha):
    lo = betaincinv(k,n-k+1,alpha) if k else 0.
    hi = betaincinv(k+1,n-k,1-alpha) if k<n else 1.
    return lo,hi


def coverage(covered):
    n, k = len(covered), int(np.sum(covered))
    q = k/n
    wc = (q+Z**2/(2*n))/(1+Z**2/n)
    wh = Z*np.sqrt(q*(1-q)/n+Z**2/(4*n*n))/(1+Z**2/n)
    lo,hi = binomial_1s(k,n,.05)
    status = ('at_least_nominal' if lo>=TARGET else 'clear_undercoverage' if hi<TARGET
              else 'nominal_compatible_within_resolution' if lo>=TARGET-TOL else 'inconclusive_resolution')
    return dict(coverage=q, covered_count=k, cov_wilson_lo=max(0.,wc-wh),cov_wilson_hi=min(1.,wc+wh),
                cov_lower_1s=lo,cov_upper_1s=hi,calibration=status,cov_lower_ge_945=lo>=TARGET-TOL)


def variance(x):
    """Sample variance and first-order independent-repetition MC uncertainty."""
    v = x.var(ddof=1)
    infl = (x-x.mean())**2
    return basic(infl,'est_var',offset=v-infl.mean())


def interval_stats(arr, truth, prefix=''):
    pt = arr['estimate']
    est = np.isfinite(pt)
    err = pt[est]-truth
    se2 = arr[prefix+'se2']
    produced = arr[prefix+'produced']
    out = dict(assigned=len(pt),produced_count=int(produced.sum()), failed_count=int((~produced).sum()),
               point_success=int(est.sum()), zero_se_count=int(np.sum(produced & (se2==0))),
               **coverage(arr[prefix+'covered']),
               **basic(arr[prefix+'width'],'mean_width'),**basic(arr[prefix+'clipped_width'],'mean_clipped_width'),
               **basic(err,'bias'), **basic(err**2,'mse'),
               **basic(se2,'mean_se2'))
    out.update(variance(err) if len(err)>1 else basic([], 'est_var'))
    out.update(est_sd=np.sqrt(out['est_var']),rms_se=np.sqrt(out['mean_se2']),
               rmse=np.sqrt(out['mse']),se_to_sd=(np.sqrt(out['mean_se2']/out['est_var']) if out['est_var']>0 else np.nan))
    for metric,src in (('est_sd','est_var'),('rmse','mse'),('rms_se','mean_se2')):
        for end in ('lo','hi'):
            out[metric+'_'+end] = np.sqrt(np.maximum(0,out[src+'_'+end]))
    support = est & np.isfinite(se2) & (se2>0)
    z = (pt[support]-truth)/np.sqrt(se2[support])
    qs = np.quantile(z,[.025,.5,.975]) if len(z) else [np.nan]*3
    out.update(z_count=int(support.sum()),z_q025=qs[0],z_q500=qs[1],z_q975=qs[2])
    return out


def ratio(a,b,stem,z=Z):
    A,B = a.mean() if len(a) else np.nan,b.mean() if len(b) else np.nan
    if not B>0:
        return basic([],stem,z)
    d = A/B
    return basic((a-d*b)/B,stem,z,offset=d)


def paired_coverage(ca,cb,alpha,stem):
    pos,neg = int(np.sum(ca & ~cb)),int(np.sum(cb & ~ca))
    ans = basic(ca.astype(float)-cb,stem,ndtri(1-alpha))
    if pos+neg < 20:
        # Exact conservative one-sided bounds using both multinomial marginal counts.
        pl,pu = binomial_1s(pos,len(ca),alpha/2)
        nl,nu = binomial_1s(neg,len(ca),alpha/2)
        ans.update({stem+'_lo':pl-nu,stem+'_hi':pu-nl,stem+'_type':'paired_counts_CP_union'})
    else:
        ans[stem+'_type'] = 'paired_normal'
    return ans


def pair(a,b,primary=False,ap='',bp=''):
    wc = a[ap+'produced'] & b[bp+'produced']
    ca,cb = a[ap+'covered'],b[bp+'covered']
    aw,bw = a[ap+'width'][wc], b[bp+'width'][wc]
    ac,bc = a[ap+'clipped_width'][wc],b[bp+'clipped_width'][wc]
    out = dict(assigned=len(ca), common_produced=int(wc.sum()), left_only_produced=int(np.sum(a[ap+'produced'] & ~b[bp+'produced'])),
               right_only_produced=int(np.sum(b[bp+'produced'] & ~a[ap+'produced'])),left_only_covers=int(np.sum(ca & ~cb)),
               right_only_covers=int(np.sum(cb & ~ca)),
               **paired_coverage(ca,cb,.025,'coverage_diff'),
               **basic(aw-bw,'width_diff'),**ratio(aw,bw,'width_ratio'),
               **basic(ac-bc,'clipped_width_diff'),**ratio(ac,bc,'clipped_width_ratio'))
    if primary:
        out.update(basic(aw-bw,'primary_width_diff',Z_PRIMARY),**ratio(aw,bw,'primary_width_ratio',Z_PRIMARY),
                   **paired_coverage(ca,cb,A_PRIMARY,'primary_coverage_diff'))
        al,au = binomial_1s(int(ca.sum()),len(ca),A_PRIMARY)
        bl,bu = binomial_1s(int(cb.sum()),len(cb),A_PRIMARY)
        complete = bool(np.all(wc))
        rule_nominal = bool(al>=TARGET)
        comp_close_or_over = bool(bl>=TARGET-TOL and bu>=TARGET)
        comp_over = bool(bl>TARGET)
        narrower = bool(out['primary_width_ratio_hi']<1)
        no_material_loss = bool(out['primary_coverage_diff_lo']>-TOL)
        out.update(primary_left_cov_lower=al,primary_left_cov_upper=au,primary_right_cov_lower=bl,
                   primary_right_cov_upper=bu,primary_narrower=narrower,primary_left_nominal=rule_nominal,
                   primary_right_close_or_over=comp_close_or_over,primary_right_over=comp_over,
                   primary_paired_noninferior=no_material_loss,
                   primary_shorter_at_nominal=(complete and narrower and rule_nominal and comp_close_or_over),
                   primary_shorter_at_nominal_and_noninferior=(complete and narrower and rule_nominal and comp_close_or_over and no_material_loss))
    return out


def read_cases(folder,cell):
    path = folder / cell['path']
    if sha256(path) != cell['sha256']:
        raise ValueError(f'Hash mismatch in {path}')
    tbl = pq.read_table(path).combine_chunks()
    if set(tbl['id'].to_pylist()) != {cell['id']}:
        raise ValueError(f'Case ID mismatch in {path}')
    md = tbl['method'].to_numpy()
    reps = tbl['rep'].to_numpy()
    if set(md) != set(cell['interval_methods']):
        raise ValueError(f'Method set mismatch in {path}')
    arrays = {k:tbl[k].to_numpy(zero_copy_only=False) for k in tbl.column_names if k not in ('id','phase','rep','method')}
    out = {}
    for method in cell['interval_methods']:
        idx = np.flatnonzero(md==method)
        idx = idx[np.argsort(reps[idx])]
        if not np.array_equal(reps[idx],np.arange(cell['assigned'])):
            raise ValueError(f'Unmatched replicate IDs: {cell["id"]}/{method}')
        out[method] = {k:v[idx] for k,v in arrays.items()}
    return out


def practical_stats(c, arrays):
    intervals, pairs = [], []
    for method,arr in arrays.items():
        out = interval_stats(arr,c['truth'])
        out.update(fallback_count=int(arr['fallback'].sum()),rank_deficient_count=int(arr['rank_deficient'].sum()))
        out.update(**basic(arr['t_mean'],'mean_t'),**basic(arr['rank'],'mean_rank'),
                   **basic(arr['power'],'mean_power'),**basic(arr['fallback_folds'],'mean_fallback_folds'),
                   **basic(arr['intercept_folds'],'mean_intercept_folds'),
                   **basic(arr['active_t_folds']/F,'fraction_active_folds'))
        intervals.append(dict(id=c['id'],method=method,variant='raw',**out))
        if method != 'risk_rule':
            primary = c['primary'] and method in ('ppi_plus','ssls')
            p = pair(arrays['risk_rule'],arr,primary)
            p.update(material_gain_ruled_out_pointwise=bool(p['width_ratio_lo']>1-MATERIAL))
            if primary:
                p.update(material_gain_ruled_out_primary=bool(p['primary_width_ratio_lo']>1-MATERIAL))
            pairs.append(dict(id=c['id'],left='risk_rule',right=method,primary_contrast=primary,**p))
    return intervals,pairs


def controlled_stats(c, arrays):
    summaries,pairs,tests = [],[],[]
    theory = {x['method']:x for x in c['analytic']}
    base = arrays['t0']
    base_theory = theory['t0']
    theta = c['truth']
    for method,arr in arrays.items():
        for variant,pref in (('diag',''),('adjusted','adjusted_')):
            summaries.append(dict(id=c['id'],method=method,variant=variant,**interval_stats(arr,theta,pref)))
        pairs.append(dict(id=c['id'],method=method,left='adjusted',right='diag',**pair(arr,arr,ap='adjusted_')))
        teor = theory[method]
        W = arr['estimate']-arr['fixed_estimate']
        row = dict(teor)
        row.update(**basic(W**2,'emp_learning'),**basic((arr['fixed_estimate']-theta)**2,'emp_fixed_var'),
                   **basic(arr['se2']+arr['coupling_increment'],'mean_signed_adjusted_se2'),
                   **basic(arr['coupling_increment'],'emp_signed_increment'),
                   **basic(arr['adjusted_se2']-arr['se2'],'emp_positive_increment'),
                   **basic((arr['estimate']-theta)**2 - arr['se2'],'gap_direct'))
        gap = W**2-arr['learning_diag_se2']
        row.update(basic(gap,'gap_precision'),**basic(gap,'gap_audit',Z_GAP_AUDIT),
                   **basic(arr['coupling_increment'],'increment_audit',Z_GAP_AUDIT))
        if method != 't0':
            wf = base['estimate']-base['fixed_estimate']
            v_fd = teor['v_fixed']-base_theory['v_fixed']
            diff = (arr['estimate']-theta)**2-(base['estimate']-theta)**2
            row.update(exact_risk_diff=teor['exact_var']-base_theory['exact_var'],
                       exact_fixed_diff=v_fd,
                       **basic((arr['fixed_estimate']-theta)**2-(base['fixed_estimate']-theta)**2,'fixed_diff_direct'),
                       **basic(diff,'risk_diff_direct'),
                       **basic(W**2-wf**2,'risk_diff_precision',offset=v_fd),
                       **basic(diff,'risk_direct_audit',Z_RISK_AUDIT),
                       **basic(W**2-wf**2,'risk_precision_audit',Z_RISK_AUDIT,offset=v_fd))
        tests.append(row)
    return summaries,pairs,tests


def emit(path,rows):
    if not rows:
        return
    fields = list(dict.fromkeys(k for row in rows for k in row.keys()))
    with path.open('w',newline='') as fp:
        writer = csv.DictWriter(fp, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: ('' if isinstance(v,float) and not np.isfinite(v) else v) for k,v in row.items()})


def main():
    ap = ArgumentParser(description=__doc__)
    ap.add_argument('runs', type=Path, nargs='+')
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--require-full-main',action='store_true')
    ac = ap.parse_args()
    t0,c0 = time.perf_counter(),time.process_time()
    seen, stages, phases = set(), {}, set()
    meta, practical_i, practical_p, controlled_i, controlled_p, checks = [],[],[],[],[],[]
    for folder in ac.runs:
        manifest = json.loads((folder/'manifest.json').read_text())
        phases.add(manifest['phase'])
        stages[folder.name] = sha256(folder/'manifest.json')
        if len(phases)!=1:
            raise ValueError('Never pool phases')
        for c in manifest['cells']:
            if c['id'] in seen:
                raise ValueError(f'Duplicate cell {c["id"]}')
            seen.add(c['id'])
            arrays = read_cases(folder,c)
            meta.append({k:v for k,v in c.items() if k not in ('analytic','interval_methods')})
            if c['lane']=='controlled':
                a,b,d = controlled_stats(c,arrays)
                controlled_i.extend(a); controlled_p.extend(b); checks.extend(d)
            else:
                a,b = practical_stats(c,arrays)
                practical_i.extend(a); practical_p.extend(b)
    if ac.require_full_main and (phases!={'main'} or seen!={c.id for c in grid()}):
        raise ValueError('Incomplete confirmatory corpus')
    ac.out.mkdir(parents=True,exist_ok=False)
    for name,rows in zip(('cells','practical_intervals','practical_pairs','controlled_intervals','controlled_pairs','controlled_checks'),
                         (meta,practical_i,practical_p,controlled_i,controlled_p,checks)):
        emit(ac.out/f'{name}.csv',rows)
    (ac.out/'summary_manifest.json').write_text(json.dumps(dict(phase=list(phases)[0],run_manifest_sha256=stages,
        table_sha256={p.name:sha256(p) for p in sorted(ac.out.glob('*.csv'))}, source_sha256=sha256(Path(__file__)),
        wall_seconds=time.perf_counter()-t0,cpu_seconds=time.process_time()-c0,
        peak_rss_kib_linux=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),indent=2)+'\n')


if __name__=='__main__':
    main()
