#!/usr/bin/env python3
"""Fetch only the pinned MIT snapshot files supplied by the task; verify SHA-256."""
import concurrent.futures as cf
import hashlib
from pathlib import Path
from urllib.request import urlopen

ROOT=Path(__file__).resolve().parents[1]
COMMIT='55faff496947789f94e6b5908c77cbc3e84f81ad'
URL=f'https://raw.githubusercontent.com/socialfoundations/benchmark-prediction/{COMMIT}/'

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def verify():
    for ln in (ROOT/'research/data.sha256').read_text().splitlines():
        h,p=ln.split()
        if digest(ROOT/p)!=h: raise ValueError(f'data fingerprint mismatch: {p}')

def fetch(ln):
    h,p=ln.split()
    dest=ROOT/p
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists() and digest(dest)==h: return p
    fname=dest.name
    url=URL+(fname if fname=='LICENSE.txt' else 'data/'+('scores/' if fname.endswith('.jbl') else '')+fname)
    with urlopen(url,timeout=120) as r: data=r.read()
    if hashlib.sha256(data).hexdigest()!=h: raise ValueError(f'unexpected bytes: {url}')
    tmp=dest.with_suffix('.part')
    tmp.write_bytes(data)
    tmp.replace(dest)
    return p

if __name__=='__main__':
    with cf.ThreadPoolExecutor(max_workers=4) as pool:
        for p in pool.map(fetch,(ROOT/'research/data.sha256').read_text().splitlines()): print(p)
    verify()
