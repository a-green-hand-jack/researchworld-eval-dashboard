"""Factorial C2 split experiment, independent pilot and final namespaces."""
from concurrent.futures import ProcessPoolExecutor
import argparse
import json
from pathlib import Path
from time import perf_counter
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from scipy.optimize import brentq
from scipy.special import gammaln, digamma, logsumexp
from .common import cutoff, LEVELS, POLICIES, rng, weights

SCORES = ('tv','hellinger','scaled_tv','aware_raw','aware_peak','aware_hpd','common_raw','common_peak','common_hpd')
CONFIG = Path(__file__).resolve().parent/'design.json'


def centers(D):
    f = .15/D
    return np.tile(np.array([[1/D]*D,[f]+[(1-f)/(D-1)]*(D-1)]),(2,1))


def concentration(D,ratio):
    return 8*D*np.array([ratio,ratio,1,1])


def context_sample(R, alpha, n):
    # Fixed stratum size for evaluation, not calibration.
    return [R.dirichlet(a, n) for a in alpha]


def strata(R, alpha, p, n):
    j = R.choice(4,size=n,p=weights(p))
    y = np.empty((n,alpha.shape[-1]))
    for h,a in enumerate(alpha):
        y[j==h] = R.dirichlet(a, np.count_nonzero(j==h))
    return j,y


def kappafit(logy, j, means, mask):
    # Sufficient statistics for fixed-mean Dirichlet MLE under a shape>1 constraint.
    if not np.any(mask):
        raise ValueError('Empty proper-training group')
    mm = means[j[mask]]
    loc = j[mask]%2
    w = np.bincount(loc,minlength=2)/len(loc)
    target = np.mean(np.sum(logy[mask]*mm,axis=1))
    def derivative(k):
        return digamma(k) - w @ np.sum(means[:2]*digamma(k*means[:2]),axis=1) + target
    lo, hi = (1+1e-6)/means.min(), 1e5
    if derivative(lo) <= 0:
        return lo, True
    if derivative(hi) >= 0:
        raise ValueError('Upper MLE bracket failed')
    return brentq(derivative,lo,hi,xtol=1e-9), False


def log_density(log_y,alpha):
    return np.sum(log_y*(alpha-1),axis=-1)+density_const(alpha)


def density_const(alpha):
    return gammaln(alpha.sum(axis=-1))-gammaln(alpha).sum(axis=-1)-gammaln(alpha.shape[-1])


