"""History-only error curve and k_q on a real matrix (experiment-repo#7, F2): src/kcv.py on the whole history with the protocol's families (optionally packed).
usage: python -m src.kcv_real MATRIX OUT_PREFIX [--pack N] [--max-rows N] [--cap N] [--B B] [--seed S]
writes OUT_PREFIX_curve.csv (k, err, lo, hi, rank) and OUT_PREFIX_kq.csv (q, k, lo, hi, frac_not_reached) plus E0 in the curve file's first line comment-free column 'E0'.
--cap N: at most N history rows (seeded subsample, all groups kept in proportion); --max-rows: held-out rows evaluated per inner fold."""
import sys, argparse, zlib
import numpy as np, pandas as pd
from . import kcv, protocol


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('matrix'); ap.add_argument('out')
    ap.add_argument('--pack', type=int, default=0); ap.add_argument('--max-rows', type=int, default=0); ap.add_argument('--cap', type=int, default=0)
    ap.add_argument('--B', type=int, default=1000); ap.add_argument('--seed', type=int, default=0); a = ap.parse_args()
    X, meta = protocol.load_matrix(a.matrix); V = X.values; g = meta['family'].values
    if a.pack: g = protocol.pack_groups(g, a.pack)
    keep = (~np.isnan(V)).sum(1) >= 12
    if a.cap and keep.sum() > a.cap:
        idx = np.where(keep)[0]; keep[:] = False; keep[np.sort(np.random.default_rng(a.seed).choice(idx, a.cap, replace=False))] = True
    V, g = V[keep], g[keep]
    ks = sorted(set([k for k in protocol.KS if k <= V.shape[1] - 3]))
    print(a.matrix, V.shape, 'groups', len(set(g)), 'ks', ks, flush=True)
    recs = kcv.inner_curve(V, g, ks, seed=a.seed, max_rows=a.max_rows)
    R, rank_k = kcv.curve_rows(recs)
    curve, kq, E0 = kcv.curve_and_kq(R, ks, kcv.QS, B=a.B, seed=a.seed)
    curve['rank'] = [rank_k[int(k)] for k in curve.k]; curve['E0'] = E0; curve['n_rows'] = V.shape[0]; curve['n_groups'] = len(set(g))
    curve.to_csv(a.out + '_curve.csv', index=False); kq.to_csv(a.out + '_kq.csv', index=False)
    print(curve.round(3).to_string()); print(kq.to_string())


if __name__ == '__main__':
    main()
