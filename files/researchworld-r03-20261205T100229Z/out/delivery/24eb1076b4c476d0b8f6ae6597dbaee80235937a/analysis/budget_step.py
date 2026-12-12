"""Exploratory paired value of the third MTEB pooled probe; no fits."""
import argparse
from pathlib import Path

import pandas as pd

from run import load_inputs
from summary import read_fit, summarize_pair


def third_probe(case_dir, canonical, out):
    x, m, tasks = load_inputs(canonical,'mteb')
    groups = pd.factorize(m.group_link,sort=True)[0]
    rows, *_ = read_fit(case_dir,x.to_numpy(),tasks,groups)
    base = rows.query('dataset == "mteb" & mode == "audit" & setting == "main" & repeat == 0 '
                      '& policy == "pooled" & scorer == "conditional"')
    d = summarize_pair(base.query('k == 3'),base.query('k == 2'),
                       dict(dataset='mteb',mode='audit',setting='main',repeat=0,
                            lhs='pooled/conditional@3',rhs='pooled/conditional@2',
                            contrast_kind='exploratory_budget_step'))
    if not d or d['n_paired_rows'] != 89 or d['n_paired_cells'] != 6033:
        raise ValueError('not the requested sealed MTEB main audit')
    pd.DataFrame([d]).drop(columns=['margin_pp','decision']).to_csv(out,index=False,float_format='%.10g')
    print(pd.DataFrame([d]).to_string(index=False),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--main-cases',type=Path,required=True)
    p.add_argument('--canonical',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    third_probe(args.main_cases,args.canonical,args.out)
