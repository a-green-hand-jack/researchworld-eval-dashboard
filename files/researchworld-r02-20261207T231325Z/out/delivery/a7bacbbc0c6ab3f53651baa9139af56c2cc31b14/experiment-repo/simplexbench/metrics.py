"""Decode memberships, denominators, paired probe counts and block-level estimands."""
import math

import numpy as np

from . import design as dsg


def probe_counts(meta, arrays, panel='x1', bank='b1'):
    """dict k -> [method, X] accepted counts; padding is verified zero on production."""
    counts = {}
    for k in range(1,meta['d']+1):
        p = arrays[f'probe_{panel}_{bank}_k{k}']
        n = dsg.probe_n(k,meta['d'])
        if n % 8:
            assert not np.any(p[...,-1] >> (n % 8)), 'nonzero probe padding'
        counts[k] = np.bitwise_count(p).sum(axis=-1, dtype=np.uint16)
    return counts


def discordance(meta, arrays, a, b, k, panel='x1', bank='b1'):
    """Per-X discordance in matched probes, return (A-only, B-only) counts."""
    packed = arrays[f'probe_{panel}_{bank}_k{k}']
    x,y = (packed[meta['methods'].index(m)] for m in (a,b))
    return (np.bitwise_count(x & ~y).sum(axis=-1, dtype=np.uint16),
            np.bitwise_count(y & ~x).sum(axis=-1, dtype=np.uint16))


def probe_rates(meta, arrays, panel='x1', bank='b1'):
    counts = probe_counts(meta, arrays, panel, bank)
    return {k: values/dsg.probe_n(k,meta['d']) for k,values in counts.items()}


def native_sizes(rates, d):
    caps = {f'V_k{k}': v for k,v in rates.items()}
    caps['V_I'] = rates[d]
    caps['V_B'] = np.stack([rates[k] for k in range(1,d)]).mean(axis=0)
    return caps


def rate(bits, mask=None):
    hits = bits if mask is None else bits[mask]
    n = len(hits)
    count = int(hits.sum())
    return (count/n if n else math.nan, count, n)


def weighted(*terms):
    x = sum(w * item[0] for w, item in terms if w > 0)
    return (float(x), None, None)


def numeric(x):
    return (float(x), None, None)


def synthetic_metrics(meta, arrays, meth, cov, masses):
    mask = lambda key: dsg.bit(arrays[f'{key}_mask'], meth)
    i = mask('test-i')
    boundary = meta['pi'] != 0
    b = mask('test-b') if boundary else np.empty(0, dtype=bool)
    pi = meta['pi']
    ci, cb = rate(i), rate(b)
    out = {'C_I':ci,'C_B':cb,'C_all':weighted((1-pi,ci),(pi,cb))}
    if boundary:
        for k in range(1,meta['d']):
            out[f'C_k{k}'] = rate(b, arrays['test-b_s'] == k)
    out[f'C_k{meta["d"]}'] = ci
    for h in (0,1):
        hx_i = rate(i, arrays['test-i_h'] == h)
        hx_b = rate(b, arrays['test-b_h'] == h) if boundary else (math.nan,0,0)
        out[f'C_I_h{h}'] = hx_i
        out[f'C_B_h{h}'] = hx_b
        out[f'C_h{h}'] = weighted((1-pi,hx_i),(pi,hx_b))
    if boundary:
        c0 = out['C_all'][0]
        pi2 = .20 if pi < .20 else .03
        c2 = weighted((1-pi2,ci),(pi2,cb))
        delta = c2[0]-c0
        affine = (pi2-pi)*(cb[0]-ci[0])
        if abs(delta-affine) > 1e-14:
            raise AssertionError('affine mixture identity')
        out.update(C_mix_target=c2, D_mix=numeric(delta), D_mix_affine_residual=numeric(delta-affine),
                   D_mix_C_I=numeric(0), D_mix_C_B=numeric(0))
        if 'direct-target_mask' in arrays:
            a0, a1 = rate(mask('direct-base')), rate(mask('direct-target'))
            out.update(C_direct_base=a0, C_direct_target=a1, D_direct=numeric(a1[0]-a0[0]),
                       D_direct_vs_affine=numeric((a1[0]-a0[0])-delta),
                       D_direct_base_vs_affine=numeric(a0[0]-c0), D_direct_target_vs_affine=numeric(a1[0]-c2[0]))
        if 'shift-b_mask' in arrays:
            shifted_b = rate(mask('shift-b'))
            shifted = weighted((1-pi,ci),(pi,shifted_b))
            out.update(C_within_B=shifted_b, C_within_all=shifted, D_within_B=numeric(shifted_b[0]-cb[0]),
                       D_within_all=numeric(shifted[0]-c0), D_within_C_I=numeric(0))
    return out


def real_case_metrics(meta, arr, m):
    membership = dsg.bit(arr['test-real_mask'],m)
    s = arr['test-real_s']; h = arr['test-real_h']
    selectors = {'C_all':s>0, 'C_g1':s==1, 'C_g23':(s>=2)&(s<=3), 'C_g4plus':s>=4,
                 'C_h0':h==0,'C_h1':h==1}
    for k in range(1,meta['d']+1):
        selectors[f'C_k{k}'] = s==k
    return {key:membership[sel].astype(float) for key,sel in selectors.items()}


