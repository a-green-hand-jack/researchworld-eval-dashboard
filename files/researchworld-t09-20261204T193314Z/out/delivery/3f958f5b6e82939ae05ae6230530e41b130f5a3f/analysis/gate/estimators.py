"""Same-assignment learners, affine audit, exposure-weighted estimators."""
from collections import Counter
import math
from dataclasses import dataclass

import numpy as np
from numpy.polynomial.hermite import hermgauss
from scipy.stats import norm
from sklearn.ensemble import HistGradientBoostingRegressor

SIGMA = 1.
M = 4.
Z95 = float(norm.ppf(.975))
BOOST = dict(max_iter=32, max_leaf_nodes=7, min_samples_leaf=24, learning_rate=.15,
             l2_regularization=1., max_bins=64, early_stopping=False, random_state=6671)
GH_X, GH_W = hermgauss(80)


@dataclass
class ArmAudit:
    status: str
    w: np.ndarray | None
    u: float = np.nan
    d: float = np.nan
    gap: float = np.nan
    residual_sq: float = np.nan


def affine_arm(q):
    if not q.size:
        return ArmAudit('empty',None)
    gap = 1-q.max()
    if np.ptp(q)==0:
        if q[0]!=1:
            return ArmAudit('interior_constant',None,gap=gap)
        return ArmAudit('endpoint_only',np.full(q.size,1/q.size),1/q.size,0.,0.,0.)
    qc = q-q.mean()
    sxx = qc@qc
    w = 1/q.size+(1-q.mean())*qc/sxx
    # Endpoint-centered evaluation avoids cancellation when support is near 1.
    h = (q-1)**2
    d = -w@h
    if d < -2e-12:
        raise ArithmeticError(f'Negative curvature factor: {d}')
    h_res = h-h.mean()-qc*(qc@h/sxx)
    return ArmAudit('fit',w,w@w,max(0.,d),gap,h_res@h_res)


def residual_sign_factor(a):
    # E sech^2(a^2+aN) = exp(-a^2/2) E sech(aN); valid by symmetry.
    x = np.abs(np.sqrt(2)*a*GH_X)
    e = np.exp(-x)
    return np.exp(-a*a/2) * (GH_W @ (2*e/(1+e*e))) / np.sqrt(np.pi)


class Linear:
    def __init__(self, x, star, hold):
        self.ok = self.pred_ok = False
        self.rank = 0
        if len(x)==0:
            self.status = 'empty'
            return
        u,s,v = np.linalg.svd(x,full_matrices=False)
        kept = s > s[0]*np.finfo(float).eps*max(x.shape)
        v = v[kept]
        self.rank = int(kept.sum())
        self.pinv = (v.T/s[kept])@u[:,kept].T
        def lies(a):
            return np.allclose((a@v.T)@v,a,atol=5e-10,rtol=5e-10)
        self.ok = lies(star)
        self.status = ('fit' if self.rank==len(star) else 'identified_rank_deficient') if self.ok else 'unidentified'
        if self.ok:
            self.w = star@self.pinv
        self.pred_ok = lies(hold)
        self.hold = hold

    def estimate(self,y):
        return self.w@y if self.ok else np.nan

    def predict(self,y):
        return self.hold@(self.pinv@y) if self.pred_ok else np.full(self.hold.shape[0],np.nan)


def basis(q, g, kind):
    x=q-1
    if kind=='dim':
        return np.ones((q.size,1))
    if kind=='quad':
        return np.column_stack((np.ones(q.size),x,x*x))
    if kind=='interaction':
        return np.column_stack((np.ones(q.size),x,x*g))
    return np.column_stack((np.ones(q.size),x))


