"""Per-case scores of every run of a cell against the exact value. usage: score_cell.py DATASET MODEL
-> $WORK/scores/DATASET_MODEL.npz with arrays [claim]_[est] of shape (instances, repeats, budgets)."""
import os, sys, glob
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
from metrics import claim_scores, topk_order

WORK = os.environ.get("SHAPSTAB_WORK", "/hutian/work")
EST = ("ks", "ks_cl", "perm")


def main(name, kind, lib_only=False):
    z = np.load(f"{WORK}/runs/{name}_{kind}.npz")
    PHI = z["PHI"]; n_inst, d = PHI.shape; R = int(z["R"]); budgets = z["budgets"]
    out = dict(budgets=budgets, R=R, d=d)
    a = np.sort(np.abs(PHI), axis=1)[:, ::-1]
    out["gap_rel"] = (a[:, 0] - a[:, 1]) / a[:, 0]
    out["top1_ref"] = np.abs(PHI).argmax(1)
    sets = [(e, z[f"{e}_phi"].astype(np.float64), z[f"{e}_n"]) for e in EST]
    if lib_only:  # keep the stored scores of the three sampling estimators, redo only the library
        old = np.load(f"{WORK}/scores/{name}_{kind}.npz")
        out = {k: old[k] for k in old.files if not k.endswith("__lib")}
        sets = []
    L = None
    for sub in ("runs_lib", "runs_lib2"):  # runs_lib2: German, other budgets at R=20; budgets/instances not run stay NaN
        libf = sorted(glob.glob(f"{WORK}/{sub}/{name}_{kind}_*_*.npz"), key=lambda f: int(f.split("_")[-2]))
        if not libf:
            continue
        zz = [np.load(f) for f in libf]
        Rm = max(x["phi"].shape[1] for x in zz)
        A = np.full((n_inst, Rm, len(budgets), d), np.nan)
        for x in zz:
            A[int(x["lo"]):int(x["hi"]), :x["phi"].shape[1]] = x["phi"]
        L = A if L is None else np.where(np.isnan(L), A[:, :L.shape[1]] if A.shape[1] >= L.shape[1] else np.pad(A, ((0, 0), (0, L.shape[1] - A.shape[1]), (0, 0), (0, 0)), constant_values=np.nan), L)
    if L is not None:
        sets.append(("lib", L, np.minimum(budgets, (1 << d) - 2)))
    for e, phi, nre in sets:
        R = phi.shape[1]
        res = {}
        for i in range(n_inst):
            s = claim_scores(phi[i], PHI[i])
            valid = ~np.isnan(phi[i]).any(-1)
            top = topk_order(np.nan_to_num(phi[i]), 5)
            ag1 = top[0::2, :, 0] == top[1::2, :, 0]
            ag3 = np.array([[set(top[2 * r, b, :3]) == set(top[2 * r + 1, b, :3]) for b in range(len(budgets))]
                            for r in range(R // 2)])
            s["agree2_top1"] = ag1.astype(np.float32); s["agree2_top3set"] = ag3.astype(np.float32)
            for k, v in s.items():
                vv = np.array(v, dtype=np.float32)
                if vv.shape[:2] == (R, len(budgets)):
                    vv[~valid] = np.nan
                else:
                    vv[~valid[0::2]] = np.nan
                res.setdefault(k, []).append(vv)
        for k, v in res.items():
            out[f"{k}__{e}"] = np.stack(v)
        out[f"n__{e}"] = nre
    os.makedirs(f"{WORK}/scores", exist_ok=True)
    np.savez_compressed(f"{WORK}/scores/{name}_{kind}.npz", **out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], lib_only="--lib-only" in sys.argv)
