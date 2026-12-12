"""E5: CIFAR-10H. (A) N-subsampling decomposition of the residual (closed form, exact expectation over subsamples);
(B) conformal evaluation of all methods, predictors (i) CNN trained on CIFAR-10 train and (ii) head fit on part of CIFAR-10H,
targets = composition of N sub-sampled annotators (N=5,10,25) or the full released composition.
Usage: e5_c10h.py CNN_NPZ COUNTS_NPZ OUT_PREFIX [R]"""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, pandas as pd
from compconf import predictor, scores as S, runner

cnn, cnt_f, out = sys.argv[1], sys.argv[2], sys.argv[3]
R = int(sys.argv[4]) if len(sys.argv) > 4 else 40
Z = np.load(cnn); C = np.load(cnt_f)["rel"]            # released counts (cleaned set)
M = C.sum(1); F_full = C / M[:, None]
P1 = np.maximum(Z["probs"].astype(float), 1e-12); P1 /= P1.sum(1, keepdims=True)
feat = Z["feat"].astype(float)
NS = (5, 10, 25)


def subsample(N, rng):
    out = np.empty_like(F_full)
    for i in range(len(C)):
        out[i] = rng.multivariate_hypergeometric(C[i], N) / N
    return out


# ---------------- (A) decomposition: MSE_b(N) = a_b + c_b (1/N - 1/M), exact expectations
def decomposition(ph, f, Mi, idx, nb=20, boot=200, rng=None):
    rng = rng or np.random.default_rng(0)
    ph, f, Mi = ph[idx], f[idx], Mi[idx]
    K = ph.shape[1]
    pairs_p = ph.ravel(); keep = pairs_p >= 1e-3
    err2 = ((f - ph) ** 2).ravel(); bern = (f * (1 - f) * (Mi / (Mi - 1))[:, None]).ravel()
    img = np.repeat(np.arange(len(ph)), K)
    pk, e2, bn, im = pairs_p[keep], err2[keep], bern[keep], img[keep]
    order = np.argsort(pk); bins = np.array_split(order, nb); bid = np.empty(len(pk), int)
    for b, ii in enumerate(bins): bid[ii] = b

    def est(w):
        cnt = np.bincount(bid, w, nb); pm = np.bincount(bid, w * pk, nb) / cnt
        a = np.bincount(bid, w * e2, nb) / cnt; c = np.bincount(bid, w * bn, nb) / cnt
        x, y = np.log(pm), 0.5 * np.log(c)
        xm, ym = np.average(x, weights=cnt), np.average(y, weights=cnt)
        be_noise = np.sum(cnt * (x - xm) * (y - ym)) / np.sum(cnt * (x - xm) ** 2)
        ya = 0.5 * np.log(a + c * 0)  # total-residual exponent at the full-composition target
        ym2 = np.average(ya, weights=cnt)
        be_tot = np.sum(cnt * (x - xm) * (ya - ym2)) / np.sum(cnt * (x - xm) ** 2)
        return be_noise, be_tot, pm, a, c, cnt
    b0 = est(np.ones(len(pk)))
    bs = []
    for _ in range(boot):
        w = np.bincount(rng.integers(0, len(ph), len(ph)), minlength=len(ph)).astype(float)[im]
        r = est(w); bs.append(r[:2])
    bs = np.array(bs)
    tab = pd.DataFrame(dict(bin=np.arange(nb), p_mean=b0[2], a=b0[3], c=b0[4], n=b0[5]))
    return dict(beta_noise=b0[0], beta_noise_lo=np.percentile(bs[:, 0], 2.5), beta_noise_hi=np.percentile(bs[:, 0], 97.5),
                beta_full=b0[1], beta_full_lo=np.percentile(bs[:, 1], 2.5), beta_full_hi=np.percentile(bs[:, 1], 97.5),
                dropped=1 - keep.mean()), tab


rng0 = np.random.default_rng(2024)
perm0 = rng0.permutation(10000)
fit_idx0, rest0 = perm0[:4000], perm0[4000:]
head0 = predictor.SoftmaxHead().fit(feat[fit_idx0], F_full[fit_idx0])
P2_0 = np.maximum(head0.predict(feat), 1e-12); P2_0 /= P2_0.sum(1, keepdims=True)
dec_rows, tabs = [], []
for name, ph, idx in (("i", P1, np.arange(10000)), ("ii", P2_0, rest0)):
    res, tab = decomposition(ph, F_full, M, idx, rng=rng0)
    res.update(predictor=name, n_images=len(idx)); dec_rows.append(res)
    tab["predictor"] = name; tabs.append(tab)
    # share of the N=10 total MSE that is noise, by bin
    tab["noise_share_N10"] = tab.c * (1 / 10 - 1 / M.mean()) / (tab.a + tab.c * (1 / 10 - 1 / M.mean()))
pd.DataFrame(dec_rows).to_csv(out + "_decomposition.csv", index=False)
pd.concat(tabs).to_csv(out + "_decomp_bins.csv", index=False)
print(pd.DataFrame(dec_rows).round(3).to_string(), flush=True)

# ---------------- (B) conformal evaluation
rows, t0 = [], time.time()
SPL = {"i": (0, 2000, 3000, 5000), "ii": (4000, 1000, 2000, 3000)}
for r in range(R):
    rng = np.random.default_rng(777000 + r)
    perm = rng.permutation(10000)
    tg = {N: subsample(N, rng) for N in NS}; tg["full"] = F_full
    for pn in ("i", "ii"):
        nf, nd, nc, nt = SPL[pn]
        fit_i, d_i = perm[:nf], perm[nf:nf + nd]
        c_i, t_i = perm[nf + nd:nf + nd + nc], perm[nf + nd + nc:nf + nd + nc + nt]
        if pn == "i":
            ph = P1
        else:
            h = predictor.SoftmaxHead().fit(feat[fit_i], F_full[fit_i])
            ph = np.maximum(h.predict(feat), 1e-12); ph /= ph.sum(1, keepdims=True)
        for N, yy in tg.items():
            meta = dict(predictor=pn, N=str(N), split=r, family="c10h", K=10)
            rows += runner.evaluate(yy[d_i], ph[d_i], yy[c_i], ph[c_i], yy[t_i], ph[t_i], rng, grid=True, mondrian=True,
                                    volume=(r < 10), nvol=20, nboot=100, meta=meta)
    print(f"split {r+1}/{R} {time.time()-t0:.0f}s", flush=True)
    if r % 5 == 4 or r == R - 1:
        pd.DataFrame(rows).to_csv(out + "_conformal.csv.gz", index=False)
print("HUTIAN_WAKE: e5 done", flush=True)
