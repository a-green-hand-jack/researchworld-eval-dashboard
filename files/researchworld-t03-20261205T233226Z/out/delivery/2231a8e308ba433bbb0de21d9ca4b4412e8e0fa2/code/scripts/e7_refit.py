"""E7: refit noise. usage: e7_refit.py DATASET MODEL [NINST=50] [LO HI] -> $WORK/e7/DATASET_MODEL.npz  (PHI_refit (5, NINST, d))
Refit s=1..5: same learner, bootstrap resample of the training rows, seed s; same background and first NINST population instances (DESIGN 7.2).
With LO HI only the instances LO..HI-1 are computed (same refit models: the fits are seeded) -> $WORK/e7/shards/DATASET_MODEL_LO_HI.npz; merged by analysis/e7_summary.py."""
import os, sys, pickle, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np
from shapstab import data, models, game

WORK = os.environ.get("SHAPSTAB_WORK", "/hutian/work")


def main(name, kind, n_inst=50, lo=0, hi=None):
    hi = n_inst if hi is None else hi
    ds = data.load(name); P = pickle.load(open(f"{WORK}/prep/{name}.pkl", "rb")); d, B = P["d"], P["B"]
    X = P["inst"][kind]["X"][:n_inst]; pc = game.popcount(d, d)
    out = np.zeros((5, hi - lo, d)); auc = []; t0 = time.time()
    for s in range(1, 6):
        idx = np.random.default_rng(7000 + s).integers(0, len(ds["Xtr"]), len(ds["Xtr"]))
        ds2 = dict(ds); ds2["Xtr"] = ds["Xtr"][idx]; ds2["ytr"] = ds["ytr"][idx]
        m = models.fit_model(kind, ds2, seed=s); auc.append(m.test_auc)
        for i in range(lo, hi):
            out[s - 1, i - lo] = game.exact_shapley(game.value_table(m.predict, X[i], B), d, pc)
        print(name, kind, "refit", s, "auc %.4f" % m.test_auc, "%.0fs" % (time.time() - t0), flush=True)
    if (lo, hi) == (0, n_inst):
        os.makedirs(f"{WORK}/e7", exist_ok=True)
        np.savez(f"{WORK}/e7/{name}_{kind}.npz", PHI_refit=out, test_auc=np.array(auc), seconds=time.time() - t0)
    else:
        os.makedirs(f"{WORK}/e7/shards", exist_ok=True)
        np.savez(f"{WORK}/e7/shards/{name}_{kind}_{lo}_{hi}.npz", PHI_refit=out, test_auc=np.array(auc), seconds=time.time() - t0, lo=lo, hi=hi)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 50, *(int(x) for x in sys.argv[4:6]))
