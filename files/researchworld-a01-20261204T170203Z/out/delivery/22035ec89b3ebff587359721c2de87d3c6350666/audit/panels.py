"""Check whether Open's two published metric panels preserve task orderings."""
import numpy as np


WITNESS = ('NJS26_NJS_777_bfloat16', 'Supichi_BBAI_QWEEN_V000000_LUMEN_14B_bfloat16')


def pair_counts(displayed, raw, batch=128):
    """Count each unordered pair once; strict comparisons use stored scores."""
    assert displayed.ndim == raw.ndim == 1 and len(displayed) == len(raw)
    n = len(displayed)
    ids = np.arange(n)
    comparable = discordant = tied_display = tied_raw = 0
    for lo in range(0,n,batch):
        rows = ids[lo:lo+batch]
        later = rows[:,None] < ids
        d = np.sign(displayed[rows,None]-displayed)
        r = np.sign(raw[rows,None]-raw)
        agree = d*r
        comparable += int(np.count_nonzero(later & (agree != 0)))
        discordant += int(np.count_nonzero(later & (agree < 0)))
        tied_display += int(np.count_nonzero(later & (d == 0)))
        tied_raw += int(np.count_nonzero(later & (r == 0)))
    return dict(pairs=n*(n-1)//2, strict_both=comparable, discordant=discordant,
                tied_display=tied_display, tied_raw=tied_raw)


def order_audit(displayed, raw):
    np.testing.assert_array_equal(displayed.ids,raw.ids)
    assert displayed.tasks == raw.tasks
    counts = {task:pair_counts(displayed.x[:,j],raw.x[:,j]) for j,task in enumerate(displayed.tasks)}
    i,j = [int(np.flatnonzero(displayed.ids==name).item()) for name in WITNESS]
    bbh = displayed.tasks.index('BBH')
    dd,rr = displayed.x[[i,j],bbh],raw.x[[i,j],bbh]
    assert rr[0] < rr[1] and dd[0] > dd[1]
    return dict(entries=len(displayed.ids), tasks=counts,
                example=dict(task='BBH', entries=list(WITNESS), displayed=dd.tolist(), raw=rr.tolist()))
