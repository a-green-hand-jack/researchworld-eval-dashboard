"""C3 yardstick: attribution variation from (i) background resampling, (ii) seed-only retraining, (iii) bootstrap retraining, each with the
explainer run at a high budget (E1, l1_reg=False, NS coalitions) so the explainer noise is small beside the source being measured.
Usage: 05_yardstick.py <dataset> <model>   ->  results/yardstick/<dataset>_<model>.npz   (K models/backgrounds per source, first N_INST pool instances)"""
import sys, os, pickle, time, zlib
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from common import *
from sklearn.metrics import roc_auc_score
K, N_INST, NS = int(os.environ.get("YS_K", 10)), int(os.environ.get("YS_N", 30)), int(os.environ.get("YS_NS", 8192))

def sid(*a): return int(np.random.SeedSequence([zlib.crc32(str(x).encode()) for x in a]).generate_state(1)[0] % 2**31)

def main(name, kind):
    A = pickle.load(open(f"{ART}/{name}.pkl", "rb")); B0 = A["B"]; d = B0.shape[1]
    md = A["models"][kind]; mdl0 = md["model"]; Xtr, ytr, Xte, yte = A["Xtr"], A["ytr"], A["Xte"], A["yte"]
    ids = [int(i) for i in md["pool"][:N_INST]]; X = Xte[ids]
    out_fn = f"results/yardstick/{name}_{kind}.npz"; os.makedirs("results/yardstick", exist_ok=True)
    if os.path.exists(out_fn): return
    def phis(mdl, B, tag):
        e = KernelE1(mdl, B); res = np.zeros((len(X), d))
        for i, x in enumerate(X): res[i] = e.explain(x, NS, sid(name, kind, tag, i))[0]
        return res
    t0 = time.time(); rec = dict(ids=np.array(ids), d=d, NS=NS, K=K)
    rec["orig"] = np.stack([phis(mdl0, B0, ("orig", j)) for j in range(2)])           # two runs, original model: explainer floor at NS
    rec["auc_orig"] = md["auc"]
    # (i) background resampling: same model, K different 100-row backgrounds from the training set
    rng = np.random.default_rng(sid(name, kind, "bg"))
    rec["bg"] = np.stack([phis(mdl0, Xtr[rng.choice(len(Xtr), M_BG, replace=False)], ("bg", j)) for j in range(K)])
    print(name, kind, "bg done %.0fs" % (time.time() - t0), flush=True)
    # (ii) seed-only retraining (same data; LR is deterministic, so identical to the original by construction)
    if kind == "lr":
        rec["seed"] = np.repeat(rec["orig"][:1], K, 0); rec["auc_seed"] = np.full(K, md["auc"])
    else:
        ph, au = [], []
        for j in range(K):
            m = Model(kind, Xtr, ytr, A["cat_idx"], seed=1 + j)
            au.append(roc_auc_score(yte, m.pipe.predict_proba(Xte)[:, 1])); ph.append(phis(m, B0, ("seed", j)))
        rec["seed"], rec["auc_seed"] = np.stack(ph), np.array(au)
    print(name, kind, "seed done %.0fs" % (time.time() - t0), flush=True)
    # (iii) bootstrap retraining (rows resampled with replacement from the training set; background fixed)
    ph, au = [], []
    for j in range(K):
        ix = np.random.default_rng(sid(name, kind, "boot", j)).integers(0, len(Xtr), len(Xtr))
        m = Model(kind, Xtr[ix], ytr[ix], A["cat_idx"], seed=100 + j)
        au.append(roc_auc_score(yte, m.pipe.predict_proba(Xte)[:, 1])); ph.append(phis(m, B0, ("boot", j)))
    rec["boot"], rec["auc_boot"] = np.stack(ph), np.array(au)
    rec["wall_s"] = time.time() - t0
    np.savez_compressed(out_fn, **rec); print(name, kind, "done %.0fs" % rec["wall_s"], flush=True)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
