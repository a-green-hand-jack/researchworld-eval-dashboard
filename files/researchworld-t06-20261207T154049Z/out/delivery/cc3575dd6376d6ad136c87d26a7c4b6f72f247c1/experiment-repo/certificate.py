"""Uniform all-edit bounds and equal-cap finite witness rules for a target pair."""
import math
from time import perf_counter

import numpy as np
from scipy.linalg import cho_factor, cho_solve, LinAlgError
from scipy.special import expit

from boards import digest
from bt import EPS, ROOT2


class TopMass:
    """At most m, allowing zero impact; maximize over bounded categories."""
    def __init__(self, score, caps):
        values, counts = np.ravel(score), np.ravel(caps)
        sub = (counts > 0) & (values > 0)
        values, counts = values[sub], counts[sub]
        order = np.argsort(-values, kind='stable')
        self.score = np.concatenate([values[order], [0.]])
        self.count = np.concatenate([[0], np.cumsum(counts[order])])
        self.mass = np.concatenate([[0.], np.cumsum(values[order]*counts[order])])

    def __call__(self, m):
        i = np.searchsorted(self.count,m,side='right')-1
        return float(self.mass[i] + self.score[i]*(m-self.count[i]))


def gains(q):
    # q * Δ y, for clean or profile influence. Ties choose the better resolution.
    return np.column_stack((q,.5*np.abs(q),-q))


class Greedy:
    """Fixed candidate rule; break exactly equal float proxy scores by record ID."""
    def __init__(self, board, q, allowed=None):
        self.board = board
        self.q = q
        s = gains(q).reshape(-1)[board.cat]
        ix = np.flatnonzero((s > 0) if allowed is None else ((s > 0) & allowed[board.rr]))
        self.order = ix[np.argsort(-s[ix], kind='stable')]
        e = board.rr[self.order]
        yy = board.yy2[self.order]
        self.new2 = np.where(yy == 1, 2*(q[e] > 0), 2-yy)
        self.total = np.concatenate([[0.], np.cumsum(s[self.order])])

    def get(self, m):
        ix = self.order[:m]
        return ix,self.new2[:m],float(self.total[len(ix)])


