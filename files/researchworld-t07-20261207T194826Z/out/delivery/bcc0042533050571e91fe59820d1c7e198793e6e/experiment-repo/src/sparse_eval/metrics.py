"""Per-panel score losses and tie-aware same-fold rank metrics."""
import numpy as np
from scipy.stats import t

TIE = 1e-12


def tie_labels(predictions):
    """Ascending tie blocks; maximum within-block prediction spread is TIE."""
    z = np.asarray(predictions)
    order = np.argsort(z,axis=-1,kind='stable')
    sor = np.take_along_axis(z,order,axis=-1)
    lab = np.zeros(sor.shape,dtype=np.int32)
    if sor.shape[-1]==0:
        return lab
    low = sor[...,0].copy()
    for i in range(1,sor.shape[-1]):
        new = sor[...,i]-low>TIE
        lab[...,i] = lab[...,i-1]+new
        low = np.where(new,sor[...,i],low)
    out = np.empty_like(lab)
    np.put_along_axis(out,order,lab,axis=-1)
    return out


def rank_pairs(pred, counts, n_items):
    """pred [...,row]; returns truth-unequal pair masks and discrete 0/1/2 losses."""
    i,j = np.triu_indices(len(counts),1)
    delta = counts[i]-counts[j]
    l = tie_labels(pred)
    s = np.sign(l[...,i]-l[...,j])
    loss2 = (1-s*np.sign(delta)).astype(np.int8)
    return i,j,delta,loss2,s


def pearson_midrank(pred, counts):
    from scipy.stats import rankdata
    ranks = rankdata(tie_labels(pred),axis=-1,method='average')
    truth = rankdata(counts)
    x,y = ranks-ranks.mean(axis=-1,keepdims=True),truth-truth.mean()
    den = np.sqrt((x*x).sum(axis=-1)*(y*y).sum())
    return np.divide(x@y,den,out=np.full(den.shape,np.nan),where=den>0)


def rank_summary(pred, counts, n_items):
    _,_,d,l,s = rank_pairs(pred,counts,n_items)
    valid = d!=0
    near = valid & (100*np.abs(d)<=n_items)
    far = valid & ~near
    def calc(mask):
        return np.mean(l[...,mask],axis=-1)*50 if mask.any() else np.full(l.shape[:-1],np.nan)
    num = (1-l[...,valid]).sum(axis=-1)
    den = np.sqrt(valid.sum()*np.count_nonzero(s,axis=-1))
    return dict(pair_loss=calc(valid), near_loss=calc(near),far_loss=calc(far),
                spearman=pearson_midrank(pred,counts),kendall=np.divide(num,den,out=np.full(den.shape,np.nan),where=den>0),
                n_pairs=len(d),n_eligible=int(valid.sum()),n_near=int(near.sum()),n_far=int(far.sum()),
                n_truth_ties=int((~valid).sum()),n_prediction_ties=(s[...,valid]==0).sum(axis=-1),
                n_reversals=(l[...,valid]==2).sum(axis=-1))


def t_bound(x, level=.95):
    a = np.asarray(x,float)
    a = a[np.isfinite(a)]
    n = len(a)
    if n==0:
        return dict(estimate=None,lo=None,hi=None,sd=None,mcse=None,level=level,n_replays=0)
    avg = a.mean()
    if n==1:
        return dict(estimate=float(avg),lo=None,hi=None,sd=None,mcse=None,level=level,n_replays=1)
    sd = a.std(ddof=1)
    se = sd/np.sqrt(n)
    h = t.ppf((1+level)/2,n-1)*se
    return dict(estimate=float(avg),lo=float(avg-h),hi=float(avg+h),sd=float(sd),mcse=float(se),level=level,n_replays=n)


def rmse_bound(mse, level=.95):
    d = t_bound(mse,level)
    for k in ('estimate','lo','hi'):
        if d[k] is not None:
            d[k] = float(np.sqrt(max(d[k],0.)))
    # SD and MCSE fields refer to the squared-error replay scale.
    return d
