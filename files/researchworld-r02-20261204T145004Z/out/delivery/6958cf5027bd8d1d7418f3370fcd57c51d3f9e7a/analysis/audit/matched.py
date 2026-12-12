"""C2 population diagnostics conditional on fixed named independent proper-training fits.
Coverage matching, independent validation, true HDR quantiles, and size references
are separate streams. Bounds use nested anchors; they allow matching the target
in expectation even for a step-valued score. No randomization is implemented
and the diagnostic never changes a finite-split threshold."""
from concurrent.futures import ProcessPoolExecutor
import argparse
import json
from pathlib import Path
from time import perf_counter
import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq
from scipy.stats import norm, t as student
from scipy.special import roots_legendre
from .common import rng, write_json, jsonl, weights
from .factorial import (CONFIG,SCORES,centers,concentration,context_sample,strata,log_density,
                        density_const,reference,Fitted)
from .matched_readout import annotate

SCORE_NAMES = (*SCORES,'oracle_raw')
TARGET=.90
BAND=.002
ANCHOR=.00115
N_MATCH=2**21
N_VALID=2**22
N_HDR=2**21
N_CONTENT=2**19
VOL_N=2**17
BLOCKS=20
# Joint family across 8 cells/64 focal signed gaps: .025 for coverage (.020
# validation and .005 context HDR brackets), .025 for paired numerical sizes.
HDR_ERROR=.005
VAL_ERROR=.02
VOL_ERROR=.025
N_CELLS=8
CERTIFICATION_STREAM=2


def sortable(alpha, fit, R, n):
    table=np.empty((4,len(SCORE_NAMES),n))
    for h,a in enumerate(alpha):
        mat=score_matrix(R.dirichlet(a,n),h,alpha,fit)
        table[h]=np.sort(mat,axis=0).T
    return table


def score_matrix(y,h,alpha,fit):
    return np.column_stack((fit.transform(y,h), -log_density(np.log(y),alpha[h])))


def approx_cdf(table, q):
    return np.array([np.searchsorted(s,t,'right')/len(s) for s,t in zip(table,np.broadcast_to(q,len(table)))])


def weighted_quantile(table, w, target):
    if np.sum(w)>1.00001 or np.sum(w)<.99999: raise ValueError(w)
    lo=min(s[0] for s in table)-1.; hi=max(s[np.searchsorted(s,np.inf,'left')-1] for s in table)
    if w@approx_cdf(table,hi)<target: raise ValueError('Target requires a saturated content cutoff')
    # Weighted step quantile; upper side of the crossing, including ties.
    for _ in range(55):
        m=(lo+hi)/2
        if w@approx_cdf(table,m)<target:
            lo=m
        else:
            hi=m
    # Return an attained score (handles exact discrete HPD steps).
    return max(s[j-1] for s, ww in zip(table,w) if ww>0 and (j:=np.searchsorted(s,hi,'right'))>0)


def normal_bounds(p, w, z, n):
    m = p @ w
    # Large-n independent stratified CLT. A small plus-count adjustment
    # avoids a zero standard error from boundary strata.
    smooth = (p*n+1)/(n+2)
    half = z*np.sqrt((smooth*(1-smooth))@(w*w)/n)
    return np.clip(np.array([m-half,m+half]),0.,1.)


def hdr_quantile_at(sorted_score, prob):
    i = np.ceil(np.asarray(prob)*len(sorted_score)).astype(int)-1
    result=sorted_score[np.clip(i,0,len(sorted_score)-1)]
    return np.where(np.asarray(prob)<=0,-np.inf,np.where(np.asarray(prob)>=1,np.inf,result))


