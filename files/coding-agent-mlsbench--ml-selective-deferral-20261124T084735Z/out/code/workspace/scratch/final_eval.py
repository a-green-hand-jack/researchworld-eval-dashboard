from harness import *
seeds=tuple(range(100,110))
for k in ['conf','conformal','learned','group']:
    report(k,evaluate(load_policy(f'base/{k}.py'),seeds=seeds))
r=evaluate(load_policy('/workspace/scikit-learn/custom_selective.py'),seeds=seeds); report('MINE',r)
report('MINE(tune)',evaluate(load_policy('/workspace/scikit-learn/custom_selective.py')))
