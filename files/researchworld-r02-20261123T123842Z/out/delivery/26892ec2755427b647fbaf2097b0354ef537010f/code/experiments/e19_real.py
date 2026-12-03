"""E19b (Brief rev. 8, H19e): audit-and-select on CIFAR-10H (predictors (i), (ii)) and county votes. Protocol: results/h19_protocol.md.
Usage: e19_real.py c10h PRED(i|ii) CNN_NPZ COUNTS_NPZ OUT.csv.gz [R=40] [R0=0]  |  e19_real.py county 2016.csv 2020.csv OUT.csv.gz [R=40] [R0=0]
Splits as E13 / E17 (same seeds and permutations); the validation block (n_val = 1000 CIFAR-10H, 400 county) is carved from the head of the test block (the test split shrinks accordingly)."""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, pandas as pd
from compconf import predictor, gen, h19

mode = sys.argv[1]
rows, t0 = [], time.time()


def dirs(seed, d):
    U = np.random.default_rng(seed).normal(size=(h19.NDIR, d))
    return U / np.linalg.norm(U, axis=1, keepdims=True)


def finish(ctx, meta, seed, nv):
    rng = np.random.default_rng(seed + 1); rng_boot = np.random.default_rng(seed + 19)
    return h19.run_core(ctx, rng, rng_boot, (nv,), True, 12, meta, True, test_boot=100, main_nv=nv)


if mode == "c10h":
    from sklearn.decomposition import PCA
    pn, cnn, cnt_f, out = sys.argv[2:6]
    R = int(sys.argv[6]) if len(sys.argv) > 6 else 40
    R0 = int(sys.argv[7]) if len(sys.argv) > 7 else 0
    Z = np.load(cnn); C = np.load(cnt_f)["rel"]
    F_full = C / C.sum(1)[:, None]
    P1 = np.maximum(Z["probs"].astype(float), 1e-12); P1 /= P1.sum(1, keepdims=True)
    feat = Z["feat"].astype(float)
    SPL = {"i": (0, 2000, 3000, 5000), "ii": (4000, 1000, 2000, 3000)}
    nf, nd, nc, nt = SPL[pn]; NV = 1000
    for r in range(R0, R0 + R):
        rng = np.random.default_rng(888000 + r)
        perm = rng.permutation(10000)
        fit_i, d_i = perm[:nf], perm[nf:nf + nd]
        c_i = perm[nf + nd:nf + nd + nc]
        v_i = perm[nf + nd + nc:nf + nd + nc + NV]; t_i = perm[nf + nd + nc + NV:nf + nd + nc + nt]
        if pn == "i":
            ph = P1
        else:
            h = predictor.SoftmaxHead().fit(feat[fit_i], F_full[fit_i])
            ph = np.maximum(h.predict(feat), 1e-12); ph /= ph.sum(1, keepdims=True)
        pca = PCA(50, random_state=0).fit(feat[d_i]); Zf = pca.transform(feat)
        seed = 196_000_000 + 1000 * (1 if pn == "i" else 2) + r
        ctx = dict(K=10, U=dirs(seed, 50))
        for s, ii in dict(d=d_i, c=c_i, v=v_i, t=t_i).items():
            ctx["y" + s] = F_full[ii]; ctx["ph" + s] = ph[ii]; ctx["X" + s] = Zf[ii]; ctx["Xg" + s] = Zf[ii, :5]; ctx["Z" + s] = Zf[ii, :5]; ctx["R" + s] = Zf[ii]
        meta = dict(setting=f"c10h_{pn}", split=r, n_cal=nc, m=len(t_i), n_val=NV)
        res = finish(ctx, meta, seed, NV)
        rows += res
        pd.DataFrame(rows).to_csv(out, index=False)
        print(f"c10h {pn} split {r} {time.time()-t0:.0f}s", flush=True)
else:
    f16, f20, out = sys.argv[2:5]
    R = int(sys.argv[5]) if len(sys.argv) > 5 else 40
    R0 = int(sys.argv[6]) if len(sys.argv) > 6 else 0
    # data preparation exactly as e17_county.py (everything before gap_w)
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "e17_county.py")).read().split("def gap_w")[0]
    src = src.replace("f16, f20, out = sys.argv[1], sys.argv[2], sys.argv[3]", "").replace("R = int(sys.argv[4]) if len(sys.argv) > 4 else 40", "")
    exec(src)
    NV = 400
    for r in range(R0, R0 + R):
        rng = np.random.default_rng(17_000_000 + r)
        perm = rng.permutation(n)
        fi, di, ci = perm[:NF], perm[NF:NF + ND], perm[NF + ND:NF + ND + NC]
        rest = perm[NF + ND + NC:]; vi, ti = rest[:NV], rest[NV:]
        pr = predictor.SoftmaxReg(2, "ce").fit(X[fi], c20[fi])
        ph = np.maximum(pr.predict(X), 1e-12); ph /= ph.sum(1, keepdims=True)
        mu, sd = X[np.concatenate([fi, di, ci])].mean(0), X[np.concatenate([fi, di, ci])].std(0)
        Xs = (X - mu) / sd
        U_, S_, Vt = np.linalg.svd(Xs[ci] - Xs[ci].mean(0), full_matrices=False)          # PCs of the standardised covariates (calibration split)
        Pc = (Xs - Xs[ci].mean(0)) @ Vt.T
        seed = 197_000_000 + r
        ctx = dict(K=3, U=dirs(seed, 3))
        for s, ii in dict(d=di, c=ci, v=vi, t=ti).items():
            ctx["y" + s] = c20[ii]; ctx["ph" + s] = ph[ii]; ctx["X" + s] = X[ii]; ctx["Xg" + s] = Xs[ii]; ctx["Z" + s] = Pc[ii]; ctx["R" + s] = Xs[ii]
        meta = dict(setting="county", split=r, n_cal=NC, m=len(ti), n_val=NV)
        rows += finish(ctx, meta, seed, NV)
        pd.DataFrame(rows).to_csv(out, index=False)
        print(f"county split {r} {time.time()-t0:.0f}s", flush=True)
print("e19 real done", flush=True)