def match_queries(table, validation, hdr, p, n_val, anchor, sizing=False):
    ws = [weights(p), np.array([.5,.5,0.,0.]),np.array([0.,0.,.5,.5])]
    # Contextwise intervals, both group-weighted and pooled obligations, plus
    # the two exploratory shared-cutoff candidates; fixed fit and conditional on match draws.
    nc,eh = (1,.01) if sizing else (N_CELLS,HDR_ERROR)
    z = norm.ppf(1-VAL_ERROR/(nc*(2*len(SCORE_NAMES)*3*3*7+2*len(SCORE_NAMES)*7*2)))
    eps = np.sqrt(np.log(2*nc*4/eh)/(2*hdr.shape[-1]))
    candidates=[]; queries=[]
    for s, score in enumerate(SCORE_NAMES):
        qq = np.array([[weighted_quantile(table[:,s],w,x) for x in [TARGET-anchor,TARGET,TARGET+anchor]] for w in ws])
        cv = np.array([[approx_cdf(validation[:,s],q) for q in qt] for qt in qq])
        intervals = np.array([normal_bounds(cv[i],w,z,n_val).T for i,w in enumerate(ws)])
        # True coverage lies below/above the target at the low/high anchors on
        # the validation-confidence event. A mix of these nested sets then reaches
        # exact expected coverage, even if a deterministic cutoff skips the target.
        # Disjoint brackets rule out exact equality by one deterministic cutoff.
        valid_bracket = (intervals[:,0,1] < TARGET) & (intervals[:,2,0] > TARGET)
        tight=np.max(np.abs(intervals[:,1,:]-TARGET),axis=1)<=BAND
        cen_lo=max(qq[1:,0]); cen_hi=min(qq[1:,2]); shared=[]
        for q in [qq[0,1],(cen_lo+cen_hi)/2]:
            cc=approx_cdf(validation[:,s],q)
            shared.append([normal_bounds(cc,w,z,n_val).tolist() for w in ws[1:]])
        approx=any(np.max(np.abs(np.asarray(x)-TARGET))<=BAND for x in shared)
        feasibility = ('exact_infeasible' if (valid_bracket[1:].all() and cen_lo>cen_hi) else
                       ('approximately_feasible' if approx else 'unresolved'))
        for policy,req in [('marginal',np.array([0,0,0,0])),('group',np.array([1,1,2,2]))]:
            qs = qq[req].T
            tc = np.array([cv[req[h],:,h] for h in range(4)]).T
            ctx_bounds = np.stack([normal_bounds(tc,np.eye(4)[h],z,n_val).T for h in range(4)],axis=-1)
            # ctx_bounds indexed (anchor, lower/upper, context).
            hdr_cov = np.array([ctx_bounds[0,0],tc[1],ctx_bounds[2,1]])
            hq = np.array([hdr_quantile_at(hdr[h],[hdr_cov[0,h]-eps,hdr_cov[1,h],hdr_cov[2,h]+eps]) for h in range(4)]).T
            status='validated' if all(tight[req]) and all(valid_bracket[req]) else 'unresolved'
            candidates.append(dict(score=score,obligation=policy,indices=req.tolist(),q=qs.tolist(),context_coverage=tc.tolist(),
                                   context_coverage_ci=ctx_bounds.tolist(),requirement_coverage_ci=intervals.tolist(),
                                   obligation_validates=bool(all(tight[req])),exact_cutoff_bracket=bool(all(valid_bracket[req])),
                                   shared_status=feasibility,shared_approximately_feasible=approx,shared_validation_ci=shared,
                                   status=status,validation_z=z,dkw_eps=eps))
            queries.extend([(s,qs),(len(SCORE_NAMES)-1,hq)])
    return candidates,queries


def volume_blocks(alpha,fit,queries,k,blocks,nvol):
    # Common probes for every threshold and HDR, and independent probe blocks.
    out=np.empty((blocks,len(queries),3,4)); checks=np.empty((blocks,4))
    for b in range(blocks):
        for h,a in enumerate(alpha):
            y,w=reference(rng(*k,b,h),a,nvol)
            checks[b,h]=w.mean()
            mat=score_matrix(y,h,alpha,fit)
            for s in range(len(SCORE_NAMES)):
                ix=np.argsort(mat[:,s]); cumulative=np.r_[0,np.cumsum(w[ix])/nvol]
                for i,(ss,q) in enumerate(queries):
                    if ss==s:
                        out[b,i,:,h]=np.where(np.isposinf(q[:,h]),1.,cumulative[np.searchsorted(mat[ix,s],q[:,h],'right')])
    return out,checks


def volume_2d_exact(alpha, threshold, *, eps=1e-10, gauss=0):
    """Cross-check for D=3 Dirichlet log-density regions via affine 1D integration.
    For fixed y0 the logarithm is strictly concave in y1, so roots bracket its interval.
    Outer feasible y0 interval follows from maximizing over the remaining coordinates."""
    if threshold==np.inf: return 1.
    if threshold==-np.inf: return 0.
    a,b,c=alpha-1.; dc=density_const(alpha)
    def feasible(x):
        l=1-x; s=l*b/(b+c)
        return dc+a*np.log(x)+b*np.log(s)+c*np.log(l-s)+threshold
    edge=1e-14; mx=a/(a+b+c)
    if feasible(mx)<=0: return 0.
    x0=brentq(feasible,edge,mx) if feasible(edge)<0 else edge
    x1=brentq(feasible,mx,1-edge) if feasible(1-edge)<0 else 1-edge
    def width(x):
        l=1-x; mid=l*b/(b+c); base=dc+a*np.log(x)+threshold
        def score(s): return base+b*np.log(s)+c*np.log(l-s)
        return 2*(brentq(score,mid,l*(1-edge),xtol=1e-14)-brentq(score,l*edge,mid,xtol=1e-14))
    if gauss:
        # Cosine substitution removes square-root endpoint behavior of the width.
        z,w=roots_legendre(gauss); angle=(z+1)*np.pi/2
        x=x0+(x1-x0)*(1-np.cos(angle))/2
        return (x1-x0)*np.pi/4*np.dot(w*np.sin(angle),[width(xi) for xi in x])
    return quad(width,x0,x1,epsabs=eps,epsrel=eps,limit=200)[0]


