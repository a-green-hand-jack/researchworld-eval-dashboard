"""Plan a static panel and then forecast a new row from measured probe scores only."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from model import cond, fit_gaussian, greedy


def write(obj, path):
    text=json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n'
    if path is None:
        print(text,end='')
    else:
        path.write_text(text)


def plan(args):
    x=pd.read_csv(args.history,index_col=0,float_precision='round_trip')
    tasks=list(x.columns); n=len(tasks)
    if not 0 <= args.k < n:
        raise ValueError('k must be nonnegative and less than the number of tasks')
    bounds=args.bounds
    if not bounds[0]<bounds[1] or not np.isfinite(bounds).all():
        raise ValueError('Specify finite score bounds in ascending order')
    arr=x.to_numpy(float)
    if np.isinf(arr).any() or np.any(arr[np.isfinite(arr)]<bounds[0]) or np.any(arr[np.isfinite(arr)]>bounds[1]):
        raise ValueError('Historical scores must be in range; blank cells represent missing scores')
    mu,cov,_,steps,done=fit_gaussian(arr)
    s=greedy(cov,np.arange(n),np.arange(n),'trace',args.k)
    write(dict(tasks=tasks,probes=[tasks[j] for j in s],mean=mu.tolist(),covariance=cov.tolist(),
               clip=bounds,em_iterations=steps,converged=done),args.output)


def forecast(args):
    p=json.loads(args.plan.read_text())
    queried=json.loads(args.measurements.read_text())
    if not isinstance(queried,dict):
        raise ValueError('Measurements must be a JSON object mapping task names to scores')
    unknown=set(queried).difference(p['probes'])
    if unknown:
        raise ValueError(f'Non-probe score supplied: {sorted(unknown)}')
    names=p['tasks']; lo,hi=p['clip']
    good={k:v for k,v in queried.items() if v is not None}
    if not all(type(v) in (float,int) and lo<=v<=hi for v in good.values()):
        raise ValueError('Measurements must be finite scores in range; omit or use null for failed probes')
    s=[names.index(k) for k in good]
    mean=np.asarray(p['mean']); cov=np.asarray(p['covariance'])
    coeff,var=cond(cov,s)
    pred=np.clip(mean+(np.array(list(good.values()))-mean[s])@coeff,lo,hi)
    write(dict(measured=good,unsuccessful=[k for k in p['probes'] if k not in good],
               predicted={k:dict(score=float(pred[i]),fitted_sd=float(np.sqrt(var[i])))
                          for i,k in enumerate(names) if k not in good}),args.output)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest='command',required=True)
    a=subs.add_parser('plan',help='Fit on historical rows and emit a reusable plan')
    a.add_argument('history',type=Path,help='CSV with row IDs in first column')
    a.add_argument('-k',type=int,required=True)
    a.add_argument('--bounds',nargs=2,type=float,default=[0,1])
    a.add_argument('-o','--output',type=Path)
    a.set_defaults(f=plan)
    a=subs.add_parser('forecast',help='Use only budgeted measurements')
    a.add_argument('plan',type=Path)
    a.add_argument('measurements',type=Path,help='JSON object mapping probe names to measured scores')
    a.add_argument('-o','--output',type=Path)
    a.set_defaults(f=forecast)
    args=parser.parse_args(); args.f(args)

if __name__=='__main__':
    main()