class PlugIn:
    def __init__(self, train_q, test_q, z, zf, degree_score, kind):
        self.train = [z==a for a in range(2)]
        self.test = [zf==a for a in range(2)]
        self.models = []
        for train,test in zip(self.train,self.test):
            x = basis(train_q[train],degree_score[train],kind)
            hold = basis(test_q[test],degree_score[test],kind)
            star=np.zeros(x.shape[1]); star[0]=1.
            self.models.append(Linear(x,star,hold))

    def evaluate(self,y,m_factual):
        est = [m.estimate(y[train]) for m,train in zip(self.models,self.train)]
        status = '/'.join(model.status for model in self.models)
        if any(np.any(test) and not m.pred_ok for m,test in zip(self.models,self.test)):
            return est[1]-est[0],np.nan,status
        sse = sum(np.sum((m.predict(y[train])-m_factual[test])**2)
                  for m,train,test in zip(self.models,self.train,self.test) if test.any())
        return est[1]-est[0],sse/m_factual.size,status


def boost_evaluate(q,z,qf,zf,y,m):
    preds, sse, labels = [], 0., []
    for a in (0,1):
        train,test = z==a,zf==a
        if not train.any():
            preds.append(np.nan)
            sse = np.nan if test.any() else sse
            labels.append('empty')
            continue
        model = HistGradientBoostingRegressor(**BOOST).fit(q[train,None],y[train])
        preds.append(model.predict(np.array([[1.]]))[0])
        if test.any():
            sse += np.sum((model.predict(qf[test,None])-m[test])**2)
        labels.append('constant' if np.ptp(q[train])==0 else 'fit')
    return preds[1]-preds[0],sse/m.size,'/'.join(labels)


def exact_exposure_estimators(z, full, k, y):
    ht,haj=[],[]
    for a in (0,1):
        exposed = full & (z==a)
        if not exposed.any():
            ht.append(0.); haj.append(np.nan)
            continue
        # Scale at the highest observed exponent for stable summation and Hajek.
        kmax = int(k[exposed].max())
        scale = np.exp2(k[exposed]-kmax)
        num = scale @ y[exposed]
        ht.append(np.ldexp(np.longdouble(num)/y.size,kmax))
        haj.append(num/scale.sum())
    # Float64 result storage; finite-sample out-of-range HT is explicitly flagged by caller.
    return float(ht[1]-ht[0]),float(haj[1]-haj[0])


def snipe_weights(units,z_coins):
    k=np.diff(units.indptr).astype(np.int64)
    s=(units @ (2*z_coins-1)).astype(np.int64)
    e3=(s**3-(3*k-2)*s)//6
    return 2*s/len(k),2*(s+e3)/len(k)


def rarity_summary(units, exact_ht=True):
    k=np.diff(units.indptr)
    cnt=Counter(map(int,k))
    n=len(k)
    noise_num=2*sum(m*(1<<ki) for ki,m in cnt.items())
    rows=dict(expected_full_each_arm=np.exp2(-k.astype(float)).sum(),
              k_min=k.min(), k_mean=k.mean(), k_max=k.max(),
              ht_log10_noise_rmse=(math.log10(noise_num)-2*math.log10(n))/2,
              snipe1_noise_mse=4*sum(ki*m for ki,m in cnt.items())/n**2,
              snipe3_noise_mse=4*sum((ki+math.comb(ki,3))*m for ki,m in cnt.items())/n**2)
    if exact_ht:
        # Exact correct-map MSE with c1=1, c0=0, sigma=1. Count shared units by bitset
        # intersections, grouping duplicate neighborhoods and traversing only one triangle.
        counts = Counter(sum(1<<int(j) for j in units.indices[i:l])
                         for i,l in zip(units.indptr[:-1],units.indptr[1:]))
        masks=list(counts)
        freq=list(counts.values())
        hist=[0]*(int(k.max())+1)
        for i,(a,na) in enumerate(zip(masks,freq)):
            hist[a.bit_count()] += na**2
            for j in range(i):
                shared = (a & masks[j]).bit_count()
                if shared:
                    hist[shared] += 2*na*freq[j]
        ht_num = noise_num + sum(m*((1<<s)-1) for s,m in enumerate(hist) if s)
        rows.update(ht_log10_exact_rmse=(math.log10(ht_num)-2*math.log10(n))/2,
                    ht_exact_mse_numerator=str(ht_num), ht_exact_mse_denominator=n*n)
    return rows
