"""Pinned BLW author R tables and finite-frame certificates for the shipped rule."""
import argparse
import csv
from math import comb
from pathlib import Path
import subprocess
import time
import numpy as np
from numba import njit
from .data import CELLS, R_HASH, get_raw, verify
from .hg import ERR, marginal_interval, weights

R_COMMAND = '''
args <- commandArgs(TRUE)
source(args[1])
for (i in seq(3, length(args), by=2)) {
  M <- as.integer(args[i]); n <- as.integer(args[i+1]);
  out <- file.path(args[2], paste0(M, '-', n, '-native.csv'));
  a <- t(CI_interval(M, n, .05));
  write.table(a, out, sep=',', row.names=FALSE, col.names=FALSE)
}
cat(R.version.string, '\\n')
'''


@njit(cache=True)
def all_coverage(M,n,table):
    """One direct coverage sum per possible true K; no evaluation-frame truth used."""
    answer = np.empty(M+1)
    w,s = np.empty(n+1),np.empty(n+2)
    for K in range(M+1):
        a,b = weights(M,K,n,w,s)
        acc = 0.
        for x in range(a,b+1):
            if table[x,0] <= K <= table[x,1]:
                acc += w[x]
        answer[K] = acc / s[a]
    return answer


def exact_coverage(M,n,table,K):
    numerator = sum(comb(K,x)*comb(M-K,n-x) for x in range(max(0,n+K-M),min(K,n)+1)
                    if table[x,0] <= K <= table[x,1])
    return numerator,comb(M,n)


def certify(M,n,table):
    if table.shape != (n+1,2) or np.any(table[:,0]>table[:,1]) or not np.all((0<=table)&(table<=M)):
        raise ValueError('invalid hyperMCI count support')
    if not np.array_equal(table[:,0],M-table[::-1,1]):
        raise ValueError('hyperMCI table is not symmetric')
    clipped = np.column_stack((np.maximum(table[:,0],np.arange(n+1)),
                               np.minimum(table[:,1],M-n+np.arange(n+1))))
    if np.any(clipped[:,0]>clipped[:,1]):
        raise ValueError('empty hyperMCI interval after common feasibility clipping')
    cov = all_coverage(M,n,clipped)
    flagged = np.flatnonzero(cov < .95 + ERR*2)
    below = []
    for K in flagged:
        a,b = exact_coverage(M,n,clipped,int(K))
        if 20*a < 19*b:
            below.append(int(K))
    return clipped,cov,dict(M=M,n=n,replicated_native_table=True,verified_totals=M+1,
                            pass_cert=not below,below_95=below,exact_rechecks=len(flagged),
                            min_cov=float(cov.min()),argmin_K=int(cov.argmin()),
                            certified_min_bound=(.95 if len(flagged) and not below else float(cov.min())-ERR))


def setup(data_dir,out,rscript):
    out.mkdir(parents=True,exist_ok=True)
    sizes = sorted({(len(get_raw(c,data_dir)[0]),spec['n']) for c,spec in CELLS.items()})
    verify(data_dir/'hyperMCI.R',R_HASH)
    entry = out/'native_setup.R'
    entry.write_text(R_COMMAND)
    summaries = []
    # Warm Python kernels without charging compilation to certification timings.
    marginal_interval(10,3,1,.025)
    all_coverage(4,2,np.array([[0,3],[0,4],[1,4]],dtype=np.int64))
    for M,n in sizes:
        p0 = time.monotonic()
        cmd = [rscript,'--vanilla',str(entry),str(data_dir/'hyperMCI.R'),str(out),str(M),str(n)]
        r = subprocess.run(cmd,check=True,capture_output=True,text=True)
        native_s = time.monotonic()-p0
        target = out/f'{M}-{n}-native.csv'
        tab = np.loadtxt(target,delimiter=',',dtype=np.int64)
        p0 = time.monotonic()
        clipped,cov,info = certify(M,n,tab)
        cert_s = time.monotonic()-p0
        info.update(native_wall_s=native_s,cert_wall_s=cert_s,R_version=r.stdout.strip(),
                    table_sha256=__import__('hashlib').sha256(target.read_bytes()).hexdigest())
        summaries.append(info)
        srs = np.array([marginal_interval(M,n,x,.025) for x in range(n+1)],dtype=np.int64)
        np.savez_compressed(out/f'{M}-{n}.npz',native=tab,hypermci=clipped,srs=srs,coverage=cov)
    # Write the audit even if a native size pair fails. Freeze only after resolving it.
    with (out/'hypermci_setup.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=summaries[0].keys()); writer.writeheader(); writer.writerows(summaries)
    if not all(r['pass_cert'] for r in summaries):
        raise ValueError('native table violates all-total coverage gate; inspect setup CSV')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--data-dir',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--rscript',default='Rscript')
    a=p.parse_args(); setup(a.data_dir,a.out,a.rscript)
