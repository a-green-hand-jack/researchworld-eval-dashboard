"""Run one cell: (dataset, model, model-seed). Saves raw attributions for every instance x arm x budget x rerun.

usage: python run_cell.py --dataset german --model gbdt --mseed 0 --out ../results/raw
"""
import argparse, json, os, sys, time, hashlib
import numpy as np
os.environ["TQDM_DISABLE"] = "1"
sys.path.insert(0, os.path.dirname(__file__))
from data import load
from models import fit_model, predict_fn
from game import Game, exact_shapley
import estimators as E
import shaplib as SL

TREES = ("gbdt", "rf")


def seed_of(*a):
    return int(hashlib.sha256("|".join(map(str, a)).encode()).hexdigest()[:8], 16)


def setup(dataset, model, mseed, nb=50, n_inst=100, pool=20000):
    X, y, names, cat = load(dataset)
    rs = np.random.default_rng(seed_of("split", dataset))
    idx = rs.permutation(len(X))[:pool]
    ntr = int(0.7 * len(idx)); tr, te = idx[:ntr], idx[ntr:]
    m = fit_model(model, X[tr], y[tr], cat, mseed)
    f = predict_fn(m)
    rb = np.random.default_rng(seed_of("bg", dataset))
    B = X[tr][rb.choice(len(tr), nb, replace=False)]
    ri = np.random.default_rng(seed_of("inst", dataset))
    inst = te[ri.permutation(len(te))[:n_inst]]
    from sklearn.metrics import roc_auc_score
    auc = float(roc_auc_score(y[te], f(X[te])))
    return dict(X=X, y=y, names=names, cat=cat, model=m, f=f, B=B, inst=inst, auc=auc, tr=tr, te=te)


def reference(S, x, dataset, model, d, rng_seed, perms=40000):
    """Target phi*(x; B). Returns (phi, kind, se or None)."""
    f, B, m = S["f"], S["B"], S["model"]
    if d <= 12:
        return exact_shapley(Game(f, x, B)), "exact", None
    if model in TREES:
        return SL.shap_tree(m, x, B), "treeshap", None
    # converged reference: two independent antithetic-permutation runs of large size
    outs = [E.permutation_antithetic(Game(f, x, B), perms, np.random.default_rng(seed_of("ref", rng_seed, j)))
            for j in range(2)]
    phi = 0.5 * (outs[0]["phi"] + outs[1]["phi"])
    se = 0.5 * np.sqrt(outs[0]["se"] ** 2 + outs[1]["se"] ** 2)
    return phi, "converged", se


def make_arm(arm, S, f, d):
    B = S["B"]
    def run(x, m, seed):
        if arm == "shapK": o = SL.shap_kernel(f, x, B, m, seed)
        elif arm == "shapKdef": o = SL.shap_kernel_default(f, x, B, seed)
        elif arm == "shapP": o = SL.shap_permutation(f, x, B, m, seed)
        elif arm == "shapS": o = SL.shap_sampling(f, x, B, max(1, m * len(B) // (2 * d)), seed)
        else:
            g = Game(f, x, B); r = np.random.default_rng(seed)
            fn = dict(covK=E.kernelshap_regression, unb=E.unbiased_kernelshap, lev=E.leverage_shap,
                      perm=E.permutation_antithetic)[arm]
            o = fn(g, m, r); o["n_evals"] = g.n_evals - (B.shape[0] + 1)
        return o
    return run


def budgets_for(d):
    m0 = min(2 * d + 2048, 2 ** d - 2)
    return m0, sorted({max(2 * d + 2, int(m0 * q)) for q in (1 / 16, 1 / 4, 1)} | ({int(m0 * 4)} if m0 == 2 * d + 2048 else set()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset"); ap.add_argument("--model"); ap.add_argument("--mseed", type=int, default=0)
    ap.add_argument("--n_inst", type=int, default=100); ap.add_argument("--R", type=int, default=20)
    ap.add_argument("--nb", type=int, default=50)
    ap.add_argument("--ref_perms", type=int, default=40000, help="permutations per replicate of the provisional converged reference (LR; replaced by make_ref.py)")
    ap.add_argument("--arms", default="shapK,shapP,covK")
    ap.add_argument("--maxbudget", type=float, default=1e9, help="skip budgets above this multiple of default")
    ap.add_argument("--minbudget", type=float, default=0.0, help="skip budgets below this multiple of default")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "raw"))
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    cell = f"{a.dataset}_{a.model}_s{a.mseed}{a.tag}"
    out = f"{a.out}/{cell}"; os.makedirs(out, exist_ok=True)
    t0 = time.time()
    S = setup(a.dataset, a.model, a.mseed, a.nb, a.n_inst)
    d = S["X"].shape[1]; X, f = S["X"], S["f"]
    m0, grid = budgets_for(d)
    grid = [m for m in grid if a.minbudget * m0 <= m <= a.maxbudget * m0]
    json.dump(dict(dataset=a.dataset, model=a.model, mseed=a.mseed, d=d, nb=a.nb, n_inst=a.n_inst, R=a.R, m_default=m0,
                   grid=grid, auc=S["auc"], inst=S["inst"].tolist(), arms=a.arms), open(f"{out}/meta.json", "w"))
    # references
    rp = f"{out}/ref.npz"
    if not os.path.exists(rp):
        R_, K_, SE_ = [], [], []
        for i, ix in enumerate(S["inst"]):
            p, k, se = reference(S, X[ix], a.dataset, a.model, d, (a.dataset, a.model, a.mseed, int(ix)), a.ref_perms)
            R_.append(p); K_.append(k); SE_.append(np.full(d, np.nan) if se is None else se)
        np.savez(rp, phi=np.array(R_), kind=np.array(K_), se=np.array(SE_), fx=f(X[S["inst"]]))
    print(f"[{cell}] ref done {time.time()-t0:.0f}s auc={S['auc']:.3f} grid={grid}", flush=True)
    for arm in [q for q in a.arms.split(",") if q and q != "none"]:
        run = make_arm(arm, S, f, d)
        bl = [None] if arm == "shapKdef" else grid
        for m in bl:
            fp = f"{out}/{arm}_m{m}.npz"
            if os.path.exists(fp): continue
            PHI = np.zeros((a.n_inst, a.R, d), np.float32); SEA = np.full((a.n_inst, a.R, d), np.nan, np.float32)
            EV = np.zeros((a.n_inst, a.R)); TT = np.zeros((a.n_inst, a.R))
            for i, ix in enumerate(S["inst"]):
                for r in range(a.R):
                    sd = seed_of("run", cell, arm, m, int(ix), r) % (2 ** 31)
                    t = time.perf_counter(); o = run(X[ix], m, sd); TT[i, r] = time.perf_counter() - t
                    PHI[i, r] = o["phi"]; EV[i, r] = o["n_evals"]
                    if o.get("se") is not None: SEA[i, r] = o["se"]
            np.savez(fp, phi=PHI, se=SEA, evals=EV, secs=TT)
            print(f"[{cell}] {arm} m={m} done {time.time()-t0:.0f}s  evals/B={EV.mean()/a.nb:.0f} s/run={TT.mean():.3f}", flush=True)
    print(f"[{cell}] FINISHED {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
