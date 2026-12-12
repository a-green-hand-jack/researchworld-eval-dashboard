"""Stage 4 (review item: scale beyond d <= 20): two-run reliability of the shap library's Kernel SHAP on real model calls at
d = 262 (Arrhythmia), where no exact reference exists.

usage: python stage_highd.py MODEL I0 I1          (explained instances I0..I1-1 of the 30; parts go to $WORK/highd_parts/)
       python merge_highd.py                      (joins the parts into results/highd/MODEL.npz)
For every instance: budgets m in HD_MULT * d and the shap default 2d + 2048, two settings of the library call
(`plain`: l1_reg=False; `default`: the library's default call, l1 pre-selection of 10 attributes), HD_R independent runs
each; and HD_K runs at m = 128 d (plain) whose mean serves as a large-budget proxy for the exact vector.
Every run calls the real model (50-row background, interventional value function, as in the exact-reference study).
"""
import os, sys, time, warnings
import numpy as np
import shap
from study import *
from models import train, predict_pos

warnings.filterwarnings("ignore")
HD_MULT = (2, 4, 8, 16, 32, 64)
HD_R = 16
HD_K = 10
HD_PROXY_MULT = 128      # 10 runs at 128 d: the mean has the variance of 5 runs at 256 d, and one library call needs half the memory (a call at 256 d allocates 7 GB twice)
HD_N_INST = 30
MODELS_HD = ["lr", "rf", "xgb", "mlp"]


def hd_budgets(d):
    out = {f"c{c}": c * d for c in HD_MULT}
    out["shapdef"] = 2 * d + 2048
    return out


if __name__ == "__main__":
    kind, i0, i1 = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    D = load_task("arrhythmia", seed=SEED)
    fz = D["fz"]
    d = fz.d
    inst = np.sort(np.random.RandomState(SEED + 7).choice(len(D["Cte"]), HD_N_INST, replace=False))
    Xtr = fz.expand(D["Ctr"])
    B = Xtr[np.random.RandomState(SEED + 11).choice(len(Xtr), NB, replace=False)]
    model = train(kind, Xtr, D["ytr"], seed=0)

    def f(C, chunk=20000):          # the 256 d proxy calls evaluate 3.4 M rows at once: predict in pieces to bound memory
        C = np.asarray(C, dtype=float)
        return np.concatenate([predict_pos(model, C[a:a + chunk]) for a in range(0, len(C), chunk)])
    ex = shap.KernelExplainer(f, B)
    bud = hd_budgets(d)
    mi = MODELS_HD.index(kind)
    os.makedirs(f"{WORK}/highd_parts", exist_ok=True)
    t0 = time.time()
    for i in range(i0, i1):
        x = fz.expand(D["Cte"][inst[i]][None, :])
        phi = np.zeros((1, 2, len(bud), HD_R, d), dtype=np.float32)       # [inst, setting (plain, default), budget, run, attr]
        proxy = np.zeros((1, HD_K, d), dtype=np.float32)
        meta = np.zeros((1, 3))                                            # prediction, base value, seconds
        meta[0, 0], meta[0, 1] = f(x)[0], ex.expected_value
        for r in range(HD_K):
            np.random.seed(900000 + (mi * 100 + i) * 10 + r)
            proxy[0, r] = ex.shap_values(x, nsamples=HD_PROXY_MULT * d, silent=True, l1_reg=False)[0]
        for si, kw in enumerate((dict(l1_reg=False), dict())):
            for bi, (lab, m) in enumerate(bud.items()):
                for r in range(HD_R):
                    np.random.seed(1 + (((mi * 100 + i) * 2 + si) * 10 + bi) * 1000 + r)
                    phi[0, si, bi, r] = ex.shap_values(x, nsamples=m, silent=True, **kw)[0]
        meta[0, 2] = time.time() - t0
        np.savez_compressed(f"{WORK}/highd_parts/{kind}_{i}.npz", phi=phi, proxy=proxy, meta=meta,
                            inst=inst[i:i + 1], budgets=np.array(list(bud)), m=np.array(list(bud.values())))
        print(f"HUTIAN_PROGRESS highd {kind} inst {i + 1} done {time.time() - t0:.0f}s", flush=True)
