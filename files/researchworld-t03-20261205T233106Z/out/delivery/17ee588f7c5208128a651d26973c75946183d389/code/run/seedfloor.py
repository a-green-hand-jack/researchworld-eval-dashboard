"""Stage 2 (Claim C5): retrain-seed attribution multiplicity at equal accuracy.
usage: seedfloor.py DATASET MODEL SEED_LO SEED_HI N_INST   (seeds SEED_LO..SEED_HI-1)
Trains the model with learner seed SEED on a random 90% training subsample (so that deterministic learners such
as LR vary too), reports its test AUC, computes the exact/converged protocol-F reference for the first N_INST
prepared instances (same instances, same background as the primary model), and one shap_default and one shap_l1off
run at the library-default budget per instance.
Writes $SHAPREL_OUT/seedfloor/<dataset>_<model>_<seed>.npz"""
import sys, time, pickle, os; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent / "src"))
import numpy as np
import data, models, shapley as S
from setup_cell import *
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from run_grid import EXPLAINERS, run_seed

dn, mn, s_lo, s_hi, n_inst = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
with open(cell_path(dn, mn), "rb") as fh:
    rec = pickle.load(fh)["rec"]
D = data.load(dn); Xtr, ytr, Xte, yte = split(D)
for seed in range(s_lo, s_hi):
    model = fit_model(dn, mn, Xtr, ytr, D.card, seed=seed, subsample=0.9)
    auc = models.auc(model, Xte[:10000], yte[:10000])
    n = min(n_inst, len(rec["idx"])); X, bg, d = rec["X"][:n], rec["bgF"], rec["d"]
    m_def = S.library_default_m(d)
    phi = np.zeros((n, d)); runs = {k: np.zeros((n, d)) for k in ("shap_default", "shap_l1off")}
    t0 = time.time()
    for i in range(n):
        phi[i], kind = reference(model, X[i], bg, d, 2 ** 15, np.random.default_rng(BASE_SEED + 70000 + 1000 * seed + i))
        for ex in runs:
            runs[ex][i] = EXPLAINERS[ex](models.Counted(model), X[i], bg, m_def, run_seed(dn, mn, "floor", ex, seed, i))
        if i % 10 == 0: print(dn, mn, seed, i, f"{time.time()-t0:.0f}s", flush=True)
    os.makedirs(os.path.join(OUT, "seedfloor"), exist_ok=True)
    np.savez_compressed(os.path.join(OUT, "seedfloor", f"{dn}_{mn}_{seed}.npz"), phi=phi, auc=auc, kind=kind,
                        prob=models.to_prob(model, model(X)), m_default=m_def, **{"run_" + k: v for k, v in runs.items()})
    print("done", auc, f"{time.time()-t0:.0f}s")
