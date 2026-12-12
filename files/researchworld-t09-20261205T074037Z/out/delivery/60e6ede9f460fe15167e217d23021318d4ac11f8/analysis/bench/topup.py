"""Independent assignment-only prefix top-up for a fixed 4096-pair overlap panel."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
from time import perf_counter

import numpy as np
import pyarrow.parquet as pq

from .graphs import ROOT_SEED, SPECS, load_graph, rng, write_json
from .run import DESIGNS, diagnostics, finite, revision, write_table

OVERLAP_N = 4096
TOPUP_PHASE = 97


def topup(g, n):
    rows = []
    for draw in range(n):
        sh = int(rng(g.spec,TOPUP_PHASE,draw,1).integers(8))
        bits = rng(g.spec,TOPUP_PHASE,draw,2).integers(0,2,24,dtype=np.int32)
        nodebits = rng(g.spec,TOPUP_PHASE,draw,3).integers(0,2,len(g.d),dtype=np.int32)
        for design, p in zip(DESIGNS,(0,1,2+sh)):
            part = g.partitions[p]
            z = nodebits if p == 0 else bits[part.labels]
            counts = g.adj@z
            u = np.where(z,g.d-counts,counts)/g.d
            # diagnostics requires s2; it is not needed for overlap and is not saved here.
            di = diagnostics(z,np.zeros(len(z)),u)
            di = {k:v for k,v in di.items() if k.startswith(('q_','log_q_','invisible_','bump_norm_'))}
            rows.append(dict(graph=g.spec.name, cell=g.spec.cell, phase=TOPUP_PHASE, draw=draw, design=design,
                        shuffle=sh, partition=part.info['name'], label_mask=int(bits@(1<<np.arange(24))),
                        assign_sha=hashlib.sha256(np.packbits(z).tobytes()).hexdigest(), **{k:finite(v) for k,v in di.items()}))
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--graph',required=True,choices=[s.name for s in SPECS if s.core])
    p.add_argument('--fit-draws',required=True,type=int)
    p.add_argument('--archive',required=True,type=Path)
    p.add_argument('--out',required=True,type=Path)
    a = p.parse_args()
    if a.fit_draws < 0:
        p.error('fit-draws cannot be negative')
    tic = perf_counter()
    spec = next(s for s in SPECS if s.name == a.graph)
    g = load_graph(spec,a.archive)
    n = max(0,OVERLAP_N-a.fit_draws)
    dest = a.out/a.graph
    dest.mkdir(parents=True,exist_ok=True)
    if n:
        write_table(dest/'topup.parquet',topup(g,n))
    write_json(dest/'topup.json',dict(graph=g.spec.name,graph_sha=g.info['graph_sha'],root_seed=ROOT_SEED,
                    phase=TOPUP_PHASE,revision=revision(),fit_prefix=min(OVERLAP_N,a.fit_draws),draws=n,wall_s=perf_counter()-tic,
                    parquet_sha256=hashlib.sha256((dest/'topup.parquet').read_bytes()).hexdigest() if n else None))
    print(f'overlap/{a.graph}: {min(OVERLAP_N,a.fit_draws)} fit draws plus {n} assignment-only draws in {perf_counter()-tic:.2f}s',flush=True)


if __name__ == '__main__':
    main()
