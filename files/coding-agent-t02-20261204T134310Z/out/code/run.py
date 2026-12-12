#!/usr/bin/env python3
"""Build and run the CPU experiment. Each configuration is an atomic CSV + JSON pair."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, asdict, replace
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent
BIN = ROOT / 'build/train'
DATA = ROOT / 'runs'


@dataclass(frozen=True)
class Config:
    width: int
    seed: int
    decay: float
    p: int = 23
    fraction: float = .5
    steps: int = 6000
    stride: int = 10
    lr: float = .01
    init: float = 1.
    op: int = 0
    switch_step: int = 0

    @property
    def args(self):
        return list(map(str, (self.p, self.width, self.fraction, self.seed, self.steps,
                              self.stride, self.lr, self.decay, self.init, self.op,
                              self.switch_step)))

    @property
    def basename(self):
        return (f'p{self.p}_w{self.width}_f{self.fraction:g}_s{self.seed}_t{self.steps}'
                f'_i{self.stride}_lr{self.lr:g}_d{self.decay:g}_a{self.init:g}'
                f'_op{self.op}_sw{self.switch_step}')


def configs(group):
    if group == 'main':
        return [Config(w, s, d, p=17, fraction=.8, steps=5000)
                for s in range(1000, 1024) for d in (0., 1.) for w in (16, 32, 64, 128)]
    if group == 'late':
        return [replace(c, switch_step=500) for c in configs('main')
                if c.decay == 1 and c.width in (16, 64)]
    if group == 'extend':
        return [replace(c, steps=20000) for c in configs('main')
                if c.decay == 1 and c.width in (16, 64, 128)]
    if group == 'components':
        return [c for c in configs('main') if c.width in (16, 64)] + configs('late')
    if group == 'scope':
        return [Config(w, s, d, p=p, fraction=f, steps=5000)
                for p, f, start in [(17, .7, 2000), (17, .9, 2000), (23, .8, 3000)]
                for s in range(start, start+16) for d in (0., 1.) for w in (16, 64)]
    if group == 'screen':
        return [Config(w, s, d, p=p, fraction=f, steps=5000)
                for s in (35, 36) for p in (17, 23) for f in (.7, .8, .9)
                for d in (1., 0.) for w in (16, 64)]
    if group == 'pilot':
        return [Config(w, s, d, fraction=f)
                for s in (31, 32) for d in (1., .1, 0.) for f in (.5, .4)
                for w in (16, 32, 64, 128)]
    if group == 'calibrate':
        return [Config(w, s, d, fraction=f, steps=12000)
                for s in (33, 34) for f in (.6, .7) for d in (1., 2., 4.)
                for w in (16, 32, 128)]
    raise ValueError(group)


def build(source='train.cpp', binary=BIN):
    from importlib.util import find_spec
    libdir = Path(find_spec('scipy').origin).resolve().parent.parent / 'scipy.libs'
    lib, = libdir.glob('libscipy_openblas-*.so')
    BIN.parent.mkdir(exist_ok=True)
    cmd = [os.environ.get('CXX', 'g++'), '-std=c++17', '-O3', '-march=native', '-Wall',
           '-Wextra', str(ROOT / source), str(lib), f'-Wl,-rpath,{libdir}', '-o', str(binary)]
    subprocess.run(cmd, check=True, cwd=ROOT)


def run(item):
    group, c = item
    path = DATA / group / c.basename
    csv, meta = (Path(str(path)+s) for s in ('.csv', '.json'))
    if csv.exists() and meta.exists():
        return
    tmp = Path(str(csv)+'.tmp')
    tmpmeta = Path(str(meta)+'.tmp')
    env = os.environ.copy()
    env.update(OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1')
    for key, group_names in [('GROK_SUBNORMALS', ('pilot',)),
                             ('GROK_COMPONENTS', ('components', 'extend'))]:
        env.pop(key, None)
        if group in group_names:
            env[key] = '1'
    ret = subprocess.run([str(BIN), *c.args, str(tmp)], check=True, env=env,
                         text=True, capture_output=True)
    info = asdict(c) | dict(elapsed_sec=float(ret.stdout.strip()))
    tmpmeta.write_text(json.dumps(info, sort_keys=True) + '\n')
    tmp.replace(csv)
    tmpmeta.replace(meta)
    print(group, c.basename, f"{info['elapsed_sec']:.2f}s", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('group', nargs='*')
    ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--test', action='store_true')
    args = ap.parse_args()
    if args.test:
        binary = BIN.with_name('test_train')
        build('test_train.cpp', binary)
        subprocess.run([str(binary)], check=True, env=os.environ | {'OPENBLAS_NUM_THREADS': '1'})
    if not args.group:
        return
    if not BIN.exists() or BIN.stat().st_mtime < (ROOT / 'train.cpp').stat().st_mtime:
        build()
    for g in args.group:
        (DATA / g).mkdir(parents=True, exist_ok=True)
        with ThreadPoolExecutor(args.jobs) as pool:
            list(pool.map(run, [(g, c) for c in configs(g)]))


if __name__ == '__main__':
    main()
