"""Paired estimands at their registered independent unit and interval levels."""
import math

import numpy as np
from scipy.stats import t

from . import design as dsg


CHOICE_ENDPOINTS = ('C_I','C_B','V_I','V_B')
CHOICE_PAIRS = {dsg.CHOICE_FAR: (('HX-S','HX-F'),),
                dsg.CHOICE_OVERLAP: (('HX-S','HX-F'),('HX-S','HX-P'))}
CHOICE_ALPHA = .05/22
PRIMARY_ALPHA = .025


def registered(cell):
    rows = []
    if cell == dsg.COVER:
        rows.append(('C-COVER','C_B','HX-S','HX-P',PRIMARY_ALPHA,.025))
    if cell == dsg.BLIND:
        rows.append(('C-BLIND','V_B','HX-B','HX-P',PRIMARY_ALPHA,.05))
    if cell in CHOICE_PAIRS:
        pairs = CHOICE_PAIRS[cell]
        ms = sorted({m for pair in pairs for m in pair})
        rows += [('C-CHOICE',e,m,None,CHOICE_ALPHA,.010)
                 for m in ms for e in ('C_I','C_B')]
        rows += [('C-CHOICE',e,a,b,CHOICE_ALPHA,.010 if e.startswith('C_') else .007)
                 for a,b in pairs for e in CHOICE_ENDPOINTS]
    return rows


def series(records, endpoint, method, reference=None):
    vals = [x[method][endpoint][0] for x in records]
    if reference:
        return np.asarray(vals) - np.asarray([x[reference][endpoint][0] for x in records])
    return np.asarray(vals)


def ci(values, alpha=.05, maximum_n=None, exact=None, bound_zero=False, blocks=True):
    """Block t or paired-image t approximation; no degenerate numerical inference."""
    a = np.asarray(values, dtype=float)
    nmax = len(a) if maximum_n is None else maximum_n
    good = np.isfinite(a)
    a = a[good]
    n = len(a)
    mean = float(a.mean()) if n else None
    sd = float(a.std(ddof=1)) if n > 1 else None
    core = dict(point=mean, lower=None, upper=None, level=1-alpha, n_expected=nmax,n_used=n,
                n_incomplete=nmax-n, sd=sd, half_width=None,
                interval='none',status='unresolved',reason=None)
    if exact is not None:
        if not np.all(a == exact):
            raise ValueError('claimed identity false in recorded rows')
        core.update(point=exact,lower=exact,upper=exact,half_width=0.,interval='identity',
                    status='ok',reason='structural-identity')
    elif not n:
        core.update(status='undefined',reason='no-eligible-denominator')
    elif n < nmax:
        core['reason'] = 'missing-or-empty-pairs'
    elif n < 2:
        core['reason'] = 'fewer-than-two-units'
    elif np.all(a==a[0]):
        if a[0]==0 and bound_zero and blocks:
            # All independent block differences recorded as exactly zero. These
            # differences are bounded in [-1,1] and unbiased for the size
            # contrast. |E D| <= E|D| <= P(|D|>0). Exact binomial upper bound.
            hi = -math.expm1(math.log(alpha)/n)
            core.update(lower=-hi,upper=hi,half_width=hi,interval='zero-event-envelope',
                        status='ok',reason='bounded-zero-discordance')
        else:
            core['reason'] = 'constant-records-no-exact-identity'
    else:
        w = float(t.ppf(1-alpha/2,n-1) * sd/math.sqrt(n))
        core.update(lower=mean-w,upper=mean+w,half_width=w,
                    interval='paired-block-t' if blocks else 'paired-image-t-approx',status='ok')
    return core


def percentile(values, alpha, rng, n_draw=12000):
    """Paired block bootstrap sensitivity for registered intervals (fixed seed)."""
    a = np.asarray(values,float)
    if a.ndim == 1:
        a = a[:,None]
    n, k = a.shape
    means = np.empty((n_draw,k))
    for lower in range(0,n_draw,64):
        upper=min(lower+64,n_draw)
        draw=rng.integers(n,size=(upper-lower,n))
        for i in range(k):
            means[lower:upper,i] = a[:,i][draw].mean(1)
    return np.quantile(means,[alpha/2,1-alpha/2],axis=0).T


def floor(rows):
    if any(v['upper'] is not None and v['upper'] < .88 for v in rows):
        return 'fails'
    if all(v['lower'] is not None and v['lower'] > .88 for v in rows):
        return 'meets'
    return 'uncertain'


def in_range(v,a,b):
    return v['lower'] is not None and v['upper'] is not None and v['lower'] >= a and v['upper'] <= b


def choice(cell, table):
    r = {(v['endpoint'],v['method'],v['reference']):v for v in table
         if v['cell']==cell and v['family']=='C-CHOICE'}
    rows=[]
    for a,b in CHOICE_PAIRS[cell]:
        fa,fb=(floor([r[(e,m,None)] for e in ('C_I','C_B')]) for m in (a,b))
        ci,cb,vi,vb=(r[(e,a,b)] for e in CHOICE_ENDPOINTS)
        equivalent=all(in_range(v,-.02,.02) for v in (ci,cb))
        comparable=fa==fb=='meets' and equivalent
        if not comparable:
            if fa=='meets' and fb=='fails':
                decision='coverage-floor-favors-method'
            elif fb=='meets' and fa=='fails':
                decision='coverage-floor-favors-reference'
            else:
                decision='not-comparable-reliability'
        elif vi['upper'] is None or vb['upper'] is None:
            decision='size-unresolved'
        elif (vi['upper'] < -.02 and vb['upper'] <= .01) or (vb['upper'] < -.02 and vi['upper'] <= .01):
            decision='prefer-method-by-size'
        elif (vi['lower'] > .02 and vb['lower'] >= -.01) or (vb['lower'] > .02 and vi['lower'] >= -.01):
            decision='prefer-reference-by-size'
        elif all(in_range(v,-.02,.02) for v in (vi,vb)):
            decision='no-material-size-difference'
        elif (vi['upper'] < -.02 and vb['lower'] > .02) or (vb['upper'] < -.02 and vi['lower'] > .02):
            decision='material-reference-tradeoff'
        else:
            decision='size-unresolved'
        rows.append(dict(cell=cell,method=a,reference=b,floor_method=fa,floor_reference=fb,
                         coverage_equivalence=equivalent,comparable_reliability=comparable,decision=decision))
    return rows


def primary(row, margin, invariant=True):
    if not invariant:
        return 'invalid-invariant'
    if row['lower'] is not None and row['lower'] > margin:
        return 'material-gain-supported'
    if row['upper'] is not None and row['upper'] < margin:
        return 'material-gain-excluded'
    return 'unresolved'