class Pair:
    def __init__(self, board, i, j):
        start = perf_counter()
        self.B, self.i, self.j = board, i, j
        d = board.design
        self.qc, self.c = board.influence(i,j)
        self.clean_rule = Greedy(board,self.qc)
        self.direct_edge = np.abs(d.logits(self.c)) == 2
        self.direct_q = -.5*d.logits(self.c)
        direct_caps = board.caps[self.direct_edge]
        direct_harmful = (gains(self.direct_q)[self.direct_edge]>0) & (direct_caps>0)
        self.direct_decisive = int((direct_harmful[:,[0,2]]*direct_caps[:,[0,2]]).sum())
        self.direct_ties = int((direct_harmful[:,1]*direct_caps[:,1]).sum())
        self.direct_rule = Greedy(board,self.direct_q,self.direct_edge)
        # Maximum principle: favorable incident edits have impact <= 0; all other
        # decisive edits <= 1, all ties <= 1/2. Optimize with distinct row capacities.
        dc = d.logits(self.c)
        gx = np.column_stack((dc<=0, np.full(len(dc),.5), dc>=0))
        self.G = TopMass(gx,board.caps)
        shadow, ids = d.collapsed(i,j)
        from_clean = board.clean.theta.copy()
        from_clean[i] = from_clean[j] = (from_clean[i]+from_clean[j])/2
        theta0 = np.bincount(ids,weights=from_clean)/shadow.weights
        self.tied = shadow.fit(board.n,board.w,start=theta0)
        self.theta = self.tied.theta[ids]  # Enforce exact tied coordinates in binary64.
        self.z = d.logits(self.theta)
        self.H = d.hess_at_z(board.n,self.z)
        g = d.grad_at_z(self.theta,board.n,board.w,self.z)
        self.center = float(self.c @ g / 2)
        rt = g-self.center*self.c
        self.grad_pad = d.round_grad(board.n,self.theta)
        self.global_pad = float(np.sum(np.abs(rt-rt.mean()))/2 +
                                (1+math.sqrt(len(rt)))*self.grad_pad)
        self.failed = None
        self.v_err = self.a_pad = self.local_a = self.nv = self.b0 = self.rho = None
        self.profile_rule = None
        if self.tied.status == 'ok':
            try:
                self._local(shadow,ids,g,rt)
            except (LinAlgError, ValueError, FloatingPointError) as e:
                self.failed = f'{type(e).__name__}:{e}'
        else:
            self.failed = self.tied.status
        self.seconds = perf_counter()-start

    def _local(self, shadow, ids, g, rt):
        B,d = self.B,self.B.design
        h = cho_solve(cho_factor(self.H,lower=True),self.c)
        hn = float(np.linalg.norm(h))
        # Solve residual + arithmetic cushion; lambda lower bounds every full
        # Hessian eigenvalue. This bounds the error of the h and v approximations.
        Herr = 128*EPS*(float(np.sum(B.n))+d.ridge+1)
        herr = (np.linalg.norm(self.H@h-self.c) + Herr*hn + 16*EPS)/d.ridge
        denom = float(self.c@h)
        hlo = denom - ROOT2*herr - 16*EPS*(1+abs(denom))
        if not np.isfinite(hlo) or hlo <= 0:
            raise ValueError('inverse-Hessian contrast denominator not safely positive')
        v = h/denom
        self.v_err = float((herr + ROOT2*herr*np.linalg.norm(v))/hlo +
                           32*EPS*(1+np.linalg.norm(v)))
        self.nv = float(1/math.sqrt(hlo))
        self.local_a = float(g@v)
        self.a_pad = float(np.linalg.norm(g)*self.v_err +
                           self.grad_pad*(self.v_err+np.linalg.norm(v)) + 128*EPS*(1+abs(self.local_a)))
        # Roundoff on projected inverse certified conservatively by solve residual
        # with ridge floor and a floating arithmetic cushion; s_a=s_b is exact zero.
        M = shadow.hess_at_z(B.n,self.z)
        Q = np.zeros((len(M),len(B.edges)))
        sa,sb = ids[d.a],ids[d.b]
        ri = np.arange(len(B.edges))
        Q[sa,ri] += 1
        Q[sb,ri] -= 1
        gr = np.bincount(ids,weights=rt,minlength=len(M))
        Q = np.column_stack((Q,gr))
        X = cho_solve(cho_factor(M,lower=True),Q)
        residual = np.linalg.norm(M@X-Q,axis=0)
        # Conservative full-coordinate projector and merged-coordinate gradient padding.
        qpad = np.zeros(Q.shape[1])
        qpad[-1] = 4*self.grad_pad
        qn = np.linalg.norm(Q,axis=0)
        xn = np.linalg.norm(X,axis=0)
        lam = d.ridge
        err = (residual + 4*Herr*xn + qpad)/lam
        ell2 = (Q*X).sum(axis=0) + qn*err + qpad*(xn+err) + 128*EPS*(qn*xn+EPS)
        lengths = np.sqrt(np.maximum(0.,ell2))
        self.ell = np.where(sa == sb, 0., lengths[:-1])
        self.b0 = float(lengths[-1])
        self.rho = float(max(self.ell,default=0.))
        self.qv = -d.logits(v)
        if not (np.all(np.isfinite(self.qv)) and np.isfinite(self.b0) and np.isfinite(self.rho)):
            raise ValueError('nonfinite local certificate')
        self.profile_rule = Greedy(B,self.qv)
        magnitude = np.array([1.,.5,1.])
        self.S = TopMass(gains(self.qv)+(ROOT2*self.v_err+16*EPS)*magnitude,B.caps)
        self.mass_B = TopMass(self.ell[:,None]*magnitude,B.caps)

    def info(self):
        B = self.B
        return dict(target=[B.ids[self.i],B.ids[self.j]],
                    clean_gap=float(B.clean.theta[self.i]-B.clean.theta[self.j]),
                    clean_gap_guard=B.guard(B.clean), clean_sign=B.sign(B.clean,B.n,B.w,self.i,self.j),
                    tie_profile_derivative=self.center, tie_profile_guard=self.global_pad,
                    direct_decisive=self.direct_decisive,direct_ties=self.direct_ties,
                    projected_rho=self.rho, projected_residual=self.b0, normalized_direction_error=self.v_err,
                    tie_fit=self.tied.receipt(), local_failure=self.failed)

    def bounds(self,m):
        # The global endpoint is valid at any feasible tied point, even if the
        # tied optimizer stopped early. The local endpoint also incorporates r_T.
        mass = self.G(m)
        arithmetic = 128*EPS*(1+self.B.N+m+abs(self.center))
        glob = self.center + self.global_pad + mass + arithmetic
        local = directional = radius = S = rhoB = None
        if self.profile_rule is not None:
            S = self.S(m) + arithmetic
            B = self.b0 + self.mass_B(m)*(1+32*EPS*(len(self.B.edges)+1))
            rho = self.rho
            rhoB = float(rho*B)
            # Keep an arithmetic cushion away from the singular radius.
            if rhoB < 1.-1e-10:
                radius = -math.log1p(-rhoB)/rho if rho else B
                q = rho*radius
                norm_rem = max(0.,math.expm1(q)-q)/rho if rho else 0.
                local = float(self.local_a+self.a_pad + S + self.nv*norm_rem + arithmetic)
                widths = self.ell*radius
                t = np.array([-widths, widths, np.clip(-2*self.z,-widths,widths)])
                p = expit(self.z)
                dp = p*expit(-self.z)
                rem = expit(self.z+t)-p-dp*t
                rq = ROOT2*self.v_err + 16*EPS*(1+np.abs(self.qv))
                # Maximize again for each of the two limits on v^T x; the signed
                # extrema of each scalar remainder occur at the same four points.
                hi = np.maximum(((-self.qv)[None,:]+rq)*rem, ((-self.qv)[None,:]-rq)*rem)
                rr = float(np.dot(self.B.n,np.maximum(0.,hi.max(axis=0))))
                rp = 128*EPS*(1+np.sum(self.B.n*(1.+widths)*(1.+np.abs(self.qv)+rq)))
                directional = float(self.local_a+self.a_pad + S + rr + rp + arithmetic)
        all_bounds = {'global':float(glob),'local_norm':local,'local_directional':directional}
        src = min((k for k in all_bounds if all_bounds[k] is not None),key=all_bounds.get)
        ub = all_bounds[src]
        strict = ub < 0.
        # Exact two-entrant profile derivative (tied scores both zero). 2*w-n
        # is integer, so this also classifies exactly zero (ties are not overtakes).
        exact = None
        if len(self.B.ids) == 2:
            exact = float((self.c[0])*(self.B.n[0]/2-self.B.w[0]) +
                          min(m,self.direct_decisive) + .5*min(max(0,m-self.direct_decisive),self.direct_ties))
            if exact <= ub:
                src,ub,strict = 'two_entrant_exact',exact,exact<0.
        return dict(bounds=all_bounds, best_bound=ub,bound_source=src, global_edit_mass=mass,
                    local_proxy_upper=S, local_rhoB=rhoB,local_radius=radius,
                    exact_two_entrant_upper=exact, certified_non_overtake=bool(ub <= 0) if src == 'two_entrant_exact' else strict,
                    certified_strict_lead=strict)

    def refit(self, m, arm, rule, start_theta=None):
        t = perf_counter()
        B, d = self.B,self.B.design
        if rule is None:
            return dict(arm=arm,status='candidate_unavailable',refits=0,spent=None), perf_counter()-t, None, None
        ix, new2, proxy = rule.get(m)
        w = B.replacements(ix,new2)
        fit = d.fit(B.n,w,B.clean.theta if start_theta is None else start_theta)
        g = float(fit.theta[self.i]-fit.theta[self.j])
        sign = B.sign(fit,B.n,w,self.i,self.j)
        touch = (np.abs(self.c[d.a[B.rr[ix]]])+np.abs(self.c[d.b[B.rr[ix]]])).astype(int)
        counts = np.bincount(touch,minlength=3)
        positions = [(int(k),int(v)) for k,v in zip(ix,new2,strict=True)]
        record_hash = digest(sorted([(B.rows[k].id,v) for k,v in positions]))
        record = dict(arm=arm,status=sign,cap=m,spent=len(ix),proxy=proxy,actual_gap=g,
                      gap_guard=B.guard(fit), fit=fit.receipt(), fit_theta=fit.theta.tolist(), refits=1,
                      incidence=dict(neither=int(counts[0]),one=int(counts[1]),both=int(counts[2])),
                      edits=positions, edit_ids_sha256=record_hash)
        if arm == 'direct':
            val = self.center + proxy
            err = self.global_pad + 128*EPS*(1+B.N+m+abs(val))
            record.update(direct_optimum_profile=float(val), direct_profile_guard=float(err),
                          direct_non_overtake=bool((val+err<0) or (len(B.ids)==2 and self.bounds(m)['exact_two_entrant_upper']<=0)))
        return record,perf_counter()-t,fit,w

    def run(self,m):
        row = dict(**self.info(), cap=m, direct_rich=(m>0 and self.direct_decisive >= m), **self.bounds(m))
        arms = [('clean',self.clean_rule),('profile',self.profile_rule),('direct',self.direct_rule)]
        stage_time = {}
        row['arms'] = {}
        for name,rule in arms:
            r,s,_,_ = self.refit(m,name,rule)
            stage_time[name] = s
            row['arms'][name] = r
        row['adaptive'] = []
        if row['certified_non_overtake'] and any(r['status']=='strict_overtake' for r in row['arms'].values()):
            raise AssertionError('certified non-overtake contradicted by refit')
        return row,stage_time

    def strengthen(self,m,row,extra_cap):
        """One strengthened arm, seeded by the best fixed fit; <=extra_cap refits."""
        B,d = self.B,self.B.design
        time = 0.
        fixed = [r for r in row['arms'].values() if r['status'] not in ('candidate_unavailable','fit_failed')]
        if not fixed:
            return time
        # Start at the best fixed candidate's saved refit; there is no hidden refit.
        best = min(fixed,key=lambda x:x['actual_gap'])
        theta = np.asarray(best['fit_theta'])
        seen = {tuple(sorted(map(tuple,r['edits']))) for r in fixed}
        for k in range(extra_cap):
            start = perf_counter()
            gain,_ = B.influence(self.i,self.j,cho_factor(d.hess(theta,B.n),lower=True))
            rule = Greedy(B,gain)
            ix,new2,_ = rule.get(m)
            key = tuple(sorted((int(a),int(b)) for a,b in zip(ix,new2,strict=True)))
            if key in seen:
                # No distinct full step. Stop; failure to improve is not a certificate.
                time += perf_counter()-start
                break
            seen.add(key)
            r,_,fit,_ = self.refit(m,f'adaptive_{k+1:02d}',rule,start_theta=theta)
            time += perf_counter()-start
            row['adaptive'].append(r)
            if r['status'] in ('strict_overtake','fit_failed'):
                break
            theta = fit.theta
        return time