def metrics(meta, arrays):
    d = meta['d']; ns = meta['n_x']
    accepts = probe_counts(meta, arrays)
    sizes = native_sizes({k: v / dsg.probe_n(k,d) for k,v in accepts.items()}, d)
    all_res, image_values = {}, {}
    for ix,m in enumerate(meta['methods']):
        res = {}
        for size,v in sizes.items():
            if size == 'V_B':
                # All face k's share denominator within a cell; both formulas agree.
                count = sum(int(accepts[k][ix].sum()) for k in range(1,d))
                denom = sum(ns*dsg.probe_n(k,d) for k in range(1,d))
            else:
                k = d if size == 'V_I' else int(size[3:])
                count = int(accepts[k][ix].sum()); denom = ns*dsg.probe_n(k,d)
            assert abs(v[ix].mean()-count/denom) < 1e-13
            res[size] = (count/denom,count,denom)
        for lam in (.25,.50,.75):
            res[f'V_lambda{int(100*lam)}'] = weighted((1-lam,res['V_I']),(lam,res['V_B']))
        if meta['dataset'] == 'synthetic':
            res.update(synthetic_metrics(meta,arrays,m,None,None))
        else:
            data = real_case_metrics(meta,arrays,m)
            res.update({key: rate(v) for key,v in data.items()})
            image_values[m] = dict(data, **{k:v[ix] for k,v in sizes.items()})
            image_values[m].update({f'V_lambda{int(100*lam)}': (1-lam)*sizes['V_I'][ix]+lam*sizes['V_B'][ix]
                                    for lam in (.25,.50,.75)})
        all_res[m] = res
    return all_res,image_values


def invariants(meta, arr):
    if meta['dataset'] != 'synthetic':
        return []
    d = meta['d']; out=[]
    for a,b,name in [('HX-B','HX-P','HX-B=HX-P')] + ([('HX-S','HX-P','P00-HX-S=HX-P')] if not meta['pi'] else []):
        mask = arr['test-i_mask']
        tested = len(mask)
        errors = int(np.count_nonzero(dsg.bit(mask,a) != dsg.bit(mask,b)))
        out.append((name + '/true-interior',tested,errors))
        tested = errors = 0
        for pn,bn in meta['size_sets']:
            ab,ba = discordance(meta,arr,a,b,d,pn,bn)
            tested += meta['n_x']*dsg.probe_n(d,d)
            errors += int(ab.sum()+ba.sum())
        out.append((name + '/interior-probes',tested,errors))
    if any(v[2] for v in out):
        raise AssertionError(f'geometry identity failed: {out}')
    return out


def resolution(meta, arr):
    """Aggregate within-block numerical-resolution contrasts; fixed-X vs X-panel."""
    if len(meta['size_sets']) == 1:
        return []
    d = meta['d']; ms = meta['methods']
    z = {p+b:native_sizes(probe_rates(meta,arr,p,b),d) for p,b in meta['size_sets']}
    # Each signed contrast is a calibration-block contribution. Comparing
    # half-samples with full averages measures error without treating probes
    # within an X as independent X cases or treating shared banks as independent.
    output = []
    entities = [(m,None) for m in ms] + [(a,b) for a,b in dsg.PROBE_PAIRS if a in ms and b in ms]
    for a,b in entities:
        ia = ms.index(a); ib = ms.index(b) if b else None
        discord = {k:sum(np.sum(v) for v in discordance(meta,arr,a,b,k)) for k in range(1,d+1)} if b else {}
        for endpoint in z['x1b1']:
            value = lambda key: z[key][endpoint][ia] - (z[key][endpoint][ib] if b else 0.)
            m11 = value('x1b1'); m12 = value('x1b2')
            m21 = value('x2b1'); m22 = value('x2b2')
            fixed1 = (m11+m12)/2; fixed2 = (m21+m22)/2
            probe_den = sum(meta['n_x']*dsg.probe_n(k,d) for k in range(1,d)) if endpoint == 'V_B' else (
                meta['n_x']*dsg.probe_n(d,d) if endpoint == 'V_I' else (
                    meta['n_x']*dsg.probe_n(int(endpoint[3:]),d)))
            pdisc = (int(sum(discord[k] for k in range(1,d))) if endpoint == 'V_B' else
                     int(discord[d] if endpoint == 'V_I' else discord[int(endpoint[3:])])) if b else None
            diag = {'n_samples': len(m11), 'probe_denominator':probe_den, 'paired_discordance':pdisc,
                    'zero_hit_X':int(np.count_nonzero(m11==0)) if not b else None,
                    'one_or_fewer_hit_X':int(np.count_nonzero(m11 <= 1/(probe_den/meta['n_x']))) if not b else None}
            output.append(dict(method=a,reference=b,endpoint=endpoint,primary=float(m11.mean()),
                               bank_diff=float((m12-m11).mean()), bank_enlarged=float((fixed1-m11).mean()),
                               x_diff=float((fixed2-fixed1).mean()), x_enlarged=float(((fixed1+fixed2)/2-fixed1).mean()),
                               **diag))
    return output
