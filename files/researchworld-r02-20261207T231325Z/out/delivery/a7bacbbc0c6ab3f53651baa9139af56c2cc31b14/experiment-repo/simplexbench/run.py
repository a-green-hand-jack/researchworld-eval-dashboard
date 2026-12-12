"""Collect matched coverage/probe evidence and commit complete independent shards."""
import argparse
import concurrent.futures
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import sys
import time
import zipfile

for var in ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS', 'BLIS_NUM_THREADS'):
    os.environ[var] = '1'

import numpy as np

from . import design as dsg
from .generate import feature, probe, responses, valid
from .methods import calibrate, fit_scores, support_group


STATUS_FIELDS = ('phase','cell','block','method','producer','status','value','reason')
SCHEMA = 'simplex-shard-v1'


def canonical_json(d):
    return json.dumps(d, sort_keys=True, separators=(',', ':'), allow_nan=False)


def code_fingerprint():
    h = hashlib.sha256()
    for path in sorted(Path(__file__).parent.glob('*.py')):
        # Analysis/report code has its own fingerprint and does not affect producing bits.
        if path.stem not in ('design', 'generate', 'methods', 'run', 'real'):
            continue
        h.update(path.name.encode()); h.update(path.read_bytes())
    return h.hexdigest()


def planned(phase, lock=None):
    if phase == 'pilot':
        return {c: len(dsg.PILOT_BLOCKS) for c in dsg.SYNTHETIC}
    if phase == 'confirm':
        if lock is None:
            raise ValueError('confirmation must have a versioned lock')
        if lock['producer'] != code_fingerprint():
            raise ValueError('production lock producer mismatch')
        counts = lock['blocks']
        if set(counts) != set(dsg.SYNTHETIC) or any(
            not isinstance(n, int) or n < (768 if c in dsg.CHOICE else 256) for c, n in counts.items()):
            raise ValueError('production lock is missing protected cells or minimum block counts')
        return counts
    raise ValueError(f'unknown phase: {phase}')


def seed_text(phase, cell, b, stream):
    return f'{dsg.seed(phase, cell, b, stream):032x}'


def packs(mask, methods):
    return np.stack([np.packbits(dsg.bit(mask, m), axis=-1, bitorder='little') for m in methods])


def unpack(packed, methods, n):
    v = np.unpackbits(packed, count=n, axis=-1, bitorder='little')
    mask = np.zeros(v.shape[1:], np.uint16)
    for i, m in enumerate(methods):
        mask |= v[i].astype(np.uint16) * dsg.BITS[m]
    return mask


def record_cases(arr, name, p, y, h, fit, calibrated, timer, real=False, ids=None):
    s = valid(y)
    g = support_group(s, y.shape[-1], real)
    mask = calibrated.members(fit.scores(p, y, h), h, g, timer=timer)
    arr[f'{name}_s'] = s.astype(np.uint8)
    arr[f'{name}_h'] = h.astype(np.uint8)
    arr[f'{name}_mask'] = mask
    if ids is not None:
        arr[f'{name}_id'] = ids.astype(np.uint16)
    if 'HX-B' in calibrated.methods:
        assert np.array_equal(dsg.bit(mask[s == p.shape[-1]], 'HX-B'),
                              dsg.bit(mask[s == p.shape[-1]], 'HX-P'))
    return mask


def record_probes(arr, x, calibrated, fit, get_rng, panel, bank, factor, timer, real=False):
    nx, d = x.p.shape
    for k in range(1, d+1):
        m = dsg.probe_n(k, d, factor)
        gen = get_rng(f'probe/{panel}/{bank}/k{k}')
        stack = []
        for at in range(0, nx, 128):
            p = x.p[at:at+128, None, :]
            h = x.h[at:at+128, None]
            y = probe(gen, len(p), m, k, d)
            s = fit.scores(p, y, h)
            grp = int(support_group(np.array(k), d, real))
            mem = calibrated.members(s, h, grp, timer=timer)
            if k == d and not real:
                assert np.array_equal(dsg.bit(mem, 'HX-B'), dsg.bit(mem,'HX-P'))
            stack.append(packs(mem, calibrated.methods))
        arr[f'probe_{panel}_{bank}_k{k}'] = np.concatenate(stack, axis=1)
    arr[f'probe_{panel}_h'] = x.h.astype(np.uint8)


