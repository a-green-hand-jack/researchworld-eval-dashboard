"""R~200 subset: per-instance reliability needs many reruns of the *same* instance. Instances are picked from a finished grid cell,
stratified by the reference's relative top-3 gap (phi* only -- never by anything the rerun results show), n per stratum equal.
Writes results/raw_R200/<cell>/{meta.json, ref.npz, <arm>_m<m>.npz} in the layout of run_cell.py (analysis/build_summary.py reads it unchanged).
usage: python subset_R.py --dataset german --model gbdt --n 20 --R 200 --arms covK,shapKdef
"""
import argparse, json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from run_cell import setup, make_arm, budgets_for, seed_of


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset"); ap.add_argument("--model"); ap.add_argument("--mseed", type=int, default=0)
    ap.add_argument("--n", type=int, default=20); ap.add_argument("--R", type=int, default=200); ap.add_argument("--nb", type=int, default=50)
    ap.add_argument("--arms", default="covK,shapKdef"); ap.add_argument("--src", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "raw"))
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "raw_R200")); ap.add_argument("--strata", type=int, default=5)
    a = ap.parse_args()
    cell = f"{a.dataset}_{a.model}_s{a.mseed}"
    src = f"{a.src}/{cell}"; sm = json.load(open(f"{src}/meta.json")); rz = np.load(f"{src}/ref.npz", allow_pickle=True)
    ref = rz["phi"]; d = sm["d"]
    if ref.shape[1] == 2 * d: ref = ref[:, 1::2]
    top = np.sort(np.abs(ref), 1)[:, ::-1]; gap = (top[:, 2] - top[:, 3]) / (np.abs(ref).max(1) + 1e-12)
    order = np.argsort(gap, kind="stable"); per = a.n // a.strata
    pick = []
    rs = np.random.default_rng(seed_of("subsetR", cell))
    for chunk in np.array_split(order, a.strata):
        pick += sorted(rs.choice(chunk, per, replace=False).tolist())
    pick = np.array(pick)
    out = f"{a.out}/{cell}"; os.makedirs(out, exist_ok=True)
    S = setup(a.dataset, a.model, a.mseed, a.nb, sm["n_inst"]); X, f = S["X"], S["f"]
    assert S["inst"].tolist() == sm["inst"]
    inst = [sm["inst"][i] for i in pick]
    m0, _ = budgets_for(d)
    json.dump(dict(dataset=a.dataset, model=a.model, mseed=a.mseed, d=d, nb=a.nb, n_inst=len(inst), R=a.R, m_default=m0, grid=[m0],
                   auc=S["auc"], inst=inst, arms=a.arms, picked_from=cell, strata=a.strata), open(f"{out}/meta.json", "w"))
    np.savez(f"{out}/ref.npz", **{k: (rz[k][pick] if rz[k].ndim > 0 else rz[k]) for k in rz.files})
    t0 = time.time()
    for arm in a.arms.split(","):
        run = make_arm(arm, S, f, d)
        m = None if arm == "shapKdef" else m0
        fp = f"{out}/{arm}_m{m}.npz"
        if os.path.exists(fp): continue
        PHI = np.zeros((len(inst), a.R, d), np.float32); SEA = np.full_like(PHI, np.nan); EV = np.zeros((len(inst), a.R)); TT = np.zeros_like(EV)
        for i, ix in enumerate(inst):
            for r in range(a.R):
                sd = seed_of("run200", cell, arm, int(ix), r) % (2 ** 31)
                t = time.perf_counter(); o = run(X[ix], m, sd); TT[i, r] = time.perf_counter() - t
                PHI[i, r] = o["phi"]; EV[i, r] = o["n_evals"]
                if o.get("se") is not None: SEA[i, r] = o["se"]
            print(f"[{cell}] {arm} inst {i+1}/{len(inst)} {time.time()-t0:.0f}s", flush=True)
        np.savez(fp, phi=PHI, se=SEA, evals=EV, secs=TT)
    print(f"[{cell}] FINISHED {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
