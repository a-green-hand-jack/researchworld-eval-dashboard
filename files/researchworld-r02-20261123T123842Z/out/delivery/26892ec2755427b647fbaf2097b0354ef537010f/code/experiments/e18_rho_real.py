"""E18b (Brief rev. 6, H18c on real data): rho-hat for CIFAR-10H (both predictors, targets full and N10) and county votes, on the splits of E13 / E17 (same seeds).
Usage: e18_rho_real.py c10h CNN_NPZ COUNTS_NPZ OUT.csv [R=40]  |  e18_rho_real.py county 2016.csv 2020.csv OUT.csv [R=40]
rho-hat = Spearman(sigma-hat, ||y - p-hat||) on a held-out half of the diagnostic split, sigma-hat fitted on the other half (no calibration/test data, no oracle).
CIFAR-10H: the diagnostic split is cut as in E13 into halves A (fits sigma-hat) and B (held out); sigma-hat = embedding ridge on log r ('emb') and on r^2 ('embr'), as E13, plus 'loc' (p-hat features).
County: random halves of the 600 diagnostic counties, sigma-hat poly / gb as in E17 (compconf.h16.rho_hat)."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, pandas as pd
from scipy.stats import spearmanr
from compconf import predictor, gen
from compconf.factorial import _tfun, _ridge_fit, _loc_fit
from compconf.h16 import rho_hat

mode, a1, a2, out = sys.argv[1:5]
R = int(sys.argv[5]) if len(sys.argv) > 5 else 40
rows = []
if mode == "c10h":
    from sklearn.decomposition import PCA
    Z = np.load(a1); C = np.load(a2)["rel"]
    M_ = C.sum(1); F_full = C / M_[:, None]
    P1 = np.maximum(Z["probs"].astype(float), 1e-12); P1 /= P1.sum(1, keepdims=True)
    feat = Z["feat"].astype(float)
    SPL = {"i": (0, 2000, 3000, 5000), "ii": (4000, 1000, 2000, 3000)}
    Teu = _tfun("euc", 1.0)
    def subsample_rows(N_row, rng):
        o = np.empty_like(F_full)
        for i in range(len(C)):
            o[i] = rng.multivariate_hypergeometric(C[i], int(N_row[i])) / N_row[i]
        return o
    for r in range(R):
        rng = np.random.default_rng(888000 + r)          # same stream as e13: perm, grp, then the N10 subsample
        perm = rng.permutation(10000)
        rng.integers(0, 3, 10000)
        tg = {"full": F_full, "N10": subsample_rows(np.full(10000, 10), rng)}
        for pn in ("i", "ii"):
            nf, nd, nc, nt = SPL[pn]
            fit_i, d_i = perm[:nf], perm[nf:nf + nd]
            if pn == "i":
                ph = P1
            else:
                h = predictor.SoftmaxHead().fit(feat[fit_i], F_full[fit_i])
                ph = np.maximum(h.predict(feat), 1e-12); ph /= ph.sum(1, keepdims=True)
            dA, dB = d_i[: nd // 2], d_i[nd // 2:]
            pca = PCA(32, random_state=0).fit(feat[dA]); Zf = pca.transform(feat)
            Emb = lambda ii: np.hstack([np.ones((len(ii), 1)), Zf[ii]])
            for tname, yy in tg.items():
                rr = lambda ii: np.linalg.norm(Teu(yy[ii]) - Teu(ph[ii]), axis=1)
                rA, rB = rr(dA), rr(dB)
                fe = _ridge_fit(Emb(dA), np.log(rA + 1e-12)); fr = _ridge_fit(Emb(dA), rA ** 2)
                fl = _loc_fit(ph[dA], np.log(rA + 1e-12))
                rows.append(dict(predictor=pn, target=tname, split=r, rhohat_emb=float(spearmanr(fe(Emb(dB)), rB)[0]),
                                 rhohat_embr=float(spearmanr(fr(Emb(dB)), rB)[0]), rhohat_loc=float(spearmanr(fl(ph[dB]), rB)[0])))
        print("split", r, flush=True)
        pd.DataFrame(rows).to_csv(out, index=False)
else:
    exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "e17_county.py")).read().split("def gap_w")[0].replace("f16, f20, out = sys.argv[1], sys.argv[2], sys.argv[3]", "f16, f20 = a1, a2").replace("R = int(sys.argv[4]) if len(sys.argv) > 4 else 40", ""))
    Teu = _tfun("euc", 1.0)
    for r in range(R):
        rng = np.random.default_rng(17_000_000 + r)
        perm = rng.permutation(n)
        fi, di = perm[:NF], perm[NF:NF + ND]
        pr = predictor.SoftmaxReg(2, "ce").fit(X[fi], c20[fi])
        ph = np.maximum(pr.predict(X), 1e-12); ph /= ph.sum(1, keepdims=True)
        rd = np.linalg.norm(Teu(c20[di]) - Teu(ph[di]), axis=1)
        rows.append(dict(split=r, **rho_hat(gen.feats(X[di], 3), X[di], rd, np.random.default_rng(17_000_000 + r + 7))))
        pd.DataFrame(rows).to_csv(out, index=False)
print("done", len(rows), flush=True)
