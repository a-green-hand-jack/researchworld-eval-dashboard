"""Case-blocked estimates and support-aware, paired percentile intervals."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path

os.environ['OPENBLAS_NUM_THREADS'] = '1'
import numpy as np

K = 3
EPS = 1e-10
TAU = .20
GAP = .05
FLOOR = .90
NBOOT = 4000
SEED = 53089


def signed(a):
    mag = np.abs(a)
    order = np.argsort(-mag, axis=-1, kind='stable')
    sorted_ = np.take_along_axis(mag, order, axis=-1)
    gap = sorted_[..., K-1] - sorted_[..., K]
    ok = (gap > EPS) & (sorted_[..., K-1] > EPS)
    top = order[..., :K]
    tag = np.zeros(a.shape, dtype=np.int8)
    np.put_along_axis(tag, top, np.sign(np.take_along_axis(a, top, axis=-1)).astype(np.int8), axis=-1)
    return tag, ok, gap


def score(z, rr):
    top, valid, _ = signed(z)
    target, ok, gap = signed(rr)
    norm = np.abs(rr).sum(axis=-1)
    ok &= norm > EPS
    expand = (slice(None),) + (None,) * (z.ndim-2)
    err = np.abs(z - rr[expand]).sum(axis=-1) / np.where(norm > EPS, norm, np.inf)[expand]
    hit = np.all(top == target[expand], axis=-1) & valid
    gapnorm = np.divide(gap, norm, out=np.zeros_like(gap), where=norm>EPS)
    return dict(top=top, valid=valid, eligible=ok, gap=gapnorm, hit=hit, err=err, joint=hit & (err<=TAU))


class Reducer:
    def __init__(self, n, seed, nboot=NBOOT):
        self.weights = np.random.default_rng(seed).multinomial(n, np.full(n, 1/n), size=nboot)

    def ratio(self, a, b):
        assert len(a) == len(b) == self.weights.shape[1] and np.isfinite(a).all() and np.all(b>=0)
        total, support = float(np.sum(b)), int(np.count_nonzero(b))
        result = dict(value=None, lo=None, hi=None, support=support, denom=int(total), num=float(np.sum(a)))
        if total == 0:
            return result
        result['value'] = float(np.sum(a)/total)
        if support >= 10:
            den = self.weights @ b
            good = den > 0
            sampled = (self.weights[good] @ a)/den[good]
            result['lo'], result['hi'] = np.quantile(sampled, [.025, .975]).tolist()
        return result

    def mean(self, x, ok):
        return self.ratio(x.sum(axis=-1) * ok, ok.astype(int) * x.shape[-1])


def read_cell(path):
    meta = json.loads(path.with_suffix('.json').read_text())
    if hashlib.sha256(path.read_bytes()).hexdigest() != meta['sha256']:
        raise ValueError(f'Checksum mismatch {path}')
    with np.load(path, allow_pickle=False) as z:
        raw = {t: z[t] for t in z.files}
    return meta, raw


def cell(meta, raw, seed):
    z, rr = raw['estimate'], raw['reference']
    n, nmethods, nb, nstream, r, p = z.shape
    assert (n, nmethods, nb, nstream, r, p) == (meta['audit_n'], 2, 4, 2, meta['reps'], meta['p'])
    assert len(set(raw['test_ids'])) == n and np.isfinite(z).all() and np.isfinite(rr).all()
    assert set(raw['test_ids']).issubset(raw['heldout_ids'])
    assert not set(raw['bg_ids']).intersection(raw['heldout_ids'])
    if not meta['pilot']:
        assert not set(raw['test_ids']).intersection(raw['pilot_ids'])
    ev = score(z, rr)
    pool = score(z.mean(axis=3), rr)
    ok, gap = ev['eligible'], ev['gap']
    red = Reducer(n, seed)
    j = ev['joint'][:, :, :, 0].astype(int)  # first seed only
    firsthit = ev['hit'][:, :, :, 0]
    err = ev['err'][:, :, :, 0]
    a = ev['valid'][:, 0].all(axis=2) & (ev['top'][:, 0, :, 0] == ev['top'][:, 0, :, 1]).all(axis=-1)
    rows = []
    gaps = []
    for k, b in enumerate(raw['budget']):
        for m, method in enumerate(raw['methods']):
            jj = j[:, m, k]
            s = firsthit[:, m, k]
            e = err[:, m, k]
            med_t = np.median(raw['timing_ms'][:, m, k])
            item = dict(data=meta['data'], model=meta['model'], method=str(method), budget=int(b),
                        n=n, eligible=int(ok.sum()), reps=r, coalitions=int(b)*(p-1)+2,
                        rows=(int(b)*(p-1)+1)*meta['bg_n']+1, latency_ms=float(med_t),
                        time_p90_ms=float(np.quantile(raw['timing_ms'][:, m, k], .90)),
                        joint=red.mean(jj, ok), signed=red.mean(s, ok), vec=red.mean(e<=TAU, ok),
                        tight=red.mean(s & (e<=.10), ok), loose=red.mean(s & (e<=.30), ok),
                        mean_rel=red.mean(e, ok),
                        q10_individual=float(np.quantile(jj[ok].mean(axis=-1), .10)) if ok.any() else None,
                        mix_lo=float(jj[ok].sum()/(n*r)),
                        mix_hi=float((jj[ok].sum()+(n-int(ok.sum()))*r)/(n*r)),
                        dose_vs_8=red.mean(jj-j[:,m,1], ok) if b != 8 else None)
            val = item['joint']
            item['floor'] = ('met' if val['lo'] >= FLOOR else 'below' if val['hi'] < FLOOR else 'inconclusive') if val['lo'] is not None else 'unresolved'
            if m == 0:
                agree = a[:, k]
                item.update(gate_coverage=red.mean(agree, ok),
                            gate_fail=red.ratio((agree & ~jj.astype(bool)).sum(axis=-1)*ok, agree.sum(axis=-1)*ok),
                            gate_signed_fail=red.ratio((agree & ~s).sum(axis=-1)*ok, agree.sum(axis=-1)*ok),
                            pooled_joint=red.mean(pool['joint'][:, m, k], ok),
                            pooled_delta=red.mean(pool['joint'][:, m, k].astype(int)-jj, ok),
                            repeat_joint=red.mean(ev['joint'][:,m,k,1], ok))
            else:
                item['delta_vs_iid'] = red.mean(jj-j[:,0,k], ok)
            rows.append(item)
        if b == 8:
            for stratum, mask in [('small', ok & (gap <= GAP)), ('large', ok & (gap > GAP))]:
                gaps.append(dict(data=meta['data'], model=meta['model'], stratum=stratum,
                                 n=int(mask.sum()), iid=red.mean(j[:,0,k], mask),
                                 reverse=red.mean(j[:,1,k], mask),
                                 delta=red.mean(j[:,1,k]-j[:,0,k], mask),
                                 coverage=red.mean(a[:,k],mask)))
            # Within-cell low versus high-gap difference; ratio per bootstrap group.
            low, hi = ok & (gap <= GAP), ok & (gap > GAP)
            ml, mh = j[:,0,k].sum(axis=-1)*low, j[:,0,k].sum(axis=-1)*hi
            al, ah = red.weights @ low.astype(int), red.weights @ hi.astype(int)
            w = (al>0)&(ah>0)
            delta = (mh.sum()/(r*hi.sum()) - ml.sum()/(r*low.sum())) if low.any() and hi.any() else None
            interval = np.quantile((red.weights[w] @ mh)/(r*ah[w]) - (red.weights[w] @ ml)/(r*al[w]), [.025,.975]).tolist() if min(low.sum(),hi.sum())>=10 else [None,None]
            gaps.append(dict(data=meta['data'], model=meta['model'], stratum='contrast',
                             value=delta, lo=interval[0], hi=interval[1], small_n=int(low.sum()), large_n=int(hi.sum())))
    case_rows = []
    for i, ident in enumerate(raw['test_ids']):
        for k, b in enumerate(raw['budget']):
            case_rows.append([meta['data'],meta['model'],int(ident),int(b),int(ok[i]),float(gap[i]),r,
                              int(j[i,0,k].sum()),int(j[i,1,k].sum()),int(a[i,k].sum()),
                              int((a[i,k] & ~j[i,0,k].astype(bool)).sum()),int((a[i,k] & ~firsthit[i,0,k]).sum()),
                              int(pool['joint'][i,0,k].sum())])
    return rows, gaps, case_rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('run', type=Path)
    ap.add_argument('out', type=Path)
    a = ap.parse_args()
    keys = (a.run/'COMPLETE').read_text().splitlines()
    launch = json.loads((a.run/'launch.json').read_text())
    assert len(set(keys)) == len(keys) and keys == launch['requested']
    met, results, gaps, cases = [], [], [], []
    per_data = {}
    for i, key in enumerate(keys):
        meta, raw = read_cell(a.run / (key + '.npz'))
        assert key == meta['data']+'_'+meta['model'] and meta['pilot']==launch['pilot']
        validate = tuple(raw[k].tolist() for k in ('test_ids', 'bg_ids','train_ids','heldout_ids','heldout_y'))
        assert per_data.setdefault(meta['data'], validate) == validate
        rows, gr, cr = cell(meta, raw, [SEED, i])
        met.append(meta)
        results.extend(rows)
        gaps.extend(gr)
        cases.extend(cr)
    a.out.mkdir(parents=True,exist_ok=True)
    (a.out/'summary.json').write_text(json.dumps(dict(meta=met, results=results, gaps=gaps, launch=launch,
                                               boot=NBOOT, boot_seed=SEED, eps=EPS, k=K, tau=TAU, gap=GAP,
                                               floor=FLOOR),indent=2,allow_nan=False)+'\n')
    with (a.out/'case_counts.csv').open('w',newline='') as f:
        w = csv.writer(f)
        w.writerow('data model row budget eligible norm_cut_gap trials iid_pass reverse_pass iid_agree iid_agree_joint_fail iid_agree_signed_fail iid_pooled_pass'.split())
        w.writerows(cases)
    print(f'Reduced {len(met)} cells, {len(cases)} row-budget keys into {a.out}')


if __name__ == '__main__':
    main()
