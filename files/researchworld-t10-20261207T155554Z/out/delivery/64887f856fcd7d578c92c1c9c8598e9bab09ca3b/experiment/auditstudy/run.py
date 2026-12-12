"""Run keyed, atomic ordered-audit shards. Exact endpoints are integer total counts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import time
import numpy as np
import scipy
import numba
import llvmlite
from .data import CELLS, ROOT, DATA, R_HASH, digest, get_raw, mask, partition, verify
from . import hg, bet, wald

METHODS = ('LOCAL-HG','SRS-HG','SRS-HYPERMCI','PPI-BET','PPI-BET-BIN','FULL-HG','RECT-HG',
           'PPI-FPC','PPI-PP-FPC','PPI-BIN-WALD','STRAT-WALD','STRATPPI-TUNED-WALD')
PRIMARY = 'S-CANCEL-500'
SHARD = 256
CAP = 8192
DEV = 'proof-and-pilot-ordered-srs-v1-0cb17d534b9eaf1d'
FINAL = 'confirm-ordered-srs-v2-a7260b680224729f'


def canonical(o):
    return json.dumps(o,sort_keys=True,separators=(',',':')).encode()


def numeric_env():
    return dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                numba=numba.__version__, llvmlite=llvmlite.__version__,
                platform=platform.machine(), fastmath=False)


def code_inventory():
    paths = sorted((ROOT/'auditstudy').glob('*.py'))+sorted((ROOT/'config').glob('cells.json'))
    return {p.relative_to(ROOT).as_posix(): digest(p) for p in paths}


def pilot_config():
    return {'namespace': DEV,'counts':{c:256 if c==PRIMARY else 24 for c in CELLS},
            'cap':CAP,'shard':SHARD,'methods':list(METHODS),'fingerprint':'development-v1'}


def load_config(path,table_dir,data_dir):
    if path is None:
        return pilot_config()
    cfg = json.loads(path.read_text())
    check = {k:v for k,v in cfg.items() if k!='fingerprint'}
    if cfg['fingerprint'] != hashlib.sha256(canonical(check)).hexdigest():
        raise ValueError('frozen manifest digest mismatch')
    if cfg['environment'] != numeric_env() or cfg['code'] != code_inventory():
        raise ValueError('runtime or code does not match frozen producer')
    if cfg['namespace'] == DEV or cfg['methods'] != list(METHODS) or set(cfg['counts']) != set(CELLS):
        raise ValueError('method, count or assessment identity mismatch')
    for f,h in cfg['tables'].items():
        verify(table_dir/f,h)
    for f,h in cfg['inputs'].items():
        verify(data_dir/f,h)
    return cfg


class Panel:
    """Cannot access unsampled outcomes: only s at setup, ordered (idx, y) at inference."""
    def __init__(self,s,n,rule,tab,cap):
        self.s,self.M,self.n,self.cap = s,len(s),n,cap
        self.b,self.cut = partition(s,rule)
        self.b_float = self.b.astype(float)
        self.score_bin = .25+.5*self.b_float
        self.M1 = int(self.b.sum())
        self.M0 = self.M-self.M1
        self.stats0 = (s.mean(),s.var())
        self.statsb = (self.b_float.mean(),self.b_float.var())
        self.info = bet.frame_info(s)
        self.bininfo = bet.frame_info(self.score_bin)
        self.srs,self.mci = tab['srs'],tab['hypermci']
        if self.M1:
            s0,s1 = s[~self.b],s[self.b]
            self.stats2 = (s0.mean(),s1.mean(),s0.var(),s1.var())
            self.ws = hg.workspace((self.M0,self.M1),n)

    def work(self,idx,y,rep):
        s = self.s[idx]
        b = self.b[idx]
        bf = self.b_float[idx]
        ft = self.score_bin[idx]
        M0,M1,M = self.M0,self.M1,self.M
        m1,x1,x = int(b.sum()),int(y[b].sum()),int(y.sum())
        m0,x0 = len(y)-m1,x-x1
        values = np.empty((len(METHODS),3))
        scales = np.empty(len(METHODS),np.uint16)
        nodes = np.zeros(len(METHODS),np.int32)
        times = np.empty(len(METHODS),np.int64)
        values[:,:]=np.nan
        for j in range(len(METHODS)):
            t0=time.perf_counter_ns()
            if j in (0,5,6):
                if not M1:
                    l,u,f = self.srs[x]
                    f |= hg.CONSTANT
                    k = 0
                else:
                    mode = {0:0,5:1,6:2}[j]
                    l,u,f,k = hg.fit_strata(M0,M1,m0,m1,x0,x1,self.ws,8*rep+2*mode,self.cap,mode)
                nodes[j] = k
            elif j==1:
                l,u,f = self.srs[x]
            elif j==2:
                l,u = self.mci[x]; f = 0
            elif j==3:
                l,u,f = bet.bet_fit(M,s,y,self.info)
            elif j==4:
                l,u,f = bet.bet_fit(M,ft,y,self.bininfo)
                if not M1:
                    f |= hg.CONSTANT
            elif j in (7,8):
                l,u,theta,f = wald.wald(M,s,y,*self.stats0,1 if j==7 else 2)
                values[j,2]=theta
            elif j==9:
                l,u,theta,f = wald.wald(M,bf,y,*self.statsb,2)
                values[j,2]=theta
            elif j in (10,11):
                if M1:
                    l,u,theta,f = wald.strat(M0,M1,s,y,b,*self.stats2,0 if j==10 else 2)
                else:
                    l,u,theta,f = wald.wald(M,s,y,*self.stats0,0 if j==10 else 2)
                    f |= hg.CONSTANT
                values[j,2]=theta
            times[j]=time.perf_counter_ns()-t0
            values[j,:2] = l,u
            scales[j] = f
        return values,scales,nodes,times,(m0,m1,x0,x1)


def shard_path(out,cell,start,stop):
    return out/cell/f'{start:06d}-{stop:06d}.npz'


def validate_shard(path,cell,start,stop,fp,M,n):
    x = np.load(path,allow_pickle=False)
    keys = {'fingerprint','cell','rep','idx','bin_counts','fit','flags','nodes','ns','cover','below','above','truth','setup_ns','warm_ns'}
    try:
        N,J = stop-start,len(METHODS)
        assert set(x.files)==keys
        assert x['fingerprint'].item()==fp and x['cell'].item()==cell
        assert np.array_equal(x['rep'],np.arange(start,stop))
        ids = x['idx']
        assert ids.shape==(N,n) and (ids>=0).all() and (ids<M).all()
        assert (np.diff(np.sort(ids,axis=1),axis=1)>0).all()
        b = x['bin_counts']
        assert b.shape==(N,4) and (b>=0).all() and (b[:,:2].sum(axis=1)==n).all() and (b[:,2:]<=b[:,:2]).all()
        fit=x['fit']
        l,u = fit[:,:,0],fit[:,:,1]
        K = int(x['truth'])
        a = b[:,2:].sum(axis=1)[:,None]
        assert fit.shape==(N,J,3) and np.isfinite(fit[:,:,:2]).all() and ((a<=l)&(l<=u)&(u<=M-n+a)).all()
        assert np.equal(fit[:,:7,:2],np.rint(fit[:,:7,:2])).all()
        assert (np.isnan(fit[:,:7,2])).all() and not np.isinf(fit[:,:,2]).any()
        for key in ('flags','nodes','ns','cover','below','above'):
            assert x[key].shape==(N,J) and (x[key]>=0).all()
        assert np.array_equal(x['below'],u<K) and np.array_equal(x['above'],l>K)
        assert np.array_equal(x['cover'], (l<=K)&(K<=u))
    except Exception:
        x.close()
        raise
    return x


def worker(cell,cfg,out,data,table_dir):
    s,y,_ = get_raw(cell,data)
    spec = CELLS[cell]
    M,n,N = len(s),spec['n'],cfg['counts'][cell]
    (out/cell).mkdir(parents=True,exist_ok=True)
    start_setup=time.perf_counter_ns()
    with np.load(table_dir/f'{M}-{n}.npz',allow_pickle=False) as tab:
        panel = Panel(s,n,spec['partition'],tab,cfg['cap'])
    setup_ns=time.perf_counter_ns()-start_setup
    # Deterministic warm-up without reading even a development or confirmatory gold label.
    start_warm=time.perf_counter_ns()
    panel.work(np.arange(n),np.zeros(n),-1)
    warm_ns=time.perf_counter_ns()-start_warm
    start_cpu=time.process_time()
    for start in range(0,N,cfg['shard']):
        stop = min(start+cfg['shard'],N)
        path = shard_path(out,cell,start,stop)
        if path.exists():
            with validate_shard(path,cell,start,stop,cfg['fingerprint'],M,n):
                continue
        ids = np.array([mask(M,n,cfg['namespace'],cell,i) for i in range(start,stop)])
        output = [panel.work(idx,y[idx],i) for i,idx in zip(range(start,stop),ids)]
        fits,flags,nodes,ns,counts = (np.stack(j) for j in zip(*output))
        # This is the scoring boundary. No outcome from the complement reached Panel.
        truth = int(y.sum())
        below,above = fits[:,:,1]<truth, fits[:,:,0]>truth
        tmp = path.with_suffix(f'.tmp-{os.getpid()}.npz')
        np.savez_compressed(tmp,fingerprint=cfg['fingerprint'],cell=cell,rep=np.arange(start,stop),idx=ids,
                            bin_counts=counts,fit=fits,flags=flags,nodes=nodes,ns=ns,truth=truth,below=below,above=above,
                            cover=~(below|above),setup_ns=setup_ns,warm_ns=warm_ns)
        with validate_shard(tmp,cell,start,stop,cfg['fingerprint'],M,n):
            pass
        # Single-writer allocation per cell; no blind overwrites on a competing retry.
        try:
            os.link(tmp,path)
        finally:
            tmp.unlink()
    print(f'{cell}: {N} complete paired draws; measured worker CPU {time.process_time()-start_cpu:.3f}s',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--data-dir',type=Path,required=True); p.add_argument('--table-dir',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True); p.add_argument('--cells',nargs='*',default=list(CELLS))
    p.add_argument('--config',type=Path); p.add_argument('--jobs',type=int,default=1)
    a=p.parse_args(); cfg=load_config(a.config,a.table_dir,a.data_dir)
    assert 1<=a.jobs<=4 and len(set(a.cells))==len(a.cells)
    if a.jobs==1:
        for c in a.cells:
            worker(c,cfg,a.out,a.data_dir,a.table_dir)
    else:
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(max_workers=a.jobs) as pool:
            tasks=[pool.submit(worker,c,cfg,a.out,a.data_dir,a.table_dir) for c in a.cells]
            for t in tasks:
                t.result()
