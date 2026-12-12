"""Regenerate the original ACS MLP *training scale* at native fit arithmetic.

The released explanation game already uses float64 forward values. The statistical
scale was frozen when the fit artifact was written, before the float64 scorer was
installed to make the explanation evaluator batch-shape robust. Reproduce the
locked scale explicitly rather than hiding a later 0.3-micro-unit discrepancy.
"""
import argparse
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from .protocol import Study, read_json, write_json


def as_fit_mlp_scale(work):
    s=Study(work,'acs','mlp')
    x=s.rows(s.cohort('fit')); score=s.score
    assert score.model.coefs_[0].dtype==np.float32, 'Expected native fitted float32 ACS MLP coefficients'
    chunks=[]
    for raw in np.array_split(x,max(1,len(x)//4096)):
        h=score.encoder.expand(raw)
        for w,b in zip(score.model.coefs_[:-1],score.model.intercepts_[:-1]):
            h=h@w+b
            np.maximum(h,0,out=h)
        chunks.append((h@score.model.coefs_[-1]+score.model.intercepts_[-1]).reshape(-1).astype(np.float64))
    raw=np.concatenate(chunks)
    iqr=float(np.diff(np.quantile(raw,[.25,.75]))[0]); sd=float(np.std(raw))
    path=work/'acs_fits.json'; fits=read_json(path)
    fits['mlp'].update(training_score_iqr=iqr,training_score_sd=sd,analysis_scale=iqr if iqr>0 else (sd if sd>0 else 1.0))
    write_json(path,fits)
    print('ACS MLP fitted float32 training IQR:',iqr)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,default=Path('work'))
    args=p.parse_args()
    with threadpool_limits(limits=1): as_fit_mlp_scale(args.work)

if __name__=='__main__': main()
