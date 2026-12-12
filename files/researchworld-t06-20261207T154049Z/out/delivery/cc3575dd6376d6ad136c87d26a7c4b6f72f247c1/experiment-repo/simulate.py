"""Uniform edits and a separate fixed-roster resampling diagnostic."""
import hashlib

import numpy as np
from scipy.stats import beta

from boards import digest


def stream_key(root_seed, *ids):
    return digest([int(root_seed),*ids])


def rng_key(key):
    words = np.frombuffer(bytes.fromhex(key),dtype='>u4').astype(np.uint32)
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(words)))


def uniform_draw(B, m, draw, root_seed):
    p = B.panel.name
    # Pair common random numbers across ridge settings, not across different budgets.
    seed = stream_key(root_seed,'uniform',p,m,draw)
    rng = rng_key(seed)
    ix = np.sort(rng.choice(B.N,m,replace=False))
    initial = B.yy2[ix]
    new2 = 2-initial
    ties = initial==1
    new2[ties] = 2*rng.integers(0,2,size=int(ties.sum()))
    w = B.replacements(ix,new2)
    fit = B.design.fit(B.n,w,start=B.clean.theta)
    cls,gap,j = B.classify(fit,B.n,w,B.lead) if B.eligible else ('unknown',None,None)
    edit_hash = digest([(B.rows[k].id,int(y)) for k,y in zip(ix,new2,strict=True)])
    return dict(board=p,ridge=B.design.ridge,cap=m,draw=draw,seed=seed, status=cls,
                min_gap=gap,gap_guard=B.guard(fit),nearest=None if j is None else B.ids[j],
                clean_leader_eligible=B.eligible, fit=fit.receipt(),edit_hash=edit_hash,
                spent=len(ix),tie_resolutions=int(ties.sum()))


def cp(d,u,n,alpha):
    return [0. if d==0 else float(beta.ppf(alpha,d,n-d+1)),
            1. if d+u==n else float(beta.ppf(1-alpha,d+u+1,n-d-u))]


def uniform_summary(rows, B, m, n,alpha,family=False):
    if m == 0:
        return dict(cap=0,designed_event='deterministic_unedited',n=0,D=0,U=0,
                    risk_identification=[0.,0.] if B.eligible else None)
    if len({r['draw'] for r in rows})!=len(rows) or not set(r['draw'] for r in rows)<=set(range(n)):
        raise ValueError('unexpected uniform trial identity')
    D = sum(x['status']=='overtake' for x in rows)
    confirmed = sum(x['status'] in ('non_overtake','non_overtake_exact_tie') for x in rows)
    u = n-D-confirmed
    return dict(cap=m,n=n,D=D,U=u,non_overtakes=confirmed,missing=n-len(rows),
                exact_ties=sum(x['status']=='non_overtake_exact_tie' for x in rows),
                failures=sum(x['fit']['status']!='ok' for x in rows),
                risk_identification=[D/n,(D+u)/n] if B.eligible else None,
                pointwise_cp=cp(D,u,n,alpha/2) if B.eligible else None,
                separate_family_cp=cp(D,u,n,alpha/5) if family and B.eligible else None,
                clean_leader_eligible=B.eligible)


class Bootstrap:
    def __init__(self,B):
        self.B = B
        p = B.panel
        self.ids = sorted({r.group for r in B.rows})
        self.kind = p.bootstrap_unit
        self.seed_board = p.name
        if self.kind == 'question' and p.family=='mt-matched':
            # Shared draws by question for both matched judge streams in each variant.
            self.seed_board = p.name.replace('mt-human','mt').replace('mt-gpt4','mt')
        self.caps = B.caps.flatten()
        if self.kind != 'row':
            gpos = {group:i for i,group in enumerate(self.ids)}
            self.groups = np.zeros((len(self.ids),len(self.caps)),dtype=np.int64)
            idx = np.array([gpos[r.group] for r in B.rows])
            np.add.at(self.groups,(idx,B.cat),1)
            self.group_keys = digest(self.ids)
        else:
            self.group_keys = digest([r.id for r in B.rows])

    def draw(self, draw,root_seed):
        B = self.B
        seed = stream_key(root_seed,'bootstrap',self.seed_board,self.kind,draw)
        rng = rng_key(seed)
        groups = len(self.ids)
        if self.kind == 'row':
            # Exactly the sufficient-statistic law of N iid row picks with replacement.
            c = rng.multinomial(B.N,self.caps/B.N)
            multiplicity = c
        else:
            multiplicity = np.bincount(rng.integers(groups,size=groups),minlength=groups)
            c = multiplicity@self.groups
        c = c.reshape(-1,3)
        n,w = c.sum(axis=1),c@np.array([0.,.5,1.])
        f = B.design.fit(n,w,start=B.clean.theta)
        status,gap,j = B.classify(f,n,w,B.lead) if B.eligible else ('unknown',None,None)
        return dict(board=B.panel.name,ridge=B.design.ridge,draw=draw,seed=seed,status=status,
                    bootstrap_unit=self.kind,groups=groups,groups_hash=self.group_keys,
                    multiplicity_sha256=hashlib.sha256(multiplicity.astype('<i8').tobytes()).hexdigest(),
                    unique_drawn_categories=int(np.count_nonzero(multiplicity)), sampled_rows=int(n.sum()),
                    edges_with_rows=int(np.count_nonzero(n)), min_gap=gap,gap_guard=B.guard(f),
                    nearest=None if j is None else B.ids[j], fit=f.receipt(),
                    gaps=None if f.status!='ok' else B.gaps(f.theta,B.lead).tolist())


def bootstrap_summary(rows):
    gs = [r['min_gap'] for r in rows if r['min_gap'] is not None]
    return dict(n=len(rows),bootstrap_unit=rows[0]['bootstrap_unit'],groups=rows[0]['groups'],
                usable=len(gs),unknown=sum(r['status']=='unknown' for r in rows),
                overtakes=sum(r['status']=='overtake' for r in rows),
                non_overtake_exact_ties=sum(r['status']=='non_overtake_exact_tie' for r in rows),
                min_gap_percentiles=np.quantile(gs,[.025,.5,.975]).tolist() if gs else None,
                interpretation='descriptive percentiles on refitted minimum leader gap; no simultaneous band or separation test')