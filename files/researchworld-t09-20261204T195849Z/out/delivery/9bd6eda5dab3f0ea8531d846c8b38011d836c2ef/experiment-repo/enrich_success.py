#!/usr/bin/env python3
"""Add boundary-aware paired-success diagnostics to the own-design summaries."""
import argparse, glob
from pathlib import Path
import numpy as np, pandas as pd
from scipy.stats import beta
p=argparse.ArgumentParser(); p.add_argument('--input',default='canonical'); p.add_argument('--large',default=None); p.add_argument('--file',default='summary/own_design.csv'); a=p.parse_args()
files=sorted(glob.glob(a.input+'/*.csv.gz'))
if a.large:
    extra=sorted(glob.glob(a.large+'/*.csv.gz')); names={Path(f).name for f in extra}; files=[f for f in files if Path(f).name not in names]+extra
rows=[]; z=1.959963984540054
for file in files:
    df=pd.read_csv(file); df=df[df.method=='linear']
    for key,g in df.groupby(['graph','seed','scenario']):
        x=g[g.design=='aligned'].set_index('rep').join(g[g.design=='shuffled'].set_index('rep'),lsuffix='_a',rsuffix='_b',how='inner')
        sa=x.error_a.notna().to_numpy(); sb=x.error_b.notna().to_numpy(); n=len(x); disc=int(np.sum(sa!=sb)); r=disc/n
        den=1+z*z/n; c=(r+z*z/(2*n))/den; h=z*np.sqrt(r*(1-r)/n+z*z/(4*n*n))/den
        exact_hi=1.0 if disc==n else float(beta.ppf(.975,disc+1,n-disc))
        row=dict(zip(['graph','seed','scenario'],key)); row.update(discordant_success=disc,discordance_rate=r,discordance_lo=max(0,c-h),discordance_hi=min(1,c+h),discordance_exact_hi=exact_hi,success_bootstrap_degenerate=int(np.all((sa.astype(int)-sb.astype(int))==(int(sa[0])-int(sb[0])))))
        rows.append(row)
x=pd.read_csv(a.file); x=x.drop(columns=[c for c in ['discordant_success','discordance_rate','discordance_lo','discordance_hi','discordance_exact_hi','success_bootstrap_degenerate','success_interval_method'] if c in x]); x=x.merge(pd.DataFrame(rows),on=['graph','seed','scenario'],validate='one_to_one')
# A percentile bootstrap at a boundary is degenerate; |difference| <= discordance probability.
mask=x.success_bootstrap_degenerate.astype(bool)
x.loc[mask,'delta_success_lo']=-x.loc[mask,'discordance_exact_hi']; x.loc[mask,'delta_success_hi']=x.loc[mask,'discordance_exact_hi']
x['success_interval_method']=np.where(mask,'exact_discordance_outer','paired_percentile_bootstrap')
x.to_csv(a.file,index=False)
