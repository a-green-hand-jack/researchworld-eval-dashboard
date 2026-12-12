"""Merge independently exported cells without changing case units or ordering."""
import pandas as pd
cells=['german_rf','german_gb','acs_rf','acs_gb','acs_mlp']
for stem in ('requests','diagnostics','policies'):
 frames=[pd.read_csv(f'artifacts/exports/{stem}_{cell}.csv.gz') for cell in cells]
 pd.concat(frames,ignore_index=True).to_csv(f'artifacts/exports/{stem}.csv.gz',index=False,compression='gzip')
 print(stem,flush=True)
