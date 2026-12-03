from harness import *
for k in ['conf','conformal','learned','group']:
    report(k,evaluate(load_policy(f'base/{k}.py')))
