"""Real-data experiments on CIFAR-10 softmax outputs.

Exp C: compositional targets = CIFAR-10H human label distributions (10k test images, ~50 annotators each);
       predictor = CNN softmax (raw and temperature-scaled).  Random aux/cal/test splits of the 10k pool.
Exp D: hard-label classification on the same pool: LAC / APS / RAPS vs. label sets induced by simplex regions
       (one-hot target e_c in R(x)); includes exact-identity checks.
python -I cifar_cp.py results/cifar data_raw/cifar10h [--splits 100]
"""
import sys, os, json, argparse, time, csv
import numpy as np
from scipy.special import softmax, logsumexp
from scipy.optimize import minimize_scalar
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cp_lib as C

ap = argparse.ArgumentParser()
ap.add_argument("outdir"); ap.add_argument("h10dir")
ap.add_argument("--splits", type=int, default=100)
ap.add_argument("--only", default="CD")
a = ap.parse_args()
ALPHA = 0.1; MASTER = 20261122
d = np.load(os.path.join(a.outdir, "cifar_cnn_outputs.npz"))
lv, yv, lt, yt = d["logits_val"], d["y_val"], d["logits_test"], d["y_test"]
H = np.load(os.path.join(a.h10dir, "probs.npy"), allow_pickle=False)
Hc = np.load(os.path.join(a.h10dir, "counts.npy"), allow_pickle=False)
assert H.shape == (10000, 10) and np.allclose(H.sum(1), 1)

# temperature scaling on the 5k held-out *training* images (hard labels); the 10k test pool is never used for fitting
nll = lambda T: -np.log(softmax(lv / T, 1)[np.arange(len(yv)), yv] + 1e-12).mean()
T = float(minimize_scalar(nll, bounds=(0.3, 5), method="bounded").x)
preds = {"raw": softmax(lt, 1), "temp": softmax(lt / T, 1)}
info = dict(T=T, test_acc=float((lt.argmax(1) == yt).mean()), val_acc=float((lv.argmax(1) == yv).mean()),
            human_modal_agree=float((H.argmax(1) == yt).mean()), human_zero_frac=float((H == 0).mean()),
            counts_min=int(Hc.sum(1).min()), counts_max=int(Hc.sum(1).max()),
            cnn_vs_human_modal=float((lt.argmax(1) == H.argmax(1)).mean()),
            mean_l1_cnn_human={k: float(np.abs(v - H).sum(1).mean()) for k, v in preds.items()})
# ECE (15 bins) on test hard labels
for k, v in preds.items():
    conf = v.max(1); corr = (v.argmax(1) == yt); e = 0.0
    for lo in np.linspace(0, 1, 16)[:-1]:
        m = (conf > lo) & (conf <= lo + 1 / 15)
        if m.any(): e += m.mean() * abs(corr[m].mean() - conf[m].mean())
    info[f"ece_{k}"] = float(e)
json.dump(info, open(os.path.join(a.outdir, "cifar_info.json"), "w"), indent=1); print(info, flush=True)


