"""Collate primary and post-hoc seed outcomes, retaining paired-family CI per replay."""
import json,pandas as pd
from pathlib import Path
out=Path('outputs/mteb'); rows=[]
for seed in [20261204,20261205,20261206,20261207]:
 p=out/'primary.json' if seed==20261204 else out/f'seed_{seed}'/'primary.json'; d=json.loads(p.read_text()); rows.append({'seed':seed,'posthoc':seed!=20261204,'groups':d['n_groups'],'h1':d['h1_interaction'],'h1_lower':d['h1_ci'][0],'h1_upper':d['h1_ci'][1],'h2_abs_tail':d['h2_absolute_tail_difference'],'h2_lower':d['h2_absolute_tail_ci'][0],'h2_upper':d['h2_absolute_tail_ci'][1]})
pd.DataFrame(rows).to_csv(out/'seed_sensitivity_summary.csv',index=False)
