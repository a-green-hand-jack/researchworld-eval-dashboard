"""Match the one-direction false-under-call error ceiling on the original anchor data."""
import argparse
import json
from pathlib import Path

import numpy as np

from common import audit_row, read_csv, write_csv
from count_lp import planning_certificate, solver


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('run',type=Path)
    a = p.parse_args()
    z = []
    for path in sorted(a.run.glob('joint-strong-*.csv.gz')):
        for rec in read_csv(path):
            if (rec['m'],rec['n'])!=('20','32000'):
                continue
            y = np.array(json.loads(rec['first']))+np.array(json.loads(rec['second']))
            lo,hi,fail,info = solver(20,400).solve(y, .025)
            z.append(dict(seed=int(rec['seed']),case='strong',world=-1,m=20,n=32000,budget=640000,
                          latent=.85,method='count_lp_eta025',**audit_row(lo,hi,fail),**info))
    write_csv(a.run/'sensitivity-anchor.csv.gz',z)
    cert = {str(e):{'upper_fraction':str(u),'upper_decimal':float(u)} for e in (.05,.025)
            for u in (planning_certificate(e),)}
    (a.run/'population_certificates.json').write_text(json.dumps(cert,indent=2)+'\n')
    print(f'Completed .025 DKW sensitivity on {len(z)} paired input records',flush=True)


if __name__ == '__main__':
    main()
