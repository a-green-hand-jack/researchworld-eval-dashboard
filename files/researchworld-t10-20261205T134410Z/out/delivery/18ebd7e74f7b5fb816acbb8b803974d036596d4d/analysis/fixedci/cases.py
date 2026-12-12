"""Locked frame/grid enumeration and provenance. PCG64 streams are explicit."""
import csv
from dataclasses import dataclass
from hashlib import file_digest, sha256
from io import TextIOWrapper
from pathlib import Path
import zipfile

import numpy as np

from .exact import feasible

LOADER_PIN='ppi-python v0.2.3 (6b8475b53f0303e4abc4d1eb0b94aa8052f9b940)'
ARCHIVES={
 'galaxies':'1pDLQesPhbH5fSZW1m4aWC-wnJWnp1rGV',
 'forest':'1Vqi1wSmVnWh_2lLQuDwrhkGcipvoWBc0',
 'census_healthcare':'1RjWsnq-gMngRFRj22DvezcdCVl2MxAIX',
}
PINNED_HASHES={'galaxies':'7be1d40a049f524fc51e150281541359a47c5eca80343dfac5b1c457fd7eae99'}


def rng(*seed):
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(seed)))


def sha(path):
    with open(path,'rb') as f:
        return file_digest(f,'sha256').hexdigest()


def read_archive(path, name):
    digest=sha(path)
    if name in PINNED_HASHES and digest!=PINNED_HASHES[name]:
        raise ValueError('archive hash differs from research pin')
    with np.load(path,allow_pickle=False) as a:
        Y, f = a['Y'], a['Yhat']
        if Y.ndim!=1 or f.shape!=Y.shape or len(Y)<192:
            raise ValueError('misaligned or insufficient 1D frame')
        if not np.all((Y==0)|(Y==1)) or not np.all((0<=f)&(f<=1)):
            raise ValueError('requires strictly binary labels and bounded finite scores')
        return Y.astype(np.uint8),f.astype(np.float64),digest


def read_wine(path):
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    with zipfile.ZipFile(path) as z, z.open('winequality-red.csv') as f:
        reader=csv.reader(TextIOWrapper(f),delimiter=';')
        next(reader)
        v=np.array([list(map(float,row)) for row in reader])
    Y=(v[:,-1]>=7).astype(np.uint8)
    p=rng(49070).permutation(len(Y)); k=int(.4*len(Y))
    ii,jj=p[:k],np.sort(p[k:])
    fit=make_pipeline(StandardScaler(),LogisticRegression(C=1.,solver='lbfgs',tol=1e-4,max_iter=100,random_state=49070))
    fit.fit(v[ii,:-1],Y[ii])
    return Y[jj], fit.predict_proba(v[jj,:-1])[:,1], jj, sha(path)


def proportional(N0,N1,n):
    N=N0+N1
    a=feasible(N0,N1,n)
    return min(max((2*n*N1+N)//(2*N),a.start),a.stop-1)


@dataclass
class Frame:
    name: str
    family: str
    n: int
    Y: np.ndarray
    score: np.ndarray
    cond: tuple
    ids: np.ndarray

    @property
    def N(self):
        return len(self.Y)

    @property
    def N1(self):
        return int(np.sum(self.score>=.5))

    @property
    def N0(self):
        return self.N-self.N1

    @property
    def K(self):
        g=self.score>=.5
        return int(self.Y[~g].sum()),int(self.Y[g].sum())

    @property
    def design(self):
        return self.N0,self.N1,self.n

    @property
    def confirmatory(self):
        return self.name in {'balanced-N48-n16-K4-20','balanced-N48-n16-K12-12'}

    def manifest(self):
        return {'case':self.name,'family':self.family,'N':self.N,'N0':self.N0,
                'N1':self.N1,'n':self.n,'K0':self.K[0],'K1':self.K[1],
                'truth':sum(self.K)/self.N,'locked_conditional_n1':self.cond,
                'row_ids_sha256':sha256(self.ids.astype('<i8').tobytes()).hexdigest()}


def synthetic_frames():
    layouts={
      'balanced':((24,24),[(4,20),(12,12),(20,4),(0,2),(1,1),(2,0)]),
      'skew':((44,4),[(20,4),(22,2),(24,0),(0,2),(2,0)]),
      'empty':((48,0),[(24,0),(2,0)]),
    }
    for scale,budgets in [(1,(8,16)),(2,(12,24)),(4,(48,))]:
        for layout,((M0,M1),comps) in layouts.items():
            if scale==4 and layout!='balanced':
                continue
            N0,N1=scale*M0,scale*M1
            N=N0+N1
            scores=np.r_[np.zeros(N0),np.ones(N1)]
            for n in budgets:
                pr=proportional(N0,N1,n)
                alloc=tuple(sorted({pr,1} if layout=='balanced' and scale<4 and n==budgets[0]
                                   else {pr,0} if layout=='skew' else {pr}))
                for k0,k1 in (comps[:3] if scale==4 else comps):
                    k0,k1=scale*k0,scale*k1
                    labels=np.r_[np.arange(N0)<k0,np.arange(N1)<k1].astype(np.uint8)
                    yield Frame(f'{layout}-N{N}-n{n}-K{k0}-{k1}',layout,n,labels,scores,alloc,np.arange(N))


def real_frames(root: Path, *, source='galaxies', full=True):
    # Eligibility decision made externally from documented provenance/schema only.
    # Require the declared source here instead of silently changing benchmarks.
    if source=='none':
        return [], {'source':'none'}
    if source=='wine-red':
        Y,f,ids,digest=read_wine(root/'wine-quality.zip')
        manifest={'source':source,'sha256_archive':digest,'citation':'Cortez et al., 2009; UCI Wine Quality',
                  'train_seed':49070}
    else:
        Y,f,digest=read_archive(root/(source+'.npz'),source)
        ids=np.arange(len(Y))
        manifest={'source':source,'sha256_archive':digest,'version':LOADER_PIN,
                  'url':'https://drive.google.com/uc?id='+ARCHIVES[source]}
    p=rng(49071).permutation(len(Y))
    cases=[]
    for N,n in [(48,12),(96,24),(192,48)]+([(len(Y),48)] if full else []):
        j=p[:N]; g=int(np.sum(f[j]>=.5))
        cond=() if N>192 else (proportional(N-g,g,n),)
        cases.append(Frame(f'{source}-N{N}-n{n}',source,n,Y[j],f[j],cond,ids[j]))
    return cases, manifest | {'selection_seed':49071,'n_source_eligible':len(Y)}
