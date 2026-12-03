"""E3: random-perturbation noise reference.

For each k in a grid (fractions of N), R random perturbations of size k (uniform random vote
deletion; uniform random flip of decided votes; random deletion of whole clusters until >=k votes
are gone), refit, and record the shift of Delta for every item pair.  Per pair and perturbation:
  s2 = sum_k rms_k^2 / sum_k k_realised    (shift variance per perturbed vote; the fitted law is
                                             rms^2 = s2 * k, checked by the log-log slope gamma)
  knoise (fixed gamma=1/2) = (Delta_hat / s)^2;  knoise_fit = size where the fitted power law
  rms = exp(alpha) k^gamma (log-log over the k grid, per pair) reaches Delta_hat: 'matched
  magnitude', extrapolated and NOT capped at N (flag knoise > N in the analysis).  rms is the root
  mean square of the shift about 0, so a systematic drift (random flips shrink Delta) is included.
usage: e3_noise.py DATASET [--R 300] [--seasons A:B]
Output results/e3_<dataset>.csv (pair rows), results/e3_<dataset>_grid.csv (per k).
"""
import argparse, os, sys, time, zlib
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np, pandas as pd
import btlib as B, data, boot

ap = argparse.ArgumentParser()
ap.add_argument("dataset"); ap.add_argument("--R", type=int, default=300)
ap.add_argument("--seasons", default="1990:2015"); ap.add_argument("--tie", default="half")
args = ap.parse_args()
FRACS = [0.0025, 0.005, 0.01, 0.02, 0.04]


def perturb(P, v, M, rng, kind, k):
    C = P.C.copy()
    if kind == "delete":
        flat = C.reshape(-1).astype(np.int64)
        rem = rng.multivariate_hypergeometric(flat, k)
        return C - rem.reshape(C.shape), k
    if kind == "flip":
        dec = C[:, :2]
        flat = dec.reshape(-1).astype(np.int64)
        rem = rng.multivariate_hypergeometric(flat, min(k, flat.sum())).reshape(dec.shape)
        C2 = C.copy(); C2[:, 0] -= rem[:, 0]; C2[:, 1] += rem[:, 0]; C2[:, 1] -= rem[:, 1]; C2[:, 0] += rem[:, 1]
        return C2, k
    if kind == "cluster":
        # delete random whole clusters until >= k votes are gone
        sizes = np.asarray(M.sum(1)).ravel()
        order = rng.permutation(M.shape[0])
        cs = np.cumsum(sizes[order]); nclu = int(np.searchsorted(cs, k) + 1)
        sel = order[:nclu]
        rem = np.asarray(M[sel].sum(0)).reshape(v.K, 3)
        return C - rem, int(cs[nclu - 1])


def run(v, label):
    P = v.problem(tie=args.tie); b0 = P.fit(); iu, dl, se = P.all_deltas(b0)
    M = boot.cluster_matrix(v)
    sgn = np.sign(dl); sgn[sgn == 0] = 1
    th0 = b0[: P.d]; rng = np.random.default_rng(zlib.crc32(label.encode()))
    out = {}; grid = []
    for kind in ["delete", "flip", "cluster"]:
        sq = np.zeros(len(dl)); ks = 0.0; rms_by_k = []; kreal = []
        for f in FRACS:
            k = max(2, int(round(f * P.N)))
            sh = np.zeros((args.R, len(dl))); kr = []
            for r in range(args.R):
                C, kk = perturb(P, v, M, rng, kind, k)
                if kind == "delete" and P.tie == "drop": pass
                bb = P.fit(C, b0)
                t = bb[: P.d]
                sh[r] = (t[iu[0]] - t[iu[1]] - dl) * sgn
                kr.append(kk)
            kk = float(np.mean(kr)); rms = np.sqrt((sh ** 2).mean(0))
            sq += rms ** 2; ks += kk; rms_by_k.append(rms); kreal.append(kk)
            flipp = ((dl * sgn + sh) < -B.EPS).mean(0)
            grid.append(pd.DataFrame(dict(dataset=v.meta["name"], slice=label, kind=kind, frac=f, k=kk,
                                          pair=np.arange(len(dl)), rms=rms, mean_shift=sh.mean(0), pflip=flipp)))
        s2 = sq / ks
        R = np.log(np.array(rms_by_k)); x = np.log(np.array(kreal))
        gam = ((x - x.mean())[:, None] * (R - R.mean(0))).sum(0) / ((x - x.mean()) ** 2).sum()
        alpha = R.mean(0) - gam * x.mean()
        out[kind] = (s2, gam, alpha)
    rows = []
    for s in range(len(dl)):
        r = dict(dataset=v.meta["name"], slice=label, a=v.items[iu[0][s]], b=v.items[iu[1][s]],
                 delta_nat=abs(dl[s]), z=abs(dl[s]) / se[s], n_eff=4 / se[s] ** 2, N=P.N)
        for kind, (s2, gam, alpha) in out.items():
            r[f"s2_{kind}"] = s2[s]; r[f"gamma_{kind}"] = gam[s]
            r[f"knoise_fit_{kind}"] = float(np.exp((np.log(abs(dl[s])) - alpha[s]) / gam[s])) if abs(dl[s]) > 0 else np.nan
            r[f"knoise_{kind}"] = dl[s] ** 2 / s2[s] if s2[s] > 0 else np.nan
        rows.append(r)
    return pd.DataFrame(rows), pd.concat(grid)


if __name__ == "__main__":
    t0 = time.time(); R_, G_ = [], []
    if args.dataset == "nba":
        a, b = args.seasons.split(":")
        for yr, v in sorted(data.nba_seasons(int(a), int(b)).items()):
            r, g = run(v, str(yr)); R_.append(r); G_.append(g); print(yr, "%.0fs" % (time.time() - t0), flush=True)
    else:
        v = {"arena": data.arena55k, "mth": data.mtbench_human, "mtg": data.mtbench_gpt4}[args.dataset]()
        r, g = run(v, args.dataset); R_.append(r); G_.append(g)
    base = os.path.join(os.path.dirname(__file__), "..", "..", "results", f"e3_{args.dataset}")
    pd.concat(R_).to_csv(base + ".csv", index=False); pd.concat(G_).to_csv(base + "_grid.csv", index=False)
    print("done %.0fs" % (time.time() - t0))
