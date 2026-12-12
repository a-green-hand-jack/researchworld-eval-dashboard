"""Export independent planned draw keys and realized Bernoulli records for the rate-ledger checker."""
import argparse
import csv
import json
from pathlib import Path

from run import PLAN,initial_grid,read_rows
from boards import load,PRIMARY,digest
from simulate import stream_key


def make(results,data,out):
    panels, _ = load(data,development=False)
    n = PLAN['draws']
    specs = ([(b,1.) for b in PRIMARY] +
             [(b,float(r)) for r in PLAN['ridge_sensitivity'] for b in PRIMARY] +
             [(b,1.) for b in PLAN['sensitivity_boards']])
    plan = json.loads((results/'planned.json').read_bytes())
    revision = digest(plan['experiment'])
    min_blocks, expected, observed = {},[],[]
    for b,r in specs:
        path = results/'configs'/f'{b}_r{r:g}'/'uniform.jsonl.gz'
        # Conditions and keys come from declared panel sizes and seeds, never from the ledger.
        N = len(panels[b].rows)
        for m in (initial_grid(N) if b in PRIMARY and r==1. else (N//100,)):
            if not m:
                continue
            cell = f'{b}|{r:g}|{m}'
            min_blocks[cell] = n
            expected.extend(dict(cell=cell,replicate=str(k),block=str(k),seed=stream_key(PLAN['root_seed'],'uniform',b,m,k))
                            for k in range(n))
        for rec in read_rows(path):
            d = int(rec['status']=='overtake')
            upper = d+int(rec['status']=='unknown')
            observed.append(dict(cell=f'{b}|{r:g}|{rec["cap"]}',replicate=str(rec['draw']),block=str(rec['draw']),
                                 seed=rec['seed'],revision=revision,status='ok',numerator=d,denominator=1,value=d,na_reason='',
                                 upper_indicator=upper,trial_status=rec['status'],edit_hash=rec['edit_hash']))
    out.mkdir(parents=True,exist_ok=True)
    (out/'rate_plan.json').write_text(json.dumps(dict(revision=revision,min_blocks=min_blocks,rows=expected)))
    with (out/'rates.csv').open('w',newline='') as f:
        w = csv.DictWriter(f,fieldnames=list(observed[0]))
        w.writeheader()
        w.writerows(observed)
    print(f'planned and exported {len(expected)} keys; {len(min_blocks)} conditional cells; revision {revision}')


if __name__=='__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('results',type=Path)
    ap.add_argument('--data',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True)
    args = ap.parse_args()
    make(args.results,args.data,args.out)