# ------------------------------------------------------------------------------------ Exp C
def run_C():
    rows = []; t0 = time.time()
    for pname, P in preds.items():
        for ncal in (500, 2000):
            for sp in range(a.splits):
                rng = np.random.default_rng(np.random.SeedSequence([MASTER, 4, 0, 0 if pname == "raw" else 1, ncal, sp]))
                perm = rng.permutation(len(P)); aux, cal, te = perm[:1000], perm[1000:1000 + ncal], perm[1000 + ncal:]
                ms = C.default_methods(use_x=False)
                for m in ms:
                    if m.needs_aux: m.fit_aux(H[aux], P[aux], None)
                res = C.evaluate_methods(ms, H[cal], P[cal], None, H[te], P[te], None, ALPHA, rng)
                for mn, r in res.items():
                    row = dict(pred=pname, ncal=ncal, split=sp, method=mn, cov=r["cov"], cov_rand=r["cov_rand"], q=r["q"], mms=r["mms"])
                    row.update({f"bin{b}": v for b, v in enumerate(r["bins"])}); rows.append(row)
            print("C", pname, ncal, f"{time.time()-t0:.0f}s", flush=True)
    with open(os.path.join(a.outdir, "cifarH_results.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)


# ------------------------------------------------------------------------------------ Exp D
def cum_scores(P, U, lam=0.0, kreg=0):
    """APS/RAPS (randomised) score of every class: cumulative mass up to and including the class, minus U*p_c,
    plus RAPS penalty lam*max(0, rank-kreg) with 1-based rank."""
    order = np.argsort(-P, 1); Ps = np.take_along_axis(P, order, 1); cs = np.cumsum(Ps, 1)
    S_sorted = cs - U[:, None] * Ps + lam * np.maximum(0, np.arange(1, P.shape[1] + 1)[None, :] - kreg)
    S = np.empty_like(S_sorted); np.put_along_axis(S, order, S_sorted, 1); return S

def run_D():
    rows = []; t0 = time.time(); ident = []
    eye = np.eye(10)
    for pname, P in preds.items():
        ncal = 2000
        for sp in range(a.splits):
            rng = np.random.default_rng(np.random.SeedSequence([MASTER, 4, 1, 0 if pname == "raw" else 1, ncal, sp]))
            perm = rng.permutation(len(P)); cal, te = perm[:ncal], perm[ncal:]
            Pc, Pt, yc, ytt = P[cal], P[te], yt[cal], yt[te]
            sets = {}
            # LAC
            sc = 1 - Pc[np.arange(ncal), yc]; q = C.conformal_quantile(sc, ALPHA); sets["LAC"] = (1 - Pt) <= q
            # APS / RAPS (randomised)
            for nm, lam, kr in (("APS", 0.0, 0), ("RAPS", 0.01, 2)):
                Uc, Ut = rng.random(ncal), rng.random(len(te))
                S = cum_scores(Pc, Uc, lam, kr)[np.arange(ncal), yc]; q = C.conformal_quantile(S, ALPHA)
                sets[nm] = cum_scores(Pt, Ut, lam, kr) <= q
            # simplex-region induced sets: class c kept iff e_c in R(x)
            for m in (C.L2(), C.L1(), C.Linf(), C.Hell(), C.Ait(), C.KL()):
                sc = m.raw(eye[yc], Pc); q = C.conformal_quantile(sc, ALPHA)
                sets[m.name] = np.stack([m.raw(np.broadcast_to(eye[c], Pt.shape), Pt) <= q for c in range(10)], 1)
            bins = C.slice_bins(Pt, 5)
            for nm, S in sets.items():
                cov = S[np.arange(len(te)), ytt]
                cls_cov = [cov[ytt == c].mean() for c in range(10)]
                row = dict(pred=pname, split=sp, method=nm, cov=cov.mean(), size=S.sum(1).mean(), empty=(S.sum(1) == 0).mean(),
                           min_class_cov=min(cls_cov), same_as_LAC=(S == sets["LAC"]).all(1).mean())
                row.update({f"bin{b}": cov[bins == b].mean() for b in range(5)}); rows.append(row)
            # identity check: L2 set rule  2 p_c >= 1 + ||p||^2 - q^2
            m = C.L2(); q = C.conformal_quantile(m.raw(eye[yc], Pc), ALPHA)
            alt = (2 * Pt >= 1 + (Pt ** 2).sum(1, keepdims=True) - q ** 2 - 1e-12)
            ident.append(float((alt == sets["L2"]).all(1).mean()))
        print("D", pname, f"{time.time()-t0:.0f}s", flush=True)
    with open(os.path.join(a.outdir, "cifar_labels_results.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    json.dump(dict(L2_set_rule_identity_min=float(min(ident))), open(os.path.join(a.outdir, "cifar_identities.json"), "w"))


if "D" in a.only: run_D()
if "C" in a.only: run_C()
