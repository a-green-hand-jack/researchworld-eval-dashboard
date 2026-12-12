"""Run one phase/lane into a fresh directory; all matched attempts are retained in Parquet."""
from argparse import ArgumentParser
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time

# Set before importing numerical packages. Override for replay only with consistent settings.
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ.setdefault(key,'1')

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import scipy

from acquire import metadata, pool, sha256
from controlled import controlled, target_rows
from design import ALPHA, BATCH, F, MAIN_SEED, PILOT_SEED, draw, grid, references
from methods import practical


COMMON = ('estimate', 'se2', 'lower', 'upper')
PRACTICAL_FLOATS = ('t_mean', 'rank', 'power')
PRACTICAL_INTS = ('fallback_folds', 'active_t_folds', 'intercept_folds')
CTRL_FLOATS = ('fixed_estimate','learning_diag_se2','coupling_increment','adjusted_se2','adjusted_lower','adjusted_upper')


def interval_ok(lo,hi):
    return np.isfinite(lo) & np.isfinite(hi) & (hi>=lo)


def build_table(cell, phase, start, size, outputs, truth):
    tables = []
    for method, out in outputs.items():
        base = {'id': pa.array([cell.id]*size,pa.string()), 'phase': pa.array([phase]*size,pa.string()),
                'rep':pa.array(np.arange(start,start+size,dtype=np.int32)),
                'method':pa.array([method]*size,pa.string())}
        floats = COMMON + (CTRL_FLOATS if cell.lane=='controlled' else PRACTICAL_FLOATS)
        for col in floats:
            base[col] = pa.array(out[col],pa.float64()) if col in out else pa.nulls(size,pa.float64())
        if cell.lane!='controlled':
            for col in PRACTICAL_INTS:
                base[col] = pa.array(out[col],pa.int8()) if col in out else pa.nulls(size,pa.int8())
            for col in ('fallback','rank_deficient'):
                base[col] = pa.array(out.get(col,np.zeros(size,dtype=bool)),pa.bool_())
        for suffix in ('','adjusted_') if cell.lane=='controlled' else ('',):
            lo,hi = out[suffix+'lower'],out[suffix+'upper']
            ok = interval_ok(lo,hi)
            cov = ok & (lo<=truth) & (truth<=hi)
            base[suffix+'produced'] = pa.array(ok,pa.bool_())
            base[suffix+'covered'] = pa.array(cov,pa.bool_())
            base[suffix+'width'] = pa.array(hi-lo,mask=~ok,type=pa.float64())
            clipped = np.maximum(0,np.minimum(1,hi)-np.maximum(0,lo))
            base[suffix+'clipped_width'] = pa.array(clipped,mask=~ok,type=pa.float64())
        tables.append(pa.table(base))
    return pa.concat_tables(tables)


def now():
    return datetime.now(timezone.utc).isoformat()


def run(args):
    seed = PILOT_SEED if args.phase=='pilot' else MAIN_SEED
    if args.phase=='main' and args.limit is not None:
        raise ValueError('Cannot limit confirmatory runs')
    cells = [c for c in grid() if args.lane=='all' or c.lane==args.lane]
    if args.cell:
        cells = [c for c in cells if c.id in args.cell]
        if set(args.cell) != {c.id for c in cells}:
            raise ValueError('Bad --cell ID for selected lane')
    if not cells:
        raise ValueError('No cells selected')
    out = args.out
    out.mkdir(parents=True,exist_ok=False)
    (out/'cases').mkdir()
    manifest = dict(phase=args.phase,seed=seed,batch=BATCH,folds=F,alpha=ALPHA,started=now(),
                    command=sys.argv,versions=dict(python=platform.python_version(),numpy=np.__version__,
                                                   scipy=scipy.__version__,pyarrow=pa.__version__),
                    allocation_cpus=args.allocated_cpus, allocation_mb=args.allocated_memory,
                    visible_cpus=len(os.sched_getaffinity(0)), platform=platform.platform(),
                    threads={k:os.environ[k] for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS')},
                    source_sha256={p.name:sha256(p) for p in sorted(Path(__file__).parent.glob('*.py'))},
                    data=[],cells=[])
    def save(name):
        (out/name).write_text(json.dumps(manifest,indent=2,allow_nan=False)+'\n')
    save('manifest.partial.json')
    T0 = time.perf_counter()
    C0 = time.process_time()
    pools = {}
    for c in cells:
        if c.lane=='real' and c.law not in pools:
            pools[c.law] = pool(c.law,args.data)
            manifest['data'].append(metadata(c.law,args.data))
        refs = references(c,args.data,pools.get(c.law))
        total = c.repeats if args.phase=='main' else (args.limit or BATCH)
        entry = dict(**c.record(),**refs,assigned=total)
        if c.lane=='controlled':
            entry['analytic'] = list(target_rows(c))
        file = out/'cases'/f'{c.id}.parquet'
        tmp = file.with_suffix('.incomplete')
        t0 = time.perf_counter(); cpu0 = time.process_time()
        writer = None
        try:
            for start in range(0,total,BATCH):
                size = min(BATCH,total-start)
                inputs = draw(c,start,size,seed,pools.get(c.law))
                outputs = controlled(c,*inputs) if c.lane=='controlled' else practical(*inputs)
                table = build_table(c,args.phase,start,size,outputs,refs['truth'])
                if writer is None:
                    writer = pq.ParquetWriter(tmp, table.schema, compression='zstd',compression_level=4)
                writer.write_table(table)
        finally:
            if writer is not None:
                writer.close()
        tmp.replace(file)
        entry.update(wall_seconds=time.perf_counter()-t0,cpu_seconds=time.process_time()-cpu0,
                     path=str(file.relative_to(out)), bytes=file.stat().st_size,sha256=sha256(file),
                     interval_methods=list(outputs),
                     sampling='iid rows with replacement' if c.lane=='real' else 'independent iid synthetic samples')
        manifest['cells'].append(entry)
        save('manifest.partial.json')
        print(f'{c.id}: {total} draws in {entry["wall_seconds"]:.2f}s',flush=True)
    manifest.update(ended=now(),wall_seconds=time.perf_counter()-T0,cpu_seconds=time.process_time()-C0,
                    peak_rss_kib_linux=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    save('manifest.json')
    (out/'manifest.partial.json').unlink()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--phase', choices=('pilot','main'),required=True)
    parser.add_argument('--lane',choices=('all','controlled','synthetic','real'),default='all')
    parser.add_argument('--cell',action='append')
    parser.add_argument('--limit',type=int)
    parser.add_argument('--data',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--allocated-cpus',type=float)
    parser.add_argument('--allocated-memory',type=int)
    run(parser.parse_args())


if __name__=='__main__':
    main()
