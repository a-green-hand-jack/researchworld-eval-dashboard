"""Score-only frame setup and isolated ordered audit draw generation."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import urllib.request
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CELLS = json.loads((ROOT/'config/cells.json').read_text())
DATA = {
    'forest': ('1Vqi1wSmVnWh_2lLQuDwrhkGcipvoWBc0', 1596,
               '9708f3be14850a55d03f88dad235c87b4a3b6c6e8cb81173cc580de8f7386ade'),
    'galaxies': ('1pDLQesPhbH5fSZW1m4aWC-wnJWnp1rGV', 16743,
                  '7be1d40a049f524fc51e150281541359a47c5eca80343dfac5b1c457fd7eae99'),
}
PINNED = '00986b682e56b47e2fb14d1a2bcc009fd75a1b64'
R_URL = f'https://raw.githubusercontent.com/bartroff792/hyper/{PINNED}/R/hyperMCI.R'
R_HASH = 'a5d853de904695855ea0dde677003e1876a2aba3e5d369e5afa48c013d027f19'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify(path, expected):
    got = digest(path)
    if got != expected:
        raise ValueError(f'{path}: SHA-256 got {got}; expected {expected}')
    return got


def retrieve(data_dir):
    data_dir.mkdir(parents=True, exist_ok=True)
    for name,(did,_,h) in DATA.items():
        path = data_dir/(name+'.npz')
        if not path.exists():
            subprocess.run(['gdown', did, '-O', str(path)], check=True, timeout=90)
        verify(path,h)
    path = data_dir/'hyperMCI.R'
    if not path.exists():
        with urllib.request.urlopen(R_URL, timeout=30) as response:
            path.write_bytes(response.read())
    verify(path,R_HASH)


def get_raw(cell,data_dir):
    spec = CELLS[cell]
    if 'dataset' in spec:
        name = spec['dataset']
        _,M,h = DATA[name]
        path = data_dir/(name+'.npz')
        verify(path,h)
        with np.load(path,allow_pickle=False) as f:
            y,s = f['Y'],f['Yhat']
        if y.shape != (M,) or s.shape != (M,) or not np.isin(y,[0,1]).all():
            raise ValueError(f'{name}: shape or binary-label schema mismatch')
        lineage = {'dataset':name,'source':'ppi-python v0.2.3, Y/Yhat', 'input_sha256':h}
    else:
        counts = np.array([500,2000,2000,500])
        k = np.rint(counts * spec['band_positive_fraction']).astype(int)
        assert counts.sum() == spec['M']
        s = np.repeat([.05,.45,.55,.95],counts)
        # Deterministic frame ordering. Ordered SRS is invariant to row order.
        y = np.concatenate([(np.arange(a) < b).astype(float) for a,b in zip(counts,k)])
        lineage = {'dataset':cell.rsplit('-',1)[0], 'source':'fixed synthetic frame',
                   'band_K':';'.join(map(str,k)), 'band_M':';'.join(map(str,counts))}
    s = np.ascontiguousarray(s,dtype='<f8')
    y = np.ascontiguousarray(y,dtype='<f8')
    if not np.isfinite(s).all() or not ((0<=s)&(s<=1)).all():
        raise ValueError(f'{cell}: nonfinite or out-of-bounds score')
    lineage['frame_sha256'] = hashlib.sha256(s.tobytes()+y.tobytes()).hexdigest()
    return s,y,lineage


def partition(s,rule):
    v,n = np.unique(s,return_counts=True)
    if len(v)==1:
        return np.zeros(len(s),dtype=np.bool_), float(v[0])
    if rule == 'cut at .9':
        cut = .9
    elif rule == 'balanced score-only':
        cut = v[np.argmin(abs(2*n.cumsum()[:-1]-len(s)))]
    else:
        raise ValueError(f'unknown cut rule {rule}')
    return s > cut, float(cut)


def mask(M,n,namespace,cell,rep):
    seed_words = np.frombuffer(hashlib.sha256(f'{namespace}/{cell}/{rep}'.encode()).digest(),dtype='<u4')
    rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence(list(map(int,seed_words)))))
    return rng.choice(M,n,replace=False,shuffle=True).astype(np.int32)


if __name__ == '__main__':
    p=argparse.ArgumentParser()
    p.add_argument('data_dir',type=Path)
    retrieve(p.parse_args().data_dir)
