import sys
from harness import *
from concurrent.futures import ProcessPoolExecutor
# compute in separate processes writing own caches to avoid races
def job(a):
    ds,s=a
    import harness
    harness.CACHE=f'/workspace/scratch/c_{ds}_{s}.pkl'
    return harness.get(ds,s) is not None
if __name__=='__main__':
    jobs=[(ds,s) for s in range(100,110) for ds in ['adult','compas','law_school']]
    with ProcessPoolExecutor(6) as ex: print(list(ex.map(job,jobs)))