def block(phase, cell, index):
    started = time.perf_counter()
    cpu = time.process_time()
    d, pi, n, geom = dsg.decode(cell)
    methods = dsg.methods(cell)
    seeds, stages, arrays = {}, {}, {}
    f2 = [0.]

    def get_rng(stream):
        k = seed_text(phase, cell, index, stream)
        if stream in seeds:
            raise ValueError(f'namespace reused: {stream}')
        seeds[stream] = k
        return dsg.rng(phase, cell, index, stream)

    def draw(m, stream, law=geom, g=None, frac=pi):
        x, y, diag = responses(get_rng(stream), m, d, law, frac, g)
        stages[stream] = diag
        return x, y

    x, y = draw(dsg.N_FIT, 'score-fit')
    g = support_group(valid(y), d)
    fit = fit_scores(x.p, y, x.h, g, 2)
    x, y = draw(n, 'cal')
    g = support_group(valid(y), d)
    cal = calibrate(fit, x.p, y, x.h, g, methods)
    f2[0] += cal.f2_setup_cpu_s
    arrays['cal_h'] = x.h.astype(np.uint8)
    arrays['cal_s'] = valid(y).astype(np.uint8)
    for t in ('test-i', 'test-b') if pi else ('test-i',):
        x, y = draw(dsg.N_TEST_GROUP, t, g=int(t == 'test-b'))
        record_cases(arrays, t, x.p, y, x.h, fit, cal, f2)
    if geom in ('FAR', 'NEAR'):
        x, y = draw(dsg.N_TEST_GROUP, 'shift-b', law={'FAR':'NEAR','NEAR':'FAR'}[geom], g=1)
        record_cases(arrays, 'shift-b', x.p, y, x.h, fit, cal, f2)
    if cell in dsg.DIRECT:
        for pi1, name in ((pi, 'direct-base'), (.20, 'direct-target')):
            x, y = draw(dsg.N_DIRECT, name, frac=pi1)
            record_cases(arrays, name, x.p, y, x.h, fit, cal, f2)
    size_sets = [('x1','b1')]
    if phase == 'pilot' and cell in dsg.PILOT_RESOLUTION:
        size_sets += [('x1','b2'), ('x2','b1'), ('x2','b2')]
    for panel in dict.fromkeys(p for p, _ in size_sets):
        x = feature(get_rng('probe-x/' + panel), dsg.N_X, d)
        for pn, bank in size_sets:
            if pn == panel:
                record_probes(arrays, x, cal, fit, get_rng, panel, bank, 1, f2)
    if not pi:
        for name in ('test-i_mask',):
            assert np.array_equal(dsg.bit(arrays[name], 'HX-P'), dsg.bit(arrays[name], 'HX-S'))
        # Per-probe P00 interior invariant as well.
        pp = unpack(arrays[f'probe_x1_b1_k{d}'], methods, dsg.probe_n(d, d))
        assert np.array_equal(dsg.bit(pp, 'HX-P'), dsg.bit(pp, 'HX-S'))
        assert cal.cutoffs['HX-S'][1]['overflow']
    metadata = dict(phase=phase, cell=cell, index=index, block=dsg.block_id(phase,index),
                    dataset='synthetic', d=d, n=n, pi=pi, geometry=geom, methods=methods,
                    fit_counts=list(map(len,fit.group)), fit_bins=fit.bin_n, fit_scale=fit.scale.tolist(),
                    cutoffs=cal.cutoffs, seed_scheme=dsg.SEED_SCHEME, seeds=seeds,
                    overlap_diagnostics=stages, size_sets=size_sets, n_x=dsg.N_X,
                    f2_cpu_s=f2[0], cpu_s=time.process_time()-cpu, wall_s=time.perf_counter()-started,
                    peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    return metadata, arrays


def path_for(root, meta):
    return Path(root) / meta['phase'] / meta['cell'] / (meta['block'] + '.npz')


def write_npz(path, arrays):
    # NPZ with deterministic keys, pickle forbidden, and bounded compression work.
    with zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=3) as z:
        for k, v in sorted(arrays.items()):
            b = io.BytesIO()
            np.save(b, v, allow_pickle=False)
            z.writestr(k+'.npy', b.getbuffer())


def load(path):
    with np.load(path, allow_pickle=False) as z:
        meta = json.loads(z['metadata'].item())
        arr = {k:z[k] for k in z.files if k != 'metadata'}
    validate(meta, arr)
    return meta, arr


