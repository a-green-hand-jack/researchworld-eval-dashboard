"""Cross-check the locked grid, attempt records and released reductions; no new fitting."""
import argparse
import csv
import json
from pathlib import Path
import resource
import time

from run import interval_ok
from acquire import metadata, sha256
from design import ALPHA, BATCH, F, MAIN_SEED, grid
from summarize import read_cases
import numpy as np


def check(ok, message):
    if not ok:
        raise ValueError(message)


def table(folder,name,keys):
    with (folder/f'{name}.csv').open(newline='') as f:
        rows = list(csv.DictReader(f))
    out = {tuple(r[k] for k in keys):r for r in rows}
    check(len(out)==len(rows),f'Duplicate keys in {name}')
    return out


def eq(x,y,msg):
    if (not x and not np.isfinite(y)):
        return
    check(bool(x) and np.isclose(float(x),y,rtol=1e-12,atol=1e-14),f'{msg}: {x} != {y}')


def audit(root,data):
    then,cpu = time.perf_counter(),time.process_time()
    d = {c.id:c for c in grid()}
    summ = root/'summary'
    s = json.loads((summ/'summary_manifest.json').read_text())
    check(s['phase']=='main','Not confirmatory summary')
    for name,digest in s['table_sha256'].items():
        check(sha256(summ/name)==digest,f'Bad summary hash: {name}')
    check(sha256(Path(__file__).with_name('summarize.py'))==s['source_sha256'],'Reducer source differs')
    c_rows = table(summ,'cells',('id',))
    p_int = table(summ,'practical_intervals',('id','method','variant'))
    c_int = table(summ,'controlled_intervals',('id','method','variant'))
    p_pair = table(summ,'practical_pairs',('id','left','right'))
    c_pair = table(summ,'controlled_pairs',('id','method','left','right'))
    checkrows = table(summ,'controlled_checks',('id','method'))
    check(set(c_rows)=={(i,) for i in d},'Summary grid differs')
    jobs, audits, stats = {}, {}, {}
    seen = set()
    primary = []
    for lane in ('controlled','synthetic','real'):
        folder = root/lane
        manifest = folder/'manifest.json'
        check(sha256(manifest)==s['run_manifest_sha256'][lane],f'Summary referenced wrong {lane} run')
        m = json.loads(manifest.read_text())
        check((m['phase'],m['seed'],m['batch'],m['folds'],m['alpha'])==('main',MAIN_SEED,BATCH,F,ALPHA), f'Wrong {lane} stage metadata')
        for name,digest in m['source_sha256'].items():
            check(sha256(Path(__file__).with_name(name))==digest,f'Delivered source differs from executed code: {name}')
        for entry in m['data']:
            if data:
                check(metadata(entry['dataset'],data)==entry, f'Real row law differs: {entry["dataset"]}')
        files = 0
        draws = 0
        produced = 0
        attempts = 0
        bytes_ = 0
        for cell in m['cells']:
            id_ = cell['id']; spec = d[id_]
            check(id_ not in seen,f'Repeated cell {id_}')
            seen.add(id_)
            check(cell['lane']==spec.lane==lane,f'Incorrect lane at {id_}')
            for k,v in spec.record().items():
                check(cell[k]==v,f'Incorrect {k} at {id_}')
            check(spec.repeats==cell['assigned'],f'Incomplete attempt assignment {id_}')
            check(c_rows[(id_,)]['sha256']==cell['sha256'],f'Wrong summary raw hash {id_}')
            arrays = read_cases(folder,cell)
            draws += spec.repeats
            files += 1
            bytes_ += cell['bytes']
            for method,a in arrays.items():
                for variant,pref in ((('diag',''),('adjusted','adjusted_')) if lane=='controlled' else (('raw',''),)):
                    row = (c_int if lane=='controlled' else p_int).pop((id_,method,variant))
                    lo,hi = a[pref+'lower'],a[pref+'upper']
                    ok = interval_ok(lo,hi)
                    cov = ok & (lo<=cell['truth']) & (cell['truth']<=hi)
                    check(np.array_equal(ok,a[pref+'produced']) and np.array_equal(cov,a[pref+'covered']),f'Attempt eligibility differs at {id_}/{method}/{variant}')
                    check(np.allclose(a[pref+'width'][ok],hi[ok]-lo[ok]) and np.all(np.isnan(a[pref+'width'][~ok])),f'Raw widths differ at {id_}/{method}/{variant}')
                    check(int(row['assigned'])==len(cov) and int(row['covered_count'])==cov.sum() and int(row['produced_count'])==ok.sum() and int(row['failed_count'])==(~ok).sum(),f'Wrong summary denominators {id_}/{method}/{variant}')
                    eq(row['mean_width'],(hi[ok]-lo[ok]).mean() if ok.any() else np.nan,f'Width {id_}/{method}/{variant}')
                    eq(row['coverage'],cov.mean(),f'Coverage {id_}/{method}/{variant}')
                    attempts += len(cov)
                    produced += ok.sum()
                if lane=='controlled':
                    p = c_pair.pop((id_,method,'adjusted','diag'))
                    left,right,pref = a,a,'adjusted_'
                    ch = checkrows.pop((id_,method))
                    exact = next(row for row in cell['analytic'] if row['method']==method)
                    eq(ch['exact_var'],exact['exact_var'],f'Exact variance {id_}/{method}')
                    eq(ch['exact_coupling'],exact['exact_coupling'],f'Exact coupling {id_}/{method}')
                    for stem,audit_stem in [('exact_coupling','gap_audit'),('exact_coupling','increment_audit')]+([('exact_risk_diff','risk_direct_audit'),('exact_risk_diff','risk_precision_audit')] if method!='t0' else []):
                        k = audits.setdefault(audit_stem,dict(within=0,total=0,outside=[]))
                        k['total']+=1
                        if float(ch[audit_stem+'_lo']) <= float(ch[stem]) <= float(ch[audit_stem+'_hi']):
                            k['within']+=1
                        else:
                            k['outside'].append(dict(id=id_,method=method))
                elif method=='risk_rule':
                    continue
                else:
                    p = p_pair.pop((id_,'risk_rule',method))
                    left,right,pref = arrays['risk_rule'],a,''
                    if p['primary_contrast']=='True':
                        primary.append(p)
                good = left[pref+'produced'] & right['produced']
                lc,rc = left[pref+'covered'],right['covered']
                check(int(p['common_produced'])==good.sum() and int(p['left_only_covers'])==(lc & ~rc).sum() and int(p['right_only_covers'])==(rc & ~lc).sum(),f'Paired denominators differ {id_}/{method}')
                w1,w2 = left[pref+'width'][good],right['width'][good]
                eq(p['coverage_diff'],(lc.astype(float)-rc).mean(),f'Paired coverage {id_}/{method}')
                eq(p['width_diff'],(w1-w2).mean() if len(w1) else np.nan,f'Paired width {id_}/{method}')
                eq(p['width_ratio'],w1.sum()/w2.sum() if w2.sum()>0 else np.nan,f'Paired ratio {id_}/{method}')
        stats[lane] = dict(cells=files, draws=draws, interval_attempts=attempts, nonproduced_intervals=int(attempts-produced), case_bytes=bytes_)
        jobs[lane] = {k:m[k] for k in ('wall_seconds','cpu_seconds','peak_rss_kib_linux','allocation_cpus','allocation_mb')}
    check(seen==set(d) and not any((p_int,c_int,p_pair,c_pair,checkrows)),'Missing or extraneous cells or summary rows')
    check(len(primary)==4,'Expected four primary comparisons')
    return dict(stage='post-run corpus audit without refitting', input_summary_manifest=sha256(summ/'summary_manifest.json'),
                input_design=sha256(Path(__file__).with_name('design.py')), runtime=jobs, counts=stats, controlled_audits=audits,
                wall_seconds=time.perf_counter()-then,cpu_seconds=time.process_time()-cpu,
                peak_rss_kib_linux=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('results',type=Path)
    parser.add_argument('--data',type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.results,args.data),indent=2))


if __name__=='__main__':
    main()
