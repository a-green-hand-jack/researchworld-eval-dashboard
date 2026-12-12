"""Regenerate one matched draw and compare optionally to a persisted attempt file."""
from argparse import ArgumentParser
import json
import math
from pathlib import Path

# run sets conservative thread defaults before numerical imports.
from run import build_table
import pyarrow.parquet as pq

from acquire import pool
from controlled import controlled
from design import BATCH, MAIN_SEED, PILOT_SEED, draw, grid, references
from methods import practical


def compare(expected, computed):
    if set(expected) != set(computed):
        raise ValueError('Schema differs')
    for k, a in expected.items():
        b = computed[k]
        ok = math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-13) if isinstance(a,float) and isinstance(b,float) else a==b
        if not ok:
            raise ValueError(f'Replay mismatch on {k}: {a} vs {b}')


def main():
    ap = ArgumentParser(description=__doc__)
    ap.add_argument('--cell',required=True)
    ap.add_argument('--rep',type=int,required=True)
    ap.add_argument('--data',type=Path,required=True)
    ap.add_argument('--phase',choices=('pilot','main'),default='main')
    ap.add_argument('--check',type=Path)
    a = ap.parse_args()
    cell = next((c for c in grid() if c.id==a.cell),None)
    if cell is None or not 0<=a.rep<cell.repeats:
        raise ValueError('Unrecognized cell or out-of-range replicate ID')
    start = a.rep//BATCH*BATCH
    size = min(BATCH,cell.repeats-start)
    seed = MAIN_SEED if a.phase=='main' else PILOT_SEED
    p = pool(cell.law,a.data) if cell.lane=='real' else None
    truth = references(cell,a.data,p)['truth']
    x = draw(cell,start,size,seed,p)
    fits = controlled(cell,*x) if cell.lane=='controlled' else practical(*x)
    rows = [r for r in build_table(cell,a.phase,start,size,fits,truth).to_pylist() if r['rep']==a.rep]
    if a.check:
        expected = pq.read_table(a.check,filters=[('rep','=',a.rep)]).to_pylist()
        by_method = {r['method']:r for r in expected}
        if set(by_method)!={r['method'] for r in rows} or len(expected)!=len(rows):
            raise ValueError('Missing, unexpected or duplicated methods in check file')
        for r in rows:
            compare(by_method[r['method']],r)
    for r in rows:
        print(json.dumps(r,sort_keys=True,allow_nan=False))


if __name__=='__main__':
    main()