def validate(meta, arr):
    if meta['schema'] != SCHEMA:
        raise ValueError('schema mismatch')
    d = meta['d']
    nx = meta['n_x']
    methods = tuple(meta['methods'])
    assert methods == dsg.methods(meta['cell'])
    assert tuple(arr['cal_s'].shape) == (meta['n'],) and tuple(arr['cal_h'].shape) == (meta['n'],)
    if meta['dataset'] == 'synthetic':
        n = dsg.N_TEST_GROUP
        geom = meta['geometry']
        specs = {'test-i': n}
        if meta['pi'] > 0:
            specs['test-b'] = n
        if geom in ('FAR','NEAR'):
            specs['shift-b'] = n
        if meta['cell'] in dsg.DIRECT:
            specs.update({'direct-base': dsg.N_DIRECT,'direct-target': dsg.N_DIRECT})
    else:
        specs = {'test-real': nx}
    expected = {'cal_s','cal_h'}
    if meta['dataset'] != 'synthetic':
        expected.update(('cal_id','test-real_id','probe_x1_id'))
    for stem, n in specs.items():
        expected.update(f'{stem}_{i}' for i in ('s','h','mask'))
        for v in ('s','h','mask'):
            assert arr[f'{stem}_{v}'].shape == (n,)
        assert ((arr[f'{stem}_s'] >= 1) & (arr[f'{stem}_s'] <= d)).all()
        assert np.all(arr[f'{stem}_h'] < 2)
        assert not np.any(arr[f'{stem}_mask'] & (65535 ^ sum(dsg.BITS[m] for m in methods)))
        if stem == 'test-i':
            assert np.all(arr[f'{stem}_s'] == d)
        if stem in ('test-b','shift-b'):
            assert np.all(arr[f'{stem}_s'] < d)
    for panel, bank in meta['size_sets']:
        expected.add(f'probe_{panel}_h')
        assert arr[f'probe_{panel}_h'].shape == (nx,)
        for k in range(1,d+1):
            key = f'probe_{panel}_{bank}_k{k}'
            expected.add(key)
            assert arr[key].shape == (len(methods), nx, (dsg.probe_n(k,d)+7)//8)
            assert arr[key].dtype == np.uint8
    if set(arr) != expected:
        raise ValueError(f'companion roster mismatch: {set(arr)^expected}')
    for m, rows in meta['cutoffs'].items():
        if m != 'HX-B':
            assert sum(row['n'] for row in rows) == meta['n']
        assert all(row['overflow'] == (row['rank'] > row['n']) for row in rows)


def digest_arr(arr):
    h = hashlib.sha256()
    for k, v in sorted(arr.items()):
        h.update(f'{k}|{v.dtype}|{v.shape}|'.encode()); h.update(v.tobytes(order='C'))
    return h.hexdigest()


def commit(root, meta, arr, producer, lock_id):
    now = time.perf_counter(); cpu = time.process_time()
    meta.update(schema=SCHEMA, producer=producer, lock_id=lock_id, bit_digest=digest_arr(arr))
    validate(meta, arr)
    path = path_for(root, meta)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(f'.partial-{os.getpid()}')
    payload = dict(arr, metadata=np.array(canonical_json(meta)))
    write_npz(tmp, payload)
    os.replace(tmp, path)
    time_path = path.with_suffix('.time.json')
    timing = dict(serialize_wall_s=time.perf_counter()-now, serialize_cpu_s=time.process_time()-cpu,
                  shard_bytes=path.stat().st_size, peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    tmp2 = time_path.with_suffix(f'.partial-{os.getpid()}')
    tmp2.write_text(canonical_json(timing)+'\n')
    os.replace(tmp2, time_path)
    return timing


def same_committed(path, producer, lock_id, phase, cell, i):
    if not path.is_file() and not path.with_suffix('.time.json').is_file():
        return False
    meta, arr = load(path)
    expected = {'phase':phase, 'cell':cell, 'block':dsg.block_id(phase,i), 'index':i,
                'producer':producer,'lock_id':lock_id}
    if any(meta[k] != v for k,v in expected.items()) or meta['bit_digest'] != digest_arr(arr):
        raise ValueError(f'invalid/stale companion group {path} (quarantine first)')
    timing = json.loads(path.with_suffix('.time.json').read_text())
    if timing['shard_bytes'] != path.stat().st_size:
        raise ValueError(f'invalid timing companion {path}')
    return True


def task(phase, cell, i, root, producer, lock_id):
    path = path_for(root, dict(phase=phase, cell=cell, block=dsg.block_id(phase,i)))
    if same_committed(path, producer, lock_id, phase, cell, i):
        return 'reused'
    meta, arr = block(phase, cell, i)
    commit(root, meta, arr, producer, lock_id)
    return 'new'


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('phase', choices=('pilot','confirm'))
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--cell', action='append', choices=dsg.SYNTHETIC)
    ap.add_argument('--first', default=0, type=int)
    ap.add_argument('--stop', type=int)
    ap.add_argument('--workers', type=int, default=1)
    ap.add_argument('--lock', type=Path)
    args = ap.parse_args()
    lock = json.loads(args.lock.read_text()) if args.lock else None
    plan = planned(args.phase, lock)
    lid = hashlib.sha256(canonical_json(lock).encode()).hexdigest() if lock else 'development-only'
    work = [(c, i) for c in (args.cell or plan) for i in range(args.first, min(plan[c], args.stop or plan[c]))]
    producer = code_fingerprint()
    if len(work) != len(set(work)) or not work:
        ap.error('empty or duplicate run keys')
    print(f'start {args.phase} {producer=} {lid=} tasks={len(work)} workers={args.workers}', flush=True)
    failures = 0
    with concurrent.futures.ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(task,args.phase,c,i,args.out,producer,lid):(c,i) for c,i in work}
        for processed, f in enumerate(concurrent.futures.as_completed(futures),1):
            c,i = futures[f]
            try:
                result = f.result()
            except Exception as exc:
                failures += 1
                result = f'ERROR {type(exc).__name__} {exc}'
            if failures or processed % 32 == 0 or processed == len(work):
                print(f'{processed}/{len(work)} {c} {i} {result}', flush=True)
    if failures:
        sys.exit(1)


if __name__ == '__main__':
    main()