class Fitted:
    def __init__(self, means, j, y, R, content_n, content_mode='iid'):
        self.means = means
        log_y = np.log(y)
        group = j//2
        fitted = [kappafit(log_y,j,means,group==g) for g in (0,1)] + [kappafit(log_y,j,means,j>=0)]
        self.kappas = np.array([r[0] for r in fitted]); self.at_bound = [r[1] for r in fitted]
        self.alpha = means*np.repeat(self.kappas[:2],2)[:,None], means*self.kappas[2]
        self.max_log = [log_density(np.log((a-1)/np.sum(a-1,axis=1,keepdims=True)),a) for a in self.alpha]
        tv = .5*np.abs(y-means[j]).sum(axis=1)
        self.tv_scale = np.array([np.quantile(tv[group==g],.9) for g in (0,1)])
        self.n_model = content_n
        self.lograw = []
        self.content_mode=content_mode
        self.content_max=1. if content_mode=='iid' else np.inf
        self.content_table=[]
        for f,a in enumerate(self.alpha):
            raw=[]; content=[]
            for aa in a[:2 if f==1 else 4]:
                if content_mode=='iid':
                    raw.append(np.sort(-log_density(np.log(R.dirichlet(aa,content_n)),aa)))
                else:
                    scores,tails=tilted_content(R,aa,content_n)
                    raw.append(scores); content.append(tails)
            self.lograw.append(raw*2 if f==1 else raw)
            self.content_table.append(content*2 if f==1 else content)

    def content(self,f,h,raw):
        idx=np.searchsorted(self.lograw[f][h],raw,'right')
        return idx/self.n_model if self.content_mode=='iid' else self.content_table[f][h][idx]

    def inverse_content(self,f,h,threshold):
        if threshold>=self.content_max: return np.inf
        if self.content_mode=='iid': i=int(np.floor(threshold*self.n_model))
        else: i=np.searchsorted(self.content_table[f][h],threshold,'right')-1
        return self.lograw[f][h][i] if i>=0 else -np.inf

    def transform(self,y,h):
        # Both likelihood normalizations use the identical fitted law and trial.
        m = self.means[h]; l = np.log(y); h = np.asarray(h)
        tv = .5*np.abs(y-m).sum(axis=-1)
        hell = np.sqrt(.5*np.square(np.sqrt(y)-np.sqrt(m)).sum(axis=-1))
        s = [tv,hell,tv/self.tv_scale[h//2]]
        for f,a in enumerate(self.alpha):
            raw = -log_density(l,a[h]); pk = self.max_log[f][h] + raw
            if h.ndim == 0:
                content = self.content(f,int(h),raw)
            else:
                content = np.empty(len(y))
                for u in range(4):
                    content[h==u] = self.content(f,u,raw[h==u])
            s.extend([raw,pk,content])
        return np.array(s).T

    def diagnostic(self, j, y):
        return dict(kappa=self.kappas.tolist(),at_bound=self.at_bound,train_counts=np.bincount(j,minlength=4).tolist(),
                    train_tv_scale=self.tv_scale.tolist(),
                    train_loglik=[float(log_density(np.log(y),a[j]).mean()) for a in self.alpha])


def tilted_content(R,a,n):
    """Frozen HPD approximation on a -log(survival) scale, avoiding 1-rounding.
    Stratified defensive proposal; self-normalization estimates a probability
    under the fitted law here, not reference volume. Survival uses strictly
    lower density (inclusive density-content score)."""
    if n%8: raise ValueError('Use a content count divisible by 8')
    mix=np.array([.5,.25,.125,.125]); a_mix=1+np.array([1.,.35,.10,0.])[:,None]*(a-1)
    y=np.concatenate([R.dirichlet(aa,int(n*p)) for aa,p in zip(a_mix,mix)])
    ll=np.log(y); raw=-log_density(ll,a)
    prop=logsumexp(log_density(ll[:,None,:],a_mix)+np.log(mix),axis=1)
    logw=-raw-prop; ii=np.argsort(raw)
    tail=np.logaddexp.accumulate(logw[ii][::-1])[::-1]; thresholds=np.r_[tail[0]-tail,np.inf]
    return raw[ii],thresholds


def reference(R, a, n):
    """Independent mixture with exact random component selection, affine-reference weights.
    Use 1/q, not normalized importance weights; one broad component cushions near-support edges."""
    D = len(a)
    alphas = np.stack((np.ones(D),a,1+.45*(a-1)))
    mix = np.array([.20,.55,.25])
    source = R.choice(3,n,p=mix)
    y = np.empty((n,D))
    for k,alpha in enumerate(alphas):
        y[source==k]=R.dirichlet(alpha,np.count_nonzero(source==k))
    logp = logsumexp(np.log(mix) + log_density(np.log(y)[:,None,:],alphas),axis=1)
    return y,np.exp(-logp)


def prepare(args):
    conf,cell,rep,stage = args
    D,ratio,p,n = (cell[k] for k in ('D','ratio','p','n'))
    m = centers(D); alpha = m*concentration(D,ratio)[:,None]
    # Couple prevalence/budget cells by neither seeds nor counts. Pair all methods within a cell.
    k = (41,stage,cell['id'],rep)
    j,y = strata(rng(*k,0),alpha,p,conf['train_n'])
    fit = Fitted(m,j,y,rng(*k,1),conf['content_n'],conf.get('content_mode','iid'))
    jc,yc = strata(rng(*k,2),alpha,p,n)
    sc = fit.transform(yc,jc)
    test = context_sample(rng(*k,3),alpha,conf['test_per_context'])
    ref = [reference(rng(*k,4,h),alpha[h],conf['ref_per_context']) for h in range(4)]
    return fit, (j,y), (jc,yc,sc), test, ref


def run_one(args, dump=None):
    conf,cell,rep,stage = args
    fit,(j,y),(jc,yc,sc),test,ref = prepare(args)
    n_test,n_ref = conf['test_per_context'],conf['ref_per_context']
    S = len(SCORES)
    q = np.empty((3,2,2,S)); fb = np.empty((3,2,2),bool); eq = np.zeros((3,2,2,S),int)
    ncal = np.bincount(jc,minlength=4)
    for li,level in enumerate(LEVELS):
        for pi in range(2):
            for g in range(2):
                cal = sc if pi==0 else sc[jc//2==g]
                q[li,pi,g], fb[li,pi,g] = cutoff(cal,level)
                eq[li,pi,g] = np.count_nonzero(cal==q[li,pi,g],axis=0)
    hits = np.zeros((3,2,4,S),int); size = np.empty_like(hits,dtype=float)
    hit_ref = np.zeros_like(hits)
    if dump is not None:
        payload = dict(y_train=y,j_train=j,y_cal=yc,j_cal=jc,cal_scores=sc,threshold=q,rank_fallback=fb)
    for h in range(4):
        ty = test[h]; ry,rw=ref[h]
        st,sr=fit.transform(ty,h),fit.transform(ry,h)
        group_q = q[:,:,h//2,:]
        for s in range(S):
            ii = np.argsort(sr[:,s]); sums = np.r_[0.,np.cumsum(rw[ii])/n_ref]
            hits[:,:,h,s] = np.searchsorted(np.sort(st[:,s]),group_q[:,:,s],'right')
            ix = np.searchsorted(sr[ii,s],group_q[:,:,s],'right')
            hit_ref[:,:,h,s] = ix
            size[:,:,h,s] = np.where(np.isinf(group_q[:,:,s]),1.,sums[ix])
            # Score maxima are exact: TV/Hellinger extrema at vertices; HPD saturation at 1.
            vertex = fit.means[h].min()
            maxscore = [1-vertex, np.sqrt(1-np.sqrt(vertex)),(1-vertex)/fit.tv_scale[h//2],np.inf,np.inf,fit.content_max,np.inf,np.inf,fit.content_max][s]
            size[:,:,h,s] = np.where(group_q[:,:,s]>=maxscore,1.,size[:,:,h,s])
        # Direct membership checks, not just counts; allow only exact arithmetic breakpoints.
        if not np.array_equal(st[None,:,0] <= group_q[:,1,0,None], st[None,:,2] <= group_q[:,1,2,None]):
            raise AssertionError('Fixed-group TV vs scaled TV mismatch')
        if dump is not None:
            payload.update({f'test_y_{h}':ty,f'test_score_{h}':st,f'ref_y_{h}':ry,f'ref_weight_{h}':rw,f'ref_score_{h}':sr})
    if not np.array_equal(hits[:,1,:,0],hits[:,1,:,2]) or not np.array_equal(hit_ref[:,1,:,0],hit_ref[:,1,:,2]):
        raise AssertionError('Fixed-group TV identity failed on test/reference')
    if dump is not None:
        payload.update(context_hits=hits,context_size=size)
        np.savez_compressed(dump,**payload)
    info = fit.diagnostic(j,y)
    rows = []
    for li,level in enumerate(LEVELS):
        for pi,pol in enumerate(POLICIES):
            for i,score in enumerate(SCORES):
                z=q[li,pi,:,i]
                for h in range(4):
                    g=h//2
                    theta=z[g]
                    f=fb[li,pi,g]
                    rows.append(dict(cell=cell['id'],rep=rep,D=cell['D'],ratio=cell['ratio'],p=cell['p'],n=cell['n'],
                                     level=level,policy=pol,score=score,context=h,context_hits=int(hits[li,pi,h,i]),
                                     test_n=n_test,volume=size[li,pi,h,i],ref_hits=int(hit_ref[li,pi,h,i]),ref_n=n_ref,
                                     n_cal_context=int(ncal[h]),n_cal_used=int(ncal[2*g:2*g+2].sum() if pi else len(jc)),
                                     threshold=None if f else theta,rank_fallback=bool(f),
                                     score_saturated=bool(not f and score.endswith('hpd') and theta>=fit.content_max),cutoff_ties=int(eq[li,pi,g,i]),
                                     kappa_tight=info['kappa'][0],kappa_diffuse=info['kappa'][1],kappa_common=info['kappa'][2],
                                     kappa_tight_bound=info['at_bound'][0],kappa_diffuse_bound=info['at_bound'][1],kappa_common_bound=info['at_bound'][2],
                                     train_n_context=info['train_counts'][h],train_mean_loglik_aware=info['train_loglik'][0],
                                     train_mean_loglik_common=info['train_loglik'][1],train_tv_scale=info['train_tv_scale'][g]))
    return rows


def run_cell(conf,cell,reps,stage,out):
    start=perf_counter(); file=out/f"cell-{cell['id']:02d}.parquet"
    tmp=file.with_suffix('.tmp'); writer=None
    try:
        for lo in range(0,reps,16):
            rows = []
            for rep in range(lo,min(reps,lo+16)):
                rows.extend(run_one((conf,cell,rep,stage)))
            # Explicit nullable threshold column even for hypothetical all-fallback rows.
            table=pa.Table.from_pylist(rows)
            if writer is None:
                writer=pq.ParquetWriter(tmp,table.schema,compression='zstd')
            writer.write_table(table)
        writer.close(); writer=None; tmp.replace(file)
    finally:
        if writer: writer.close()
    print(f"cell={cell['id']} stage={stage} reps={reps} completed in {perf_counter()-start:.1f}s",flush=True)


def main():
    p=argparse.ArgumentParser(); p.add_argument('--out',type=Path,required=True)
    p.add_argument('--config',type=Path,default=CONFIG); p.add_argument('--counts',type=Path)
    p.add_argument('--stage',choices=['pilot','final'],required=True); p.add_argument('--jobs',type=int,default=1)
    p.add_argument('--cells',type=int,nargs='+'); p.add_argument('--case',type=int)
    p.add_argument('--weighted-hpd',action='store_true',help='declared extreme-tail HPD numerical sensitivity')
    a=p.parse_args(); conf=json.loads(a.config.read_text()); cells=[c for c in conf['cells'] if not a.cells or c['id'] in a.cells]
    if a.weighted_hpd: conf.update(content_mode='weighted',content_n=32768)
    a.out.mkdir(parents=True,exist_ok=True); stage=0 if a.stage=='pilot' else 1
    if a.case is not None:
        if len(cells)!=1: p.error('--case requires a single --cells CELL')
        run_one((conf,cells[0],a.case,stage),dump=a.out/f"case-{cells[0]['id']}-{a.case}.npz")
    elif a.jobs==1:
        for c in cells:
            run_cell(conf,c,conf['pilot_reps'] if stage==0 else json.loads(a.counts.read_text())[str(c['id'])]['final_reps'],stage,a.out)
    else:
        sizes={str(c['id']):{'final_reps':conf['pilot_reps']} for c in cells} if not stage else json.loads(a.counts.read_text())
        with ProcessPoolExecutor(a.jobs) as pool:
            fs=[pool.submit(run_cell,conf,c,sizes[str(c['id'])]['final_reps'],stage,a.out) for c in cells]
            for f in fs: f.result()


if __name__=='__main__':
    main()
