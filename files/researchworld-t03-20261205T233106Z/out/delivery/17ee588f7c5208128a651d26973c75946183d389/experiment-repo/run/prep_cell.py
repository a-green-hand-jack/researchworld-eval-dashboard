"""Stage 0: train the primary model, choose instances, compute protocol-F and protocol-R references.
usage: prep_cell.py DATASET MODEL N_RAND N_BOUND"""
import sys, time, pickle; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent / "src"))
import numpy as np
import data, models, shapley as S
from setup_cell import *

dn, mn, n_rand, n_bound = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
D = data.load(dn)
Xtr, ytr, Xte, yte = split(D)
model = fit_model(dn, mn, Xtr, ytr, D.card, seed=0)
auc = models.auc(model, Xte[:10000], yte[:10000])
bgF = make_bg(Xtr, K_BG, BASE_SEED + 1)
K_r = 300 if (dn == "german" and mn == "mlp") else min(K_REF, len(Xtr))  # German MLP: converged ref is costly
bgR = make_bg(Xtr, K_r, BASE_SEED + 2)
idx, stratum, prob = choose_instances(model, Xte, n_rand, n_bound, BASE_SEED + 3)
X = Xte[idx]
print(f"{dn} {mn} d={D.d} AUC={auc:.4f} n_inst={len(idx)} (rand {np.sum(stratum==0)}, boundary {np.sum(stratum==1)})", flush=True)
conv_m = 2 ** 15
phiF = np.zeros((len(idx), D.d)); phiR = np.zeros((len(idx), D.d)); kindF = kindR = None
t0 = time.time()
for i, x in enumerate(X):
    phiF[i], kindF = reference(model, x, bgF, D.d, conv_m, np.random.default_rng(BASE_SEED + 10 + i))
    phiR[i], kindR = reference(model, x, bgR, D.d, conv_m, np.random.default_rng(BASE_SEED + 5000 + i))
    if i % 20 == 0: print(i, f"{time.time()-t0:.0f}s", flush=True)
# base values / outputs for the additivity check
vF = model(bgF).mean(); fx = model(X)
rec = dict(dataset=dn, model=mn, d=D.d, auc=auc, idx=idx, stratum=stratum, prob=prob, X=X, bgF=bgF, bgR=bgR,
           phiF=phiF, phiR=phiR, kindF=kindF, kindR=kindR, fx=fx, base_F=vF, scale=model.scale,
           names=D.names, card=D.card, n_train=len(Xtr))
add_err = np.abs(phiF.sum(1) - (fx - vF)).max()
print("max additivity error (phiF)", add_err, kindF, kindR, f"total {time.time()-t0:.0f}s")
with open(cell_path(dn, mn), "wb") as fh:
    pickle.dump(dict(rec=rec, model=model), fh)
