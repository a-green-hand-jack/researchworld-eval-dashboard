"""Score-blind grouping, matched row splits, task rotations."""
import numpy as np

SEEDS=(1701,1702,1703)
RANDOM_PANELS=32
MTEB_CONTROL=(0,1,2,3,4,6,8)
MTEB_BUDGET=(0,1,2,4,6,8,12,16)
OLL_CONTROL=(0,1,2,3,4)
OLL_BUDGET=(0,1,2,3,4,5)


def make_folds(group,nfold,seed):
    """Whole components packed by decreasing row count. Row folds match sizes exactly."""
    rng=np.random.default_rng(seed)
    group=np.asarray(group)
    gs,idx,counts=np.unique(group,return_inverse=True,return_counts=True)
    # Seed both order for equal-sized groups and fold tie-breaks, preserving reproducibility.
    perm=rng.permutation(len(gs))
    sizes=np.zeros(nfold,dtype=int)
    buckets=np.empty(len(gs),dtype=int)
    for i in perm[np.argsort(-counts[perm],kind='stable')]:
        pick=rng.choice(np.flatnonzero(sizes==sizes.min()))
        buckets[i]=pick
        sizes[pick]+=counts[i]
    assert sizes.min()>0
    assert sizes.sum()==len(group)
    rowfold=np.empty(len(group),dtype=int)
    rowfold[rng.permutation(len(group))]=np.repeat(np.arange(nfold),sizes)
    blocked,row=buckets[idx],rowfold
    assert np.array_equal(np.bincount(blocked),np.bincount(row))
    return {'blocked':blocked,'row':row}


def matched_train(fold, i, seed):
    """All paired cases use the same history size (smallest fold history)."""
    eligible=np.flatnonzero(fold!=i)
    n=len(fold)-np.bincount(fold).max()
    rng=np.random.default_rng(np.random.SeedSequence([99003,seed,i]))
    return np.sort(rng.choice(eligible,n,replace=False)) if len(eligible)>n else eligible


def task_rotations(tasks,kinds,label):
    n=len(tasks)
    if label=='oll':
        return [(np.setdiff1d(np.arange(n),[j]),np.array([j])) for j in range(n)]
    # Related source corpora/paired protocols stay on the same side to avoid cheap near-duplicate probes.
    blocks=[('ArXivHierarchicalClusteringP2P','ArXivHierarchicalClusteringS2S'),
            ('StackExchangeClustering.v2','StackExchangeClusteringP2P.v2'),
            ('MedrxivClusteringP2P.v2','MedrxivClusteringS2S.v2'),
            ('MassiveIntentClassification','MassiveScenarioClassification'),
            ('CQADupstackGamingRetrieval','CQADupstackUnixRetrieval'),
            ('STS12','STS13','STS14','STS15','STSBenchmark')]
    idx={t:i for i,t in enumerate(tasks)}
    used=set(sum((list(b) for b in blocks),[]))
    blocks.extend([(t,) for t in tasks if t not in used])
    blocks=[tuple(idx[t] for t in b if t in idx) for b in blocks]
    blocks=[b for b in blocks if b]
    types=np.array([kinds[t] for t in tasks])
    rng=np.random.default_rng(80127)
    order=rng.permutation(len(blocks))
    buckets=[[] for i in range(3)]
    for i in sorted(order,key=lambda i:-len(blocks[i])):
        b=blocks[i]
        typ=types[b[0]]
        assert np.all(types[list(b)]==typ)
        scores=[(sum(types[j]==typ for j in bucket),len(bucket), rng.random()) for bucket in buckets]
        buckets[min(range(3),key=lambda i:scores[i])].extend(b)
    assert sorted(sum(buckets,[]))==list(range(n))
    return [(np.setdiff1d(np.arange(n),b), np.array(sorted(b))) for b in buckets]