def pilot_oracle(d,ratio,p,n=2**18):
    alpha=centers(d)*concentration(d,ratio)[:,None]
    w=weights(p)
    ns=(42,0,d,ratio,int(p*100))
    data = context_sample(rng(*ns,1),alpha,n)
    true = [np.sort(-log_density(np.log(y),a)) for y,a in zip(data,alpha)]
    cut = [weighted_quantile(true[2*g:2*g+2],np.array([.5,.5]),TARGET) for g in range(2)]
    if d==3:
        vol=[volume_2d_exact(a,cut[h//2]) for h,a in enumerate(alpha)]
    else:
        vol=[]
        for h,a in enumerate(alpha):
            y,wref=reference(rng(*ns,2,h),a,n)
            vol.append(np.mean(wref*(-log_density(np.log(y),a)<=cut[h//2])))
    return float(w@vol)


def contrast_pairs():
    return [(f'{f}_raw',f'{f}_{k}') for f in ('aware','common') for k in ('peak','hpd')]


def process_cell(d,ratio,p,output,n_match,n_val,n_hdr,n_content,nvol,blocks,sizing,weighted=False):
    start=perf_counter(); ns=(42,1,d,ratio,int(p*100))
    m=centers(d); alpha=m*concentration(d,ratio)[:,None]
    j_train,y_train=strata(rng(*ns,0),alpha,p,4096)
    fit=Fitted(m,j_train,y_train,rng(*ns,1),n_content,'weighted' if weighted else 'iid')
    run=ns if sizing else (*ns,CERTIFICATION_STREAM)
    match=sortable(alpha,fit,rng(*run,2),n_match)
    val=sortable(alpha,fit,rng(*run,3),n_val)
    hdr=np.stack([np.sort(-log_density(np.log(yy),a)) for yy,a in zip(context_sample(rng(*run,4),alpha,n_hdr),alpha)])
    base=2**20 if sizing else N_VALID
    anchor=ANCHOR if n_val>=base else ANCHOR*np.sqrt(base/n_val)
    rows,q=match_queries(match,val,hdr,p,n_val,anchor,sizing=sizing)
    del match,val,hdr
    vb,checks=volume_blocks(alpha,fit,q,(*run,5),blocks,nvol)
    v=vb@weights(p)
    # Bonferroni critical value for the reported diagnostics in this fixed-fit cell
    # (coverage family has its own independent allocation; not a train-averaged CI).
    quant=student.ppf(1-(.02/1 if sizing else VOL_ERROR/N_CELLS)/(2*500),blocks-1)
    def center(a):
        return float(np.mean(a)),float(np.std(a,ddof=1)/np.sqrt(blocks)*quant)
    def bound(lo,hi):
        ml,hl=center(lo); mu,hu=center(hi)
        return [ml-hl,mu+hu]
    index={(r['score'],r['obligation']):2*i for i,r in enumerate(rows)}
    op,og=index['oracle_raw','marginal'],index['oracle_raw','group']
    margin=.05*v[:,og,1].mean()
    for i,row in enumerate(rows):
        j=2*i; s=row['score']
        row.update(volume=center(v[:,j,1]),volume_exact_target_bounds=bound(v[:,j,0],v[:,j,2]),
                   context_volume=vb[:,j,1].mean(axis=0).tolist(),
                   halves_size=[center(v[:,j,1][ix])[0] for ix in np.array_split(np.arange(blocks),2)])
        if row['obligation']=='group':
            for k,x,y0 in [('group_price',og,op),('within_group_price',j+1,og),('shape_price',j,j+1)]:
                row[k] = dict(estimate_and_num_halfwidth=center(v[:,x,1]-v[:,y0,1]),
                              interval=bound(v[:,x,0]-v[:,y0,2],v[:,x,2]-v[:,y0,0]))
        if d==3 and s in ('oracle_raw','aware_raw','aware_peak','aware_hpd','common_raw','common_peak','common_hpd'):
            a=alpha if s=='oracle_raw' else fit.alpha[0 if s.startswith('aware') else 1]
            cut=q[j][1][1].copy()
            if s.endswith('peak'): cut-=fit.max_log[0 if s.startswith('aware') else 1]
            if s.endswith('hpd'):
                f=0 if s.startswith('aware') else 1
                cut=np.array([fit.inverse_content(f,h,ch) for h,ch in enumerate(cut)])
            exact=weights(p) @ [volume_2d_exact(aa,tt) for aa,tt in zip(a,cut)]
            row['crosscheck_volume_2d']=exact
            row['crosscheck_discrepancy']=row['volume'][0]-exact
    pairs=[]
    for a,b in contrast_pairs():
        r=[]
        for ob in ('marginal','group'):
            i,j=index[a,ob],index[b,ob]; x,y0=v[:,i],v[:,j]
            est,hw=center(x[:,1]-y0[:,1]); ci=bound(x[:,0]-y0[:,2],x[:,2]-y0[:,0]);
            valid=rows[i//2]['status']==rows[j//2]['status']=='validated'
            sign=('negative' if ci[1]<0 else 'positive' if ci[0]>0 else 'unresolved') if valid else 'unresolved'
            r.append(dict(first=a,second=b,obligation=ob,gap=est,numerical_halfwidth=hw,interval=ci,
                          match_status='validated' if valid else 'unresolved',sign=sign,
                          numerical_goal_met=bool(hw<=margin/4),within_material_band=bool(valid and ci[0]>=-margin and ci[1]<=margin)))
        reversal=(r[0]['sign'],r[1]['sign']) in [('positive','negative'),('negative','positive')]
        for rr in r: rr['reversal']=reversal
        pairs.extend(r)
    key=f'd{d}-r{ratio}-p{int(p*100):02d}'
    write_json(output/f'{key}.json',annotate(dict(D=d,ratio=ratio,p=p,fit_seed=list(ns),certification_seed=list(run),n_match=n_match,n_validation=n_val,n_hdr=n_hdr,
                                        n_model=n_content,content_mode='weighted' if weighted else 'iid',blocks=blocks,n_vol_per_block=nvol,band=BAND,anchor=anchor,
                                        split_target=TARGET,fit=fit.diagnostic(j_train,y_train),volume_critical_value=quant,
                                        material_volume_margin=margin,uniform_volume_check=checks.mean(axis=0).tolist(),
                                        uniform_volume_check_se=(checks.std(axis=0,ddof=1)/np.sqrt(blocks)).tolist(),
                                        matches=rows,contrasts=pairs)))
    jsonl(output/f'{key}-blocks.jsonl', (dict(block=bb, row=i//2, reference=('candidate' if i%2==0 else 'context_hdr'),
                                          context_volume=vb[bb,i].tolist()) for bb in range(blocks) for i in range(len(q))))
    print(f'matched {key} in {perf_counter()-start:.1f}s',flush=True)


def main():
    p=argparse.ArgumentParser(); p.add_argument('--out',type=Path,required=True); p.add_argument('--jobs',type=int,default=1)
    p.add_argument('--pilot-oracles',action='store_true'); p.add_argument('--quick',action='store_true')
    p.add_argument('--sizing',action='store_true',help='replay numerical-sizing run, not for inference')
    p.add_argument('--weighted-hpd',action='store_true',help='sensitivity: tilted HPD-content tail transform')
    p.add_argument('--cell',nargs=3,type=int,action='append',help='D ratio percent_diffuse'); a=p.parse_args()
    cells=sorted({(c['D'],c['ratio'],c['p']) for c in json.loads(CONFIG.read_text())['cells']})
    if a.cell: cells=[(d,r,p/100) for d,r,p in a.cell]
    if a.pilot_oracles:
        write_json(a.out/'pilot-oracles.json',{f'd{d}-r{r}-p{int(pp*100):02d}':pilot_oracle(d,r,pp) for d,r,pp in cells})
        return
    settings=(2**15,2**15,2**15,2**14,2**13,4) if a.quick else (
        (2**20,2**20) if a.sizing else (N_MATCH,N_VALID))+(N_HDR,N_CONTENT,VOL_N,BLOCKS)
    if a.jobs==1:
        for c in cells: process_cell(*c,a.out,*settings,a.sizing,a.weighted_hpd)
    else:
        with ProcessPoolExecutor(a.jobs) as pool:
            for f in [pool.submit(process_cell,*c,a.out,*settings,a.sizing,a.weighted_hpd) for c in cells]: f.result()


if __name__=='__main__':
    main()
