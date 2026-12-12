"""Fixed disjoint CIFAR-10H pipeline, for observed vote fractions only."""
import argparse
import hashlib
import json
from pathlib import Path
import pickle
import resource
import tarfile
import time
import urllib.request

from . import run
from . import design as dsg
from .generate import probe, valid
from .methods import calibrate, fit_scores, support_group

import numpy as np
from scipy.special import xlogy
from sklearn.ensemble import ExtraTreesRegressor

FILES = {
    'cifar-10-python.tar.gz': ('https://www.cs.toronto.edu/~kriz/cifar-10-python.tar.gz',
        '6d958be074577803d12ecdefd02955f39262c83c16fe9348329d7fe0b5c001ce'),
    'cifar10h-counts.npy': ('https://raw.githubusercontent.com/jcpeterson/cifar-10h/389f22d9d300ec71a4c44735d46f550c94b957ab/data/cifar10h-counts.npy',
        '9b36b4550349af56c79083356312eb4af856cc5fd3caf1f669d40b9d0bbb69ff'),
}
MODEL = dict(n_estimators=256, max_features=.65, min_samples_leaf=4, random_state=20261117, n_jobs=1)


def fetch(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for name, (url, expected) in FILES.items():
        dest = folder / name
        if not dest.exists():
            tmp = dest.with_suffix('.partial')
            urllib.request.urlretrieve(url, tmp)
            check_hash(tmp, expected)
            tmp.replace(dest)
        check_hash(dest, expected)


def check_hash(path, expected):
    with path.open('rb') as f:
        got = hashlib.file_digest(f, 'sha256').hexdigest()
    if got != expected:
        raise ValueError(f'invalid input hash for {path.name}: {got}')


def data(folder):
    for name, (_, expected) in FILES.items():
        check_hash(folder/name, expected)
    # The archive matches the pinned SHA-256 and original published MD5.
    # Do not pickle-load any other/unverified files.
    with tarfile.open(folder / 'cifar-10-python.tar.gz', 'r:gz') as arc:
        with arc.extractfile('cifar-10-batches-py/test_batch') as f:
            batch = pickle.load(f, encoding='bytes')
    images = batch[b'data']
    counts = np.load(folder / 'cifar10h-counts.npy', allow_pickle=False, mmap_mode='r')
    assert images.shape == (10000,3072) and images.dtype == np.uint8
    assert counts.shape == (10000,10) and np.issubdtype(counts.dtype, np.integer)
    return images, counts


def features(images):
    x = images.reshape(-1,3,32,32).astype(np.float64)/255
    n = len(x)
    tile = x.reshape(n,3,4,8,4,8)
    color = np.concatenate((tile.mean(axis=(3,5)).reshape(n,-1), tile.std(axis=(3,5)).reshape(n,-1)),axis=1)
    lum = np.einsum('c,ncij->nij', np.array([.299,.587,.114]), x)
    dy, dx = np.gradient(lum, axis=(1,2))
    mag = np.hypot(dx,dy)
    orient = np.floor((np.arctan2(dy,dx)+np.pi) * (8/(2*np.pi))).astype(np.intp) % 8
    hist = np.stack([np.sum((mag*(orient == k)).reshape(n,4,8,4,8),axis=(2,4)) for k in range(8)],-1)
    hist /= hist.sum(-1,keepdims=True) + 1e-12
    return np.column_stack((color,hist.reshape(n,-1)))


def fractions(counts, idx):
    a = counts[idx]
    if np.min(a) < 0 or (a.sum(1) <= 0).any():
        raise ValueError('invalid votes')
    y = a / a.sum(1, keepdims=True)
    valid(y)
    return y


def point_quality(p, y):
    return dict(mean_tv=float(np.mean(.5*np.sum(np.abs(y-p),axis=1))),
                mean_sq_l2=float(np.mean(np.sum((y-p)**2,axis=1))),
                mean_cross_entropy=float(-np.mean(np.sum(xlogy(y,np.maximum(p,1e-15)),axis=1))))


def analyze(phase, input_dir, out, lock=None):
    t0 = time.perf_counter(); c0 = time.process_time()
    producer = run.code_fingerprint()
    if phase == 'confirm':
        run.planned(phase, lock)
    lid = hashlib.sha256(run.canonical_json(lock).encode()).hexdigest() if lock else 'development-only'
    part = dsg.real_splits()[phase]
    inputs, counts = data(input_dir)
    after_load = time.perf_counter()
    # Access only the chosen phase's IDs; no official hard labels used.
    pieces = {role: features(inputs[ids]) for role, ids in part.items()}
    fit_y = fractions(counts, part['fit'])
    learner = ExtraTreesRegressor(**MODEL).fit(pieces['fit'],fit_y)
    fit_wall = time.perf_counter() - after_load
    predictions = {}
    entropies = {}
    for role in ('score','cal','test'):
        p = learner.predict(pieces[role]); p /= p.sum(axis=1,keepdims=True)
        valid(p)
        predictions[role] = p
        entropies[role] = -np.sum(xlogy(p,p),axis=1)
    ent_cut = float(np.median(entropies['score']))
    h = {key: (v > ent_cut).astype(np.int8) for key,v in entropies.items()}
    y = {role: fractions(counts,part[role]) for role in ('score','cal','test')}
    s = {role: valid(arr) for role,arr in y.items()}
    group = {key:support_group(v,10,True) for key,v in s.items()}
    fit = fit_scores(predictions['score'],y['score'],h['score'],group['score'],3)
    qdiag = {'extra_trees':point_quality(predictions['test'],y['test']),
             'fit_mean':point_quality(fit_y.mean(axis=0),y['test'])}
    after_fit = time.perf_counter()
    ns = dsg.CIFAR_NUMBERS if phase == 'confirm' else dsg.PILOT_REAL_NUMBERS
    real_block = 'CIFAR10H-FIXED' if phase == 'confirm' else 'CIFAR10H-DEVELOPMENT'
    cal_scores = fit.scores(predictions['cal'],y['cal'],h['cal'])
    test_scores = fit.scores(predictions['test'],y['test'],h['test'])
    nx = len(part['test']); d = 10
    sets = {}
    bank_seed = {}
    for n in ns:
        cell = f'CIFAR10H-N{n:03d}'
        methods = dsg.methods(cell)
        calibrated = calibrate(fit,predictions['cal'][:n],y['cal'][:n],h['cal'][:n],group['cal'][:n],methods,
                               {m:v[:n] for m,v in cal_scores.items()})
        arr = dict(cal_id=part['cal'][:n].astype(np.uint16), cal_s=s['cal'][:n].astype(np.uint8),
                   cal_h=h['cal'][:n].astype(np.uint8), probe_x1_id=part['test'].astype(np.uint16),
                   probe_x1_h=h['test'].astype(np.uint8))
        arr.update({'test-real_id':part['test'].astype(np.uint16), 'test-real_s':s['test'].astype(np.uint8),
                    'test-real_h':h['test'].astype(np.uint8),
                    'test-real_mask':calibrated.members(test_scores,h['test'],group['test'])})
        sets[n] = (cell, methods, calibrated, arr)
    # Common probes on the fixed X panel across methods AND all nested slices.
    for k in range(1,d+1):
        stream = f'probe/x1/b1/k{k}'
        bank_seed[stream] = run.seed_text(phase, 'CIFAR10H', 0, stream)
        rng = dsg.rng(phase, 'CIFAR10H', 0, stream)
        m = dsg.probe_n(k,d)
        grp = int(support_group(np.array(k),d,True))
        for n in ns:
            sets[n][3][f'probe_x1_b1_k{k}'] = np.empty((len(sets[n][1]),nx,(m+7)//8),np.uint8)
        for at in range(0,nx,128):
            p = predictions['test'][at:at+128,None,:]
            hv = h['test'][at:at+128,None]
            candidates = probe(rng,len(p),m,k,d)
            sc = fit.scores(p,candidates,hv)
            for _, methods, cal, arr in sets.values():
                arr[f'probe_x1_b1_k{k}'][:,at:at+len(p),:] = run.packs(cal.members(sc,hv,grp),methods)
    elapsed = time.perf_counter() - t0; used = time.process_time() - c0
    for n, (cell, methods, cal, arr) in sets.items():
        metadata = dict(phase=phase, cell=cell, index=0, block=real_block,
                        dataset='CIFAR10H', d=d, n=n, methods=methods, fit_counts=list(map(len,fit.group)),
                        fit_bins=fit.bin_n, fit_scale=fit.scale.tolist(), cutoffs=cal.cutoffs,
                        seed_scheme=dsg.SEED_SCHEME, seeds=bank_seed, size_sets=[('x1','b1')], n_x=nx,
                        fit_sizes={key:len(ids) for key,ids in part.items()}, fit_model=MODEL,
                        point_quality=qdiag, entropy_cutoff=ent_cut, raw_input_hashes={k:v[1] for k,v in FILES.items()},
                        timing_scope=f'all {len(ns)} nested slices share preparation/probe scores',
                        cpu_s=used, wall_s=elapsed, load_wall_s=after_load-t0, feature_fit_wall_s=fit_wall,
                        fitting_total_wall_s=after_fit-t0, peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        path = run.path_for(out, metadata)
        if path.exists():
            prev, old = run.load(path)
            if prev['producer'] != producer or prev['lock_id'] != lid or run.digest_arr(old) != run.digest_arr(arr):
                raise ValueError(f'conflicting fixed benchmark at {path}')
            print(f'verified existing {cell} {phase}', flush=True)
            continue
        info = run.commit(out, metadata, arr, producer, lid)
        print(f'{cell} {phase} {info}', flush=True)
    print(f'{phase} real generation+evaluation CPU s (shared): {used:.3f}', flush=True)
    return sets


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('phase',choices=('fetch','pilot','confirm'))
    ap.add_argument('--inputs',required=True,type=Path)
    ap.add_argument('--out',type=Path)
    ap.add_argument('--lock',type=Path)
    args=ap.parse_args()
    if args.phase == 'fetch':
        fetch(args.inputs)
    else:
        if not args.out:
            ap.error('specify --out')
        opts = json.loads(args.lock.read_text()) if args.lock else None
        analyze(args.phase,args.inputs,args.out,opts)


if __name__ == '__main__':
    main()
