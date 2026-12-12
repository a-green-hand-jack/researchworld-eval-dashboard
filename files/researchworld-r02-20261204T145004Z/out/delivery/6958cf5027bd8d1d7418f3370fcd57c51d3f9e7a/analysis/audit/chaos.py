"""C4 retrospective ChaosNLI audit for *observed 100-vote count vectors*.
Exact uniform occupancy on the 5151-point lattice; no continuous-volume or
latent-probability assertion. Raw corpus text and votes are never written to outputs."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re
from time import perf_counter
import unicodedata
from urllib.request import urlopen
from collections import Counter
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from scipy import sparse
from scipy.optimize import minimize
from scipy.special import gammaln, digamma, softmax
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import KFold
from sklearn.preprocessing import StandardScaler
from .common import rng, cutoff, LEVELS, POLICIES, jsonl, write_json

FILES={
 'snli':('chaosNLI_snli.jsonl','99f9015ddda7d85f66a087452bc30d53974314fe27e7d589e2f41ad44bd509c1'),
 'mnli_m':('chaosNLI_mnli_m.jsonl','8eb49b589488e7b1a9ec95fb8a864bd50f0509b4f808eed0aed3f8167617664d')}
REV='eb7cc18dbfa0f161d93a2b22c7856ca0faafcf2b'
DOWNLOAD=f'https://huggingface.co/datasets/earino/chaosnli/resolve/{REV}/raw/'
SCORES=('tv','hellinger','scaled_tv','raw','peak','hpd')
GRID=np.asarray([(i,j,100-i-j) for i in range(101) for j in range(101-i)])
GRID_ARRAY=GRID/100
GRID_OFFSET=np.cumsum(np.r_[0,101-np.arange(101)])
GRID_LOGCOEFF=gammaln(101)-gammaln(GRID+1).sum(axis=1)
LAMBDAS=(1e-4,5e-4,.002,.01,.05,.2)


def check_files(directory, download):
    directory.mkdir(parents=True,exist_ok=True)
    for name,digest in FILES.values():
        dest=directory/name
        if not dest.exists() and download:
            with urlopen(DOWNLOAD+name,timeout=90) as req:
                contents=req.read()
            if sha256(contents).hexdigest()!=digest: raise ValueError(f'Upstream checksum mismatch: {name}')
            dest.write_bytes(contents)
        if sha256(dest.read_bytes()).hexdigest()!=digest: raise ValueError(f'Bad SHA-256: {dest}')


def normal_text(t):
    return ' '.join(unicodedata.normalize('NFC',t).split())


def load_cases(directory):
    rows={}; source=Counter(); selected=Counter(); duplicate=Counter(); seen=Counter()
    for corpus,(name,_) in FILES.items():
        with (directory/name).open() as f:
            for line in f:
                row=json.loads(line); uid=str(row['uid']); premise=normal_text(row['example']['premise']); hypo=normal_text(row['example']['hypothesis'])
                y=np.asarray(row['label_count'],dtype=int)
                if y.shape!=(3,) or y.sum()!=100 or y.min()<0: raise ValueError('unexpected count target')
                key=corpus+'\x1f'+uid
                h=sha256(('chaos-premise-representative-v1\x1f'+key).encode()).hexdigest()
                source[corpus]+=1; seen[premise]+=1
                if premise in rows: duplicate[corpus]+=1
                if premise not in rows or h<rows[premise][0]: rows[premise]=(h,corpus,uid,premise,hypo,y)
    out={}
    for corpus in FILES:
        data=sorted([r for r in rows.values() if r[1]==corpus],key=lambda r:r[2])
        if len({r[2] for r in data})!=len(data): raise ValueError('unexpected duplicate UIDs after selection')
        selected[corpus]=len(data)
        out[corpus]=(np.asarray([r[2] for r in data]),np.asarray([r[3] for r in data]),np.asarray([r[4] for r in data]),np.stack([r[5] for r in data]))
    return out,dict(source=dict(source),selected=dict(selected),canonical_premises=len(rows),
                    duplicate_premises=sum(m>1 for m in seen.values()),excluded_records=sum(source.values())-len(rows))


def overlap(p,h):
    a=re.findall(r"\b\w+\b",p.lower()); b=re.findall(r"\b\w+\b",h.lower()); s,t=set(a),set(b)
    bi,bj=set(zip(a,a[1:])),set(zip(b,b[1:])); q={'no','not','never','none','nobody','nothing','neither',"n't"}
    return [np.log1p(len(a)),np.log1p(len(b)),len(s&t)/max(1,len(t)),len(s&t)/max(1,len(s|t)),
            len(bi&bj)/max(1,len(bj)),len(s&q),len(t&q),float(s<=t),float(t<=s),abs(len(a)-len(b))/max(1,len(a)+len(b))]


class Features:
    """Shared-vocabulary text TF-IDF per field, plus training-scaled lexical comparison."""
    def __init__(self,p,h):
        self.word=TfidfVectorizer(ngram_range=(1,2),min_df=2,sublinear_tf=True,max_features=12000)
        self.char=TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5),min_df=3,max_features=16000,sublinear_tf=True)
        for vect in (self.word,self.char): vect.fit(np.r_[p,h])
        self.scale=StandardScaler().fit(self.lex(p,h))

    @staticmethod
    def lex(p,h): return np.asarray([overlap(a,b) for a,b in zip(p,h)])

    def transform(self,p,h):
        return sparse.hstack([self.word.transform(p), self.word.transform(h), .5*self.char.transform(p),
                              .5*self.char.transform(h),.30*sparse.csr_matrix(self.scale.transform(self.lex(p,h))),
                              sparse.csr_matrix(np.ones((len(p),1)))],format='csr')


def fit_mean(a,y,lam):
    """Penalized multinomial soft-target CE, with intercepts unpenalized (last input column)."""
    n,d=a.shape
    def objective(w):
        w=w.reshape(d,3); pred=softmax(a@w,axis=1)
        coef=w.copy(); coef[-1]=0
        loss=-np.mean(np.sum(y*np.log(pred),axis=1))+.5*lam*np.sum(coef**2)
        gradient=a.T@((pred-y)/n)+lam*coef
        return loss,gradient.ravel()
    res=minimize(objective,np.zeros(d*3),jac=True,method='L-BFGS-B',options={'maxiter':600,'gtol':2e-7,'ftol':1e-11})
    if not res.success: raise ValueError(f'Proper multinomial mean fit failed: {res.message}')
    return res.x.reshape(d,3)


def predict(a,w): return softmax(a@w,axis=1)


def entropy(prob): return -np.sum(prob*np.log(prob),axis=1)


def fit_probabilities(p,h,counts,train,seed):
    oof=np.empty((len(LAMBDAS),len(train),3)); y=counts/100
    for i,j in KFold(4,shuffle=True,random_state=seed).split(train):
        tr,va=train[i],train[j]; feat=Features(p[tr],h[tr]); a,b=feat.transform(p[tr],h[tr]),feat.transform(p[va],h[va])
        for k,lam in enumerate(LAMBDAS): oof[k,j]=predict(b,fit_mean(a,y[tr],lam))
    losses=-np.mean(np.sum(y[train][None]*np.log(oof),axis=-1),axis=-1)
    best=np.argmin(losses); f=Features(p[train],h[train]); a=f.transform(p,h)
    w=fit_mean(a[train],y[train],LAMBDAS[best]); point=predict(a,w)
    return point,oof[best],dict(cv_lambdas=LAMBDAS,cv_losses=losses.tolist(),chosen_lambda=LAMBDAS[best],size_features=a.shape[1])


def fit_kappa(counts, m, point):
    """Training-only Dirichlet-multinomial concentration MLE with a log-linear entropy covariate.
    Train offsets come from within-proper-training cross-fitting of the softmax mean."""
    h=entropy(m); mu=h.mean(); sd=max(h.std(),.01)
    xx=np.column_stack((np.ones(len(m)),(h-mu)/sd))
    def obj(b):
        k=np.exp(xx@b); a=k[:,None]*m
        loss=gammaln(k)-gammaln(k+100)+(gammaln(a+counts)-gammaln(a)).sum(axis=1)
        grad=k*(digamma(k)-digamma(k+100)+((digamma(a+counts)-digamma(a))*m).sum(axis=1))
        return -loss.mean()+.005*b[1]**2, -(xx.T@grad)/len(k)+[0,.01*b[1]]
    res=minimize(obj,[np.log(12),0.],jac=True,method='L-BFGS-B',bounds=[(np.log(.1),np.log(1e4)),(-2,2)],
                 options={'maxiter':400,'gtol':2e-8,'ftol':1e-12})
    if not res.success: raise ValueError(f'Proper DM fit failed: {res.message}')
    b=res.x; out=np.exp(b[0]+b[1]*(entropy(point)-mu)/sd)
    return out,dict(log_concentration_coefficients=b.tolist(),train_oof_entropy_mean=mu,train_oof_entropy_sd_used=sd)


def lattice_scores(mean,kappa,scale):
    tv=.5*np.abs(GRID_ARRAY-mean).sum(axis=1)
    hel=np.sqrt(.5*np.square(np.sqrt(GRID_ARRAY)-np.sqrt(mean)).sum(axis=1))
    a=kappa*mean
    logmass=GRID_LOGCOEFF+gammaln(kappa)-gammaln(kappa+100)+(gammaln(GRID+a)-gammaln(a)).sum(axis=1)
    error=abs(np.exp(logmass).sum()-1)
    if error>2e-8: raise ValueError(f'DM mass did not sum to 1: {error}')
    # Round raw log mass for deterministic numerical ties before calculating all three scores.
    # Inclusive HPD superlevel content is the same throughout each tied lattice tier.
    raw=-np.round(logmass,12); peak=raw-raw.min()
    ii=np.argsort(raw,kind='stable'); u=raw[ii]; p=np.exp(logmass[ii]); cumulative=np.cumsum(p)/p.sum()
    hpd=np.empty(len(ii)); hpd[ii]=np.minimum(1,cumulative[np.searchsorted(u,u,'right')-1]); hpd[ii[u==u[-1]]]=1.
    return np.array([tv,hel,tv/scale,raw,peak,hpd]),error


def grid_index(y): return GRID_OFFSET[y[0]]+y[1]


def split_process(corpus,co,data,split,out):
    start=perf_counter(); ids,p,h,y=data; n=len(ids)
    seed=(61,co,split); order=rng(*seed,0).permutation(n)
    b0,b1=int(.6*n),int(.8*n); train,cal,test=order[:b0],order[b0:b1],order[b1:]
    m,m_oof,mfit=fit_probabilities(p,h,y,train,int(rng(*seed,1).integers(2**32)))
    k,dk=fit_kappa(y[train],m_oof,m)
    ent=entropy(m); edge=np.median(ent[train]); groups=(ent>edge).astype(int)
    vt=.5*np.abs(y[train]/100-m[train]).sum(axis=1)
    scale=np.array([np.quantile(vt[groups[train]==g],.9) for g in (0,1)])
    if scale.min()<=0: raise ValueError('zero proper-training TV scale')
    cc=[]; maxerr=0.
    for i in cal:
        grid,err=lattice_scores(m[i],k[i],scale[groups[i]]); maxerr=max(maxerr,err)
        cc.append(grid[:,grid_index(y[i])])
    cc=np.stack(cc); K=len(SCORES)
    q=np.zeros((len(LEVELS),len(POLICIES),2,K)); fb=np.zeros(q.shape[:3],dtype=bool)
    cal_lt=np.zeros(q.shape,dtype=int); cal_eq=cal_lt.copy(); cal_n=np.zeros(q.shape[:3],dtype=int)
    for li,level in enumerate(LEVELS):
        for pi,pol in enumerate(POLICIES):
            for g in (0,1):
                cs=cc if pol=='pooled' else cc[groups[cal]==g]
                q[li,pi,g],fb[li,pi,g]=cutoff(cs,level); cal_n[li,pi,g]=len(cs)
                cal_lt[li,pi,g]=np.sum(cs<q[li,pi,g],axis=0); cal_eq[li,pi,g]=np.sum(cs==q[li,pi,g],axis=0)
    rows=[]; calibration=[]
    for j,i in enumerate(cal):
        calibration.append(dict(corpus=corpus,split=split,uid=str(ids[i]),group=int(groups[i]),scores=cc[j].tolist()))
    for i in test:
        g=groups[i]; grid,err=lattice_scores(m[i],k[i],scale[g]); maxerr=max(maxerr,err)
        sx=grid[:,grid_index(y[i])]
        for li,level in enumerate(LEVELS):
            for pi,pol in enumerate(POLICIES):
                qt=q[li,pi,g]; member=grid<=qt[:,None]; strict=grid<qt[:,None]
                if pi==1 and not np.array_equal(member[0],member[2]): raise AssertionError('TV group identity failed')
                for si,score in enumerate(SCORES):
                    v=int(np.count_nonzero(member[si])); v_strict=int(np.count_nonzero(strict[si])); f=fb[li,pi,g]
                    rows.append(dict(corpus=corpus,split=split,uid=str(ids[i]),group=int(g),level=level,policy=pol,score=score,
                                     point=m[i].tolist(),entropy=ent[i],concentration=k[i],target_score=sx[si],
                                     hit=bool(sx[si]<=qt[si]),hit_if_strict=bool(sx[si]<qt[si]),threshold=None if f else qt[si],
                                     grid_count=v,grid_count_strict=v_strict,grid_n=len(GRID),
                                     rank_fallback=bool(f),score_saturated=bool(score=='hpd' and not f and qt[si]>=1),
                                     cal_at_cutoff=int(cal_eq[li,pi,g,si]),cal_below_cutoff=int(cal_lt[li,pi,g,si]),cal_n=int(cal_n[li,pi,g])))
    sid=f'{corpus}-{split:02d}'; out.mkdir(parents=True,exist_ok=True)
    pq.write_table(pa.Table.from_pylist(rows),out/f'{sid}.parquet',compression='zstd')
    jsonl(out/f'{sid}-calibration.jsonl',calibration)
    write_json(out/f'{sid}.json',dict(corpus=corpus,split=split,seed=list(seed),train_uids=ids[train].tolist(),cal_uids=ids[cal].tolist(),
                                     test_uids=ids[test].tolist(),entropy_threshold=edge,train_tv_scale=scale.tolist(),group_counts={
                                         name:np.bincount(groups[ix],minlength=2).tolist() for name,ix in [('train',train),('cal',cal),('test',test)]},
                                     kappa_range=[float(k.min()),float(k.max())],max_mass_sum_error=maxerr,**mfit,**dk))
    print(f'chaos {sid} in {perf_counter()-start:.1f}s',flush=True)


def main():
    p=argparse.ArgumentParser(); p.add_argument('--data',type=Path,required=True); p.add_argument('--out',type=Path,required=True)
    p.add_argument('--download',action='store_true'); p.add_argument('--fetch-only',action='store_true')
    p.add_argument('--splits',type=int,default=10); p.add_argument('--jobs',type=int,default=1)
    a=p.parse_args(); check_files(a.data,a.download)
    if a.fetch_only: return
    data,provenance=load_cases(a.data)
    write_json(a.out/'provenance.json',dict(revision=REV,files=FILES,license='CC BY-NC 4.0 (upstream declaration)',grid_n=len(GRID),**provenance))
    steps=[(corpus,co,dat,s,a.out) for s in range(a.splits) for co,(corpus,dat) in enumerate(data.items())]
    if a.jobs==1:
        for s in steps: split_process(*s)
    else:
        with ProcessPoolExecutor(a.jobs) as x:
            for f in [x.submit(split_process,*s) for s in steps]: f.result()


if __name__=='__main__':
    main()
