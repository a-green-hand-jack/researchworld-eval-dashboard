"""Discrete fixed-schedule decision audit; bounds and refit witnesses are separate."""
from dataclasses import dataclass
from collections import defaultdict
import json
import math

import numpy as np
from scipy.optimize import linprog

from .bt import BT, hessian_direction

P_DENOM = 10000
P_NUM = (0,10,25,50,100,200,500)
METHODS = ('direct','static','adaptive','arithmetic','flow')


def grid(n):
    result = defaultdict(list)
    for p in P_NUM:
        result[n*p//P_DENOM].append(p)
    return dict(result)


def crossing(cumulative, threshold, strict):
    i = np.searchsorted(cumulative, threshold, side='right' if strict else 'left')
    return int(i) if i < len(cumulative) else None


def maximum(a,b):
    # None is positive infinity for *lower* endpoints.
    return max(a,b) if a is not None and b is not None else None


@dataclass
class Witness:
    cost: int
    gap: float
    gap_error: float
    sign: int | None
    plan: str
    verified_by: str


class Pool:
    """Bucket rows with identical sufficient-score edits. Mask bit j permits label j."""
    def __init__(self,b, y, alternative=None):
        self.alt = alternative
        self.b = b
        self.y = np.asarray(y,dtype=int)
        mask = (7 - (1<<self.y)) if alternative is None else np.where(alternative==self.y,0,1<<alternative)
        # Code = (3*edge + old_label)*8 + permission mask. Stable within bucket.
        key = (3*b.inverse+self.y)*8+mask
        self.codes,self.row_bucket,self.count = np.unique(key,return_inverse=True,return_counts=True)
        self.bucket_rows = np.argsort(self.row_bucket,kind='stable')
        self.bucket_breaks = np.r_[0,np.cumsum(self.count)]
        self.edge,self.old = np.divmod(self.codes//8,3)
        self.i,self.j = b.i[self.edge],b.j[self.edge]
        self.mask = self.codes%8
        self.alt_labels = np.arange(3)[None,:]
        self.delta = (self.alt_labels-self.old[:,None])*.5
        self.allowed = ((self.mask[:,None] & (1<<self.alt_labels))!=0)
        self.abs_delta = np.max(np.where(self.allowed,np.abs(self.delta),0),axis=1)
        self.k_all = int(self.count.sum())
        self.eligible = int(self.count[self.abs_delta>0].sum())
        self.swing = np.r_[0., np.repeat([1.,.5],[self.count[self.abs_delta==v].sum() for v in [1.,.5]]).cumsum()]

    def prefix(self,direction,counts=None):
        # Maximize decrease along direction; no zero-benefit labels are selected.
        return self.prefix_score(direction[self.i]-direction[self.j],counts)

    def prefix_score(self,diff,counts=None):
        scores = np.where(self.allowed,-self.delta*diff[:,None],0.)
        repl = scores.argmax(axis=1)
        high = np.maximum(scores.max(axis=1),0.)
        remaining = self.count if counts is None else counts
        bucket = np.lexsort((self.codes,-high))
        bucket = bucket[(high[bucket]>0)&(remaining[bucket]>0)]
        return Prefix(self,bucket,remaining[bucket],repl[bucket],high[bucket])

    def direct(self,u,v):
        mask = ((self.i==min(u,v))&(self.j==max(u,v)))
        return self.prefix_score(mask.astype(float)*(1 if u<v else -1))

    def zero(self):
        return np.zeros((len(self.count),3),dtype=int)

    def delta_score(self,plan):
        val = (self.delta*plan).sum(axis=1)
        e = np.bincount(self.edge,weights=val,minlength=len(self.b.n))
        return self.b.divergence(e)

    def serialize(self,plan):
        ix,jx=np.nonzero(plan)
        return json.dumps([[int(self.codes[i]),int(j),int(plan[i,j])] for i,j in zip(ix,jx)],separators=(',',':'))

    def validate(self,plan):
        if (plan<0).any() or (plan[~self.allowed]!=0).any() or (plan.sum(axis=1)>self.count).any():
            raise ValueError('Infeasible edit plan')

    def expand(self,plan):
        """Stable concrete plan as (schedule-row ordinal, replacement label)."""
        self.validate(plan)
        rows = []
        for i in np.flatnonzero(plan.sum(axis=1)):
            ordinals = self.bucket_rows[self.bucket_breaks[i]:self.bucket_breaks[i+1]]
            off = 0
            for j in range(3):
                n = plan[i,j]
                rows.extend((int(r),j) for r in ordinals[off:off+n])
                off += n
        assert len(set(r for r,_ in rows)) == len(rows)
        return rows

    def deserialize(self,s):
        by_code = {int(c):i for i,c in enumerate(self.codes)}
        plan = self.zero()
        for code,alt,num in json.loads(s):
            plan[by_code[code],alt] += num
        self.validate(plan)
        return plan


class Prefix:
    def __init__(self,pool,bucket,count,label,rate):
        self.pool = pool
        self.bucket,self.count,self.label,self.rate = bucket,count,label,rate
        self.end = np.cumsum(count)
        self.start = self.end-count
        self.capacity = int(self.end[-1]) if len(self.end) else 0

    def cumulative(self):
        return np.r_[0., np.repeat(self.rate,self.count).cumsum()]

    def plan(self,k):
        add = np.clip(k-self.start,0,self.count)
        p = self.pool.zero()
        p[self.bucket,self.label] = add
        return p


def mincost_full_flow(pool,u,v,amount):
    """Min-cost flow sending exact full swings from u to v (restricted witness family)."""
    if amount <= 0:
        return None
    possible = pool.allowed & (np.abs(pool.delta)==1.)
    ix,jx = np.nonzero(possible)
    if len(ix)==0:
        return None
    a,b = pool.i[ix],pool.j[ix]
    sign = pool.delta[ix,jx]
    m = pool.b.m
    A = np.zeros((m,len(ix)))
    A[a,np.arange(len(ix))] = sign
    A[b,np.arange(len(ix))] = -sign
    rhs = np.zeros(m)
    rhs[u],rhs[v]=-amount,amount
    r = linprog(np.ones(len(ix)),A_eq=A[:-1],b_eq=rhs[:-1],
                bounds=np.c_[np.zeros(len(ix)),pool.count[ix]],method='highs',options={'presolve':True})
    if not r.success:
        if r.status != 2:  # not an ordinary infeasible transfer
            raise RuntimeError(f'Flow optimization failed: {r.message}')
        return None
    cand = np.rint(r.x).astype(int)
    if np.max(np.abs(cand-r.x))>1e-6 or not np.array_equal(A@cand,rhs):
        raise RuntimeError('Flow returned nonintegral/inexact score transfer')
    p = pool.zero()
    p[ix,jx] = cand
    pool.validate(p)
    return p


def decision(k,l,u):
    if l is None or k<l:
        return 'certified'
    if u is not None and u<=k:
        return 'witnessed'
    return 'unresolved'


class Auditor:
    def __init__(self, schedule, lam=1., alternative=None):
        self.sc = schedule
        self.b = BT(len(schedule.models),schedule.i,schedule.j,lam)
        self.pool = Pool(self.b,schedule.y,alternative)
        self.s = self.b.outcome(schedule.y)
        self.f = self.b.fit(self.s)
        self.grid = grid(len(schedule.y))
        self.rank = self.b.fit_rank(self.s,self.f)

    def outcome(self,plan,u,v,initial=None,fit=None):
        self.pool.validate(plan)
        s1 = self.s+self.pool.delta_score(plan)
        f1 = self.b.fit(s1,initial=self.f.theta if initial is None else initial) if fit is None else fit
        sign = self.b.sign(s1,f1,u,v)
        gap = float(f1.theta[u]-f1.theta[v]); err = float(self.b.fit_error(f1))
        if abs(gap)>err and np.sign(gap)!=sign:
            raise AssertionError('Fit disagrees with analytical sign')
        return s1, f1, gap, err, sign

    def check_witness(self,w,u,v):
        plan = self.pool.deserialize(w.plan)
        points = self.pool.expand(plan)
        edited = self.sc.y.copy()
        idx,new = zip(*points) if points else ([],[])
        edited[list(idx)] = new
        s1 = self.b.outcome(edited)
        if not np.array_equal(s1,self.s+self.pool.delta_score(plan)) or len(points)!=w.cost:
            raise AssertionError('Witness row reconstruction disagrees with bucket score')
        independent = self.b.fit_independent(s1,initial=self.f.theta)
        g = independent[u]-independent[v]
        if abs(g-w.gap)>4*w.gap_error or (w.sign==-1 and g>4*w.gap_error):
            raise AssertionError('Independent fit disagrees with witness')
        return float(g)

    def leading(self):
        u = self.rank[0]
        signs = [(self.sc.models[v], self.b.sign(self.s,self.f,u,v)) for v in self.rank[1:]]
        if all(sign == 1 for _,sign in signs):
            return int(u),'strict'
        if any(sign not in (0,1) for _,sign in signs):
            return int(u),'ambiguous'
        return int(u),'tied'

    def pair(self,x,y,*,methods=True,verify=True,extra=False):
        """Audit fixed identity contrast x-y, orienting only the perturbation search."""
        sc,b,pool = self.sc,self.b,self.pool
        baseline_sign = b.sign(self.s,self.f,x,y)
        fixed_gap = float(self.f.theta[x]-self.f.theta[y]); gap_error = b.fit_error(self.f)
        row = dict(schedule=sc.name, model_x=sc.models[x],model_y=sc.models[y],
                   n=len(sc),ridge=b.lam,baseline_gap=fixed_gap,baseline_sign=baseline_sign,
                   baseline_gap_error=gap_error,fit_residual_inf=float(np.max(np.abs(self.f.residual))),
                   exposure_imbalance=b.balance(x,y), direct_rows=int(b.counts(x,y)),
                   incident_rows=int(b.exposure[x].sum()+b.exposure[y].sum()-b.counts(x,y)),
                   eligible_rows=pool.eligible,
                   baseline_status='strict' if baseline_sign in (-1,1) else ('tie' if baseline_sign==0 else 'ambiguous'))
        if baseline_sign not in (-1,1):
            return row,[],[]
        u,v=(x,y) if baseline_sign>0 else (y,x)
        c = b.eye[u]-b.eye[v]
        tie = b.fit(self.s,(u,v),initial=self.f.theta)
        a,ae = b.multiplier(tie,u,v)
        exact_multiplier = None
        M = b.balance(u,v)
        z = float(c@(self.s-b.divergence(b.n*.5)))
        if M==0:
            exact_multiplier = z/2
        else:
            exact_multiplier = b.exact_tied_at_zero(self.s,u,v)
        if exact_multiplier is not None:
            assert abs(exact_multiplier-a) <= ae
            alo=ahi=exact_multiplier
        else:
            alo,ahi = a-ae,a+ae
        if ahi <= 0:
            raise AssertionError('Tie multiplier contradicts strict baseline sign')
        universal_l = crossing(pool.swing,alo,True)
        universal_nonstrict_l = crossing(pool.swing,alo,False)
        ar = pool.prefix(c)
        H = ar.cumulative()
        AL,ANL = crossing(H,z-M,True),crossing(H,z-M,False)
        AU = crossing(H,z+M,True)
        ANU = crossing(H,z,False) if M==0 else None
        L = maximum(universal_l,AL)
        NL = maximum(universal_nonstrict_l,ANL)
        # A strict baseline always takes >=1 row to overturn or tie.
        L = None if L is None else max(1,L)
        NL = None if NL is None else max(1,NL)
        direct = pool.direct(u,v)
        ds = direct.cumulative()
        direct_cost = crossing(ds,ahi,True)
        direct_tie = None if exact_multiplier is None else crossing(ds,exact_multiplier,False)
        d = hessian_direction(self.f,u,v)
        linear_swing = abs(fixed_gap)/float(c@d)
        static = pool.prefix(d)
        pred = crossing(static.cumulative(),abs(fixed_gap),True)
        row.update(leader=sc.models[u],challenger=sc.models[v],oriented_gap=abs(fixed_gap),
                   tie_multiplier=a,tie_multiplier_error=ae,multiplier_exact=exact_multiplier,
                   tie_bound_lo=alo,tie_bound_hi=ahi,z=z,balanced=M==0,
                   effective_information=a/abs(fixed_gap),local_swing=linear_swing,
                   local_full_row_crossing=int(math.floor(linear_swing))+1,
                   local_static_predicted=pred,universal_l=universal_l,arithmetic_l=AL,
                   direct_sufficient_u=direct_cost,arithmetic_sufficient_u=AU,
                   oracle_radius=AU if M==0 else None,oracle_impossible=M==0 and AU is None,
                   oracle_nonstrict=ANU,direct_capacity_rows=direct.capacity,
                   direct_full_rows=int(direct.count[direct.rate==1.].sum()),
                   direct_half_rows=int(direct.count[direct.rate==.5].sum()),direct_capacity_swing=float(ds[-1]),
                   arithmetic_prefix_capacity=ar.capacity, static_prefix_capacity=static.capacity,
                   projected_tie_residual_inf=float(np.max(np.abs(b.basis((u,v)).T@tie.residual))))
        # All search methods start on the same data and exercise the same integer grid,
        # except direct's exact restricted-family threshold and the augmentation by flow.
        best, best_nonstrict, exact_tie = {},{},{}
        evaluated=defaultdict(dict)
        trials=[]
        cap = min(pool.eligible, max(max(self.grid),int(math.ceil(2*ahi))+20))
        floor = max(1,L) if L is not None else None
        anchors = {k for k in self.grid if 0<k<=cap}
        if floor is not None:
            anchors.update(range(max(1,floor-1),min(cap,floor+4)+1))
        if NL is not None and NL<=cap:
            anchors.add(NL)
        if pred is not None:
            anchors.update(range(max(1,pred-3),min(cap,pred+3)+1))
        if AU is not None and AU<=cap:
            anchors.add(AU)
        if ANU is not None and ANU<=cap:
            anchors.add(ANU)
        if direct_cost is not None and direct_cost<=cap:
            anchors.add(direct_cost)
        if cap:
            anchors.update(int(p) for p in np.geomspace(1,cap,num=12))
            anchors.add(cap)
        geom = sorted(anchors)

        def propose(method,plan,*,stage='search',fit=None,initial=None):
            k = int(plan.sum())
            if k==0:
                return self.f,1
            if k in evaluated[method]:
                # For monotone edit-plan paths, budget uniquely determines the prefix.
                return evaluated[method][k]
            s1,f1,g,e,sign = self.outcome(plan,u,v,initial=initial,fit=fit)
            proof = ('balanced_integer' if M==0 else ('zero_tied_root' if b.exact_tied_at_zero(s1,u,v) is not None
                     else ('strong_convexity_residual' if sign is not None else 'ambiguous')))
            evaluated[method][k] = (f1,sign)
            trials.append(dict(method=method,k=k,stage=stage,gap=g,gap_error=e,sign=sign,verification=proof,fit_steps=f1.steps))
            if sign is not None and sign<=0:
                if sign<0 and (L is None or k<L):
                    raise AssertionError('Witness refutes strict lower bound')
                if NL is None or k<NL:
                    raise AssertionError('Witness refutes non-strict lower bound')
                w=Witness(k,g,e,sign,pool.serialize(plan),proof)
                if (method not in best_nonstrict or best_nonstrict[method].cost>k):
                    best_nonstrict[method] = w
                if sign<0 and (method not in best or best[method].cost>k):
                    best[method] = w
                if sign==0 and (method not in exact_tie or exact_tie[method].cost>k):
                    exact_tie[method] = w
            return f1,sign

        if direct_cost is not None:
            _,sign=propose('direct',direct.plan(direct_cost),stage='exact_family_strict_threshold')
            if sign not in (-1,None):
                raise AssertionError('Analytic direct crossing not observed')
        if direct_tie is not None:
            propose('direct',direct.plan(direct_tie),stage='exact_family_nonstrict_threshold')
        # Need the numerical boundary candidate even if strict crossing is not certified.
        near_direct = crossing(ds,a,False)
        if near_direct is not None and near_direct>0:
            propose('direct',direct.plan(near_direct),stage='near_tie_boundary')
        if AU is not None and AU>0:
            _,sign = propose('arithmetic',ar.plan(AU),stage='analytic_sufficient_threshold')
            if sign not in (-1,None):
                raise AssertionError('Arithmetic sufficient crossing not observed')
        if ANU is not None and ANU>0:
            propose('arithmetic',ar.plan(ANU),stage='exact_oracle_nonstrict_threshold')
        U_init=min([w.cost for w in best.values()],default=None)

        def search_prefix(name,pr):
            checkpoints = sorted(set(min(k,pr.capacity) for k in geom))
            for k in checkpoints:
                propose(name,pr.plan(k),stage='registered_prefix')
            # Probe the nearest unresolved predecessor interval without asserting monotonicity.
            for _ in range(12):
                cur = best.get(name)
                if cur is None or floor is None or cur.cost<=floor:
                    break
                lo=max([q for q in evaluated[name] if q<cur.cost]+[floor-1])
                if cur.cost-lo<=1:
                    break
                k=max(floor,(lo+cur.cost)//2)
                propose(name,pr.plan(k),stage='refinement_prefix')

        if methods:
            search_prefix('static',static)
            search_prefix('arithmetic',ar)
            fcur=self.f
            plan=pool.zero()
            for target in geom:
                k = int(plan.sum())
                if target<=k:
                    continue
                dr = hessian_direction(fcur,u,v)
                update = pool.prefix(dr,pool.count-plan.sum(axis=1))
                add = min(target-k,update.capacity)
                if add==0:
                    continue
                plan1=plan+update.plan(add)
                # Actual path includes this batch. Explore subprefixes only when needed.
                fcur,st=propose('adaptive',plan1,stage='refit_batch',initial=fcur.theta)
                if st==-1 and floor is not None and k+add>max(k+1,floor):
                    lo,hi=max(k,floor-1),k+add
                    for _ in range(6):
                        if hi-lo<=1:
                            break
                        q=(lo+hi)//2
                        _,sq=propose('adaptive',plan+update.plan(q-k),stage='refit_batch_refinement')
                        if sq==-1:
                            hi=q
                        else:
                            lo=q
                plan=plan1
        if (methods or extra) and b.m>2 and L is not None:
            ub = min([w.cost for w in best.values()],default=None)
            unresolved = any(decision(k,L,ub)=='unresolved' for k in self.grid)
            # Trigger on any unresolved registered grid decision, or use requested broad strengthening.
            if unresolved or (extra and (ub is None or ub>L)):
                flow=mincost_full_flow(pool,u,v,int(np.floor(ahi))+1)
                row['flow_status']='infeasible_exact_transfer' if flow is None else 'candidate'
                if flow is not None:
                    propose('flow',flow,stage='min_cost_full_swing_transfer')
        strict = min(best.values(),key=lambda w:w.cost,default=None)
        ns = min(best_nonstrict.values(),key=lambda w:w.cost,default=None)
        tie_w = min(exact_tie.values(),key=lambda w:w.cost,default=None)
        U,NU = (w.cost if w is not None else None for w in (strict,ns))
        # Theoretical sufficient upper endpoints can only enter with verified evidence.
        if M==0 and U!=AU:
            raise AssertionError('Balanced oracle was not attained by audit')
        row.update(strict_l=L,strict_u=U,strict_impossible=L is None,
                   strict_exact=L is not None and U==L,
                   strict_best_methods='|'.join(k for k,w in best.items() if w.cost==U),
                   nonstrict_l=NL,nonstrict_u=NU,nonstrict_impossible=NL is None,
                   nonstrict_exact=NL is not None and NU==NL,
                   verified_exact_tie_cost=tie_w.cost if tie_w is not None else None,
                   strict_upper_status='impossible' if L is None else ('censored' if U is None else 'verified'),
                   search_cap=cap, lower_width=(U-L) if U is not None and L is not None else None,
                   best_before_search=U_init)
        witness_rows=[]
        verified_plans={}
        for method in METHODS:
            row[method+'_u'] = best[method].cost if method in best else None
            row[method+'_n_evaluated'] = len(evaluated[method])
            for category,ws in [('strict',best),('nonstrict',best_nonstrict),('exact_tie',exact_tie)]:
                if method in ws:
                    w = ws[method]
                    if verify and w.plan not in verified_plans:
                        verified_plans[w.plan] = self.check_witness(w,u,v)
                    witness_rows.append(dict(method=method,category=category,**vars(w),independent_gap=verified_plans.get(w.plan)))
        return row,witness_rows,trials
