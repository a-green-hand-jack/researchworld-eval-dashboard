"""Fixed-graph replay Monte Carlo inference, not sample uncertainty over nodes or graphs."""
import numpy as np
from scipy.stats import norm, t


def weights(strata, signed=1.0):
    return np.full(len(strata),signed/len(strata))


def mean(strata):
    return float(np.mean([np.mean(x) for x in strata]))


def mc_interval(arrays, alpha=.05, signed=None, estimate=None, offset=0.):
    """Stratum means equally weighted by default; Satterthwaite t critical value."""
    arrays = [np.asarray(a,dtype=float) for a in arrays]
    if not arrays or any(x.ndim!=1 or not len(x) or not np.isfinite(x).all() for x in arrays):
        raise ValueError('Monte Carlo interval requires finite vectors on every contributing stratum')
    w = weights(arrays) if signed is None else np.asarray(signed,dtype=float)
    if len(w)!=len(arrays):
        raise ValueError('One MC weight per independent stratum is required')
    point = float(sum(z*x.mean() for z,x in zip(w,arrays)))+offset if estimate is None else float(estimate)
    sizes = np.array([len(x) for x in arrays])
    if min(sizes)<2:
        return dict(estimate=point,lo=None,hi=None,mcse=None,df=None,n=int(sum(sizes)),strata=len(sizes),level=1-alpha)
    vs = np.array([wi**2*x.var(ddof=1)/len(x) for wi,x in zip(w,arrays)])
    s = np.sqrt(vs.sum())
    df = vs.sum()**2/np.sum(vs**2/(sizes-1)) if s else np.inf
    margin = t.ppf(1-alpha/2,df)*s
    return dict(estimate=point,lo=float(point-margin),hi=float(point+margin),mcse=float(s),
                df=float(df) if np.isfinite(df) else None,n=int(sum(sizes)),strata=len(sizes),level=1-alpha)


def bounded(arrays, alpha, ranges, signed=None, certified=False, limits=None):
    """Hoeffding bound on a weighted sum of independent fixed-stratum means.

    ranges are widths, not maxima; paired overlap drops use range length 2.
    Non-primary t intervals become bounded intervals when variance collapses.
    """
    w = weights(arrays) if signed is None else np.asarray(signed,dtype=float)
    row = mc_interval(arrays,alpha,w)
    h = np.sqrt(.5*np.log(2/alpha)*sum((wi*ri)**2/len(x) for wi,ri,x in zip(w,ranges,arrays)))
    row['hoeffding_half_width'] = float(h)
    if certified or not row['mcse']:
        row.update(lo=row['estimate']-h,hi=row['estimate']+h,interval='hoeffding')
    else:
        row['interval']='stratified_t'
    if limits is not None:
        row.update(lo=max(row['lo'],limits[0]),hi=min(row['hi'],limits[1]))
    return row


def rmse_delta(x, y, signed=None, alpha=.05):
    """Paired RMSE(x)-RMSE(y), linearized on directly paired squared errors."""
    rx,ry = np.sqrt([mean(x),mean(y)])
    # A zero sample second moment has zero first-order contribution. Absolute
    # uncertainty for either term is available from its transformed MSE CI.
    inf = [(a/(2*rx) if rx>0 else np.zeros_like(a)) - (b/(2*ry) if ry>0 else np.zeros_like(b))
           for a,b in zip(x,y)]
    return mc_interval(inf,alpha,signed,estimate=rx-ry)


def independent_rmse_delta(x,y,alpha=.05):
    rx,ry=np.sqrt([mean(x),mean(y)])
    ux=[a/(2*rx) if rx>0 else np.zeros_like(a) for a in x]
    uy=[b/(2*ry) if ry>0 else np.zeros_like(b) for b in y]
    return mc_interval(ux+uy,alpha,np.r_[weights(ux),weights(uy,-1)],estimate=rx-ry)


def quantile(arrays, qs):
    x = np.concatenate(arrays)
    w = np.concatenate([np.full(len(a),1/(len(a)*len(arrays))) for a in arrays])
    order = np.argsort(x,kind='stable')
    return x[order[np.clip(np.searchsorted(np.cumsum(w[order]),qs),0,len(x)-1)]]


def primary_precision(sd,half_width,alt_gap,alpha=.025,power=.9):
    z=norm.ppf(1-alpha/2)
    return dict(n_half_width=int(np.ceil((z*sd/half_width)**2)),
                n_power=int(np.ceil(((z+norm.ppf(power))*sd/alt_gap)**2)),
                sd_conservative=float(sd), target_half_width=half_width,
                alt_distance_above_margin=alt_gap, alpha=alpha, marginal_power_target=power)


def threshold_interval(aa,bb,alpha=.05):
    """sqrt(mean(B)/mean(A)); paired delta MC interval on log scale, native cases only."""
    a,b=mean(aa),mean(bb)
    if min(a,b)<=0:
        return dict(estimate=None,lo=None,hi=None,n=sum(len(x) for x in aa),level=1-alpha,mean_A=a,mean_B=b)
    line=[.5*(y/b-x/a) for x,y in zip(aa,bb)]
    o=mc_interval(line,alpha,estimate=.5*np.log(b/a))
    return {**o,**{k:None if o[k] is None else float(np.exp(o[k])) for k in ('estimate','lo','hi')},
            'mean_A':a,'mean_B':b}


def power_hoeffding(contrast_n_or_sums,half_width=.08,margin=.20,alternative=.35,alpha=.025):
    """Independent and paired bounds based on sum of squared range-weight products."""
    widths=np.array(contrast_n_or_sums,dtype=float)
    if np.any(widths<=0):
        raise ValueError('Positive S=sum weights^2*range^2 required')
    radii=np.sqrt(.5*np.log(2/alpha)*widths)
    p_fail=np.exp(-2*np.maximum(alternative-margin-radii,0)**2/widths)
    return dict(half_widths=radii.tolist(),joint_power_lower=float(max(0,1-p_fail.sum())),
                max_target_half_width=half_width,margin=margin,alternative=alternative,alpha=alpha)


def adjudicate(row, margin):
    return 'exceeds' if row['lo']>margin else 'below' if row['hi']<margin else 'unresolved'


if __name__ == '__main__':
    # Direct hand computation with unequal stratum sizes and known t formula.
    a,b=np.array([0.,2.]),np.array([5.,7.,9.]); se=np.sqrt(.25*(2/2+4/3))
    row=mc_interval([a,b])
    np.testing.assert_allclose([row['estimate'],row['mcse']],[4.,se])
    row=mc_interval([a,b],signed=[1,-1]); assert row['estimate']==-6
    a=np.array([1.,2.,3.]); assert rmse_delta([a],[a])['estimate']==rmse_delta([a],[a])['mcse']==0
    o=bounded([np.zeros(100)],.025,[1],certified=True,limits=(0,1))
    assert o['lo']==0 and o['hi']>0 and o['interval']=='hoeffding'
    print('weighted means, paired RMSE and bounded-interval references: PASS')
