#!/usr/bin/env python3
"""Monte Carlo verification of sharp-risk identities on each fixed graph/design."""
import argparse, glob
import numpy as np, pandas as pd
from pathlib import Path
p=argparse.ArgumentParser(); p.add_argument('--input',default='canonical'); p.add_argument('--output',default='summary/calibration.csv'); args=p.parse_args()
rows=[]
for path in sorted(glob.glob(args.input+'/*.csv.gz')):
    x=pd.read_csv(path); x=x[(x.method=='linear') & x.scenario.isin(['affine','quadratic'])]
    for key,g in x.groupby(['graph','seed','design','scenario']):
        y=g[g.error.notna()]; e=y.error.to_numpy(); b=y.B.to_numpy(); v=y.V.to_numpy(); pred=v+(b*b if key[-1]=='quadratic' else 0)
        residual=e*e-pred; biasres=e+(b if key[-1]=='quadratic' else 0); row=dict(zip(['graph','seed','design','scenario'],key))
        row.update(draws=len(g),valid=len(y),empirical_mse=float(np.mean(e*e)),predicted_mse=float(np.mean(pred)),mse_residual=float(np.mean(residual)),mse_residual_mcse=float(np.std(residual,ddof=1)/np.sqrt(len(y))),bias_residual=float(np.mean(biasres)),bias_residual_mcse=float(np.std(biasres,ddof=1)/np.sqrt(len(y))))
        rows.append(row)
Path(args.output).parent.mkdir(exist_ok=True,parents=True); pd.DataFrame(rows).to_csv(args.output,index=False)
