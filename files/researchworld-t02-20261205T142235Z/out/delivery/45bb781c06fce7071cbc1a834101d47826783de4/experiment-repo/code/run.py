"""Run process-parallel, atomically resumable per-block bundles."""
import argparse
import concurrent.futures
import gzip
import json
import os
from pathlib import Path
import platform
import sys
import time

# Pin thread use before importing numerical libraries.
for var in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[var] = '1'
from engine import METRICS, np, run_block, torch

SCHEMA = 1


def read(path):
    with gzip.open(path, 'rt', encoding='utf-8') as file:
        return json.load(file)


def write(path, payload):
    tmp = path.with_name(path.name + f'.{os.getpid()}.tmp')
    content = json.dumps(payload, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')
    tmp.write_bytes(gzip.compress(content, compresslevel=6, mtime=0))
    os.replace(tmp, path)


def setup(flush_denormal=False):
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    if flush_denormal and not torch.set_flush_denormal(True):
        raise RuntimeError('requested flush-to-zero is unsupported on this CPU')


def task(root, spec, block, mode):
    path = root / f'{block}.json.gz'
    wall, cpu = time.perf_counter(), time.process_time()
    payload = run_block(spec, block, mode)
    payload.update({'trace_columns': METRICS, 'schema': SCHEMA,
                    'python_version': platform.python_version(), 'torch_version': str(torch.__version__),
                    'numpy_version': np.__version__, 'platform': platform.machine(), 'worker_threads': torch.get_num_threads(),
                    'worker_wall_seconds': time.perf_counter()-wall, 'worker_cpu_seconds': time.process_time()-cpu})
    write(path, payload)
    return {
        'block': block,
        'worker_wall_seconds': round(payload['worker_wall_seconds'], 3),
        'worker_cpu_seconds': round(payload['worker_cpu_seconds'], 3),
        'arms': {name: [val['fit_event'], val['held_event'], val['first_nonfinite_evaluation']]
                 for name, val in payload['arms'].items()},
        'gate_status': payload.get('gate_status')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True, type=Path)
    parser.add_argument('--wave', required=True)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--workers', type=int, default=1)
    parser.add_argument('--shard', default='0/1', help='Run only indices i where i %% m = k, written k/m.')
    args = parser.parse_args()
    spec, blocks, mode = wave(args.manifest, args.wave)
    k, m = map(int, args.shard.split('/'))
    if not (0 <= k < m):
        raise ValueError('Expected 0 <= k < m for k/m shard')
    blocks = blocks[k::m]
    root = args.out / args.wave
    root.mkdir(parents=True, exist_ok=True)
    todo = []
    for b in blocks:
        path = root / f'{b}.json.gz'
        if path.exists():
            old = read(path)
            if (old['spec'], old['block'], old['mode'], old['schema']) != (spec, b, mode, SCHEMA):
                raise ValueError(f'mismatched output (use another --out): {path}')
        else:
            todo.append(b)
    wall = time.perf_counter()
    print(json.dumps({'wave': args.wave, 'spec': spec, 'workers': args.workers,
                      'shard': args.shard, 'scheduled_blocks': len(blocks), 'reused_blocks': len(blocks)-len(todo)}), flush=True)
    flush_denormal = spec.get('flush_denormal', False)
    if args.workers == 1:
        setup(flush_denormal)
        for b in todo:
            print(json.dumps(task(root, spec, b, mode)), flush=True)
    elif todo:
        with concurrent.futures.ProcessPoolExecutor(args.workers, initializer=setup, initargs=(flush_denormal,)) as pool:
            jobs = [pool.submit(task, root, spec, b, mode) for b in todo]
            for done in concurrent.futures.as_completed(jobs):
                print(json.dumps(done.result()), flush=True)
    print(json.dumps({'wave': args.wave, 'shard': args.shard, 'exit': 'success',
                      'wall_seconds': time.perf_counter()-wall}), flush=True)


def wave(path, key):
    doc = json.loads(Path(path).read_text())
    w = doc['waves'][key]
    spec = doc.get('default_spec', {}) | w.get('override', {})
    blocks = w['blocks'] if 'blocks' in w else list(range(*w['block_range']))
    if not blocks or len(blocks) != len(set(blocks)):
        raise ValueError(f'empty or duplicate block ledger: {key}')
    return spec, blocks, w['mode']


if __name__ == '__main__':
    main()
