"""Noise floors on German Credit (GBDT): how far the target and the estimator move when only the model seed,
or only the background sample, changes. Every draw uses the same instances; the target is interventional
TreeSHAP in log-odds (exact for GBDT); the estimator is covert_unbiased at COALITIONS coalitions, R reruns
per instance.

Usage: python floors.py retrain --seeds 0 1 2 ... --instances 0 3 7 ...
       python floors.py background --draws 10 --instances 0 3 7 ...
Outputs: ../results/floors/floor_<mode>_german_GBDT.npz, with phi, se, target and the draws' test accuracy.

Retrain draws are kept by an equal-accuracy filter: a model seed counts only when its test accuracy is within
ACC_TOL of seed 0's. Background draws use the seed-0 model on background samples of N_BACKGROUND training rows;
draw 0 is the cell's own background.
"""
import argparse
import json
import os
import numpy as np

from common import background_and_instances, fit_model, load_dataset, logit_fn, N_BACKGROUND
from estimators import covert_lee
from run_cell import derive_seed
from targets import tree_interventional

DATASET, MODEL = "german", "GBDT"
COALITIONS = 2048  # the cell's largest budget, about 1 x shap's default at d = 20
RERUNS = 5
ACC_TOL = 0.01
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "floors")


def estimate_draw(mod, bg, inst, idx, tag, reruns=RERUNS):
    """Target (TreeSHAP, log-odds) and covert_unbiased reruns for each instance under one model and background."""
    _, _, _, _, features, _ = load_dataset(DATASET)
    f = logit_fn(mod, features)
    N, d = len(inst), len(features)
    target = np.zeros((N, d))
    phi = np.zeros((N, reruns, d))
    se = np.zeros((N, reruns, d))
    for i, x in enumerate(inst):
        target[i] = tree_interventional(mod, bg, x)
        for r in range(reruns):
            s = derive_seed("floor", tag, DATASET, MODEL, int(idx[i]), "covert_unbiased", COALITIONS, r)
            phi[i, r], se[i, r] = covert_lee(f, x, bg, COALITIONS, seed=s, unbiased=True)
    return target, phi, se


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["retrain", "background"])
    ap.add_argument("--seeds", type=int, nargs="+", default=list(range(10)), help="model seeds (retrain)")
    ap.add_argument("--draws", type=int, default=10, help="background draws, draw 0 is the cell's own (background)")
    ap.add_argument("--instances", type=int, nargs="+", required=True, help="positions among the first 100 instances")
    ap.add_argument("--reruns", type=int, default=RERUNS)
    args = ap.parse_args()

    bg0, inst_all, inst_idx_all, features, _ = background_and_instances(DATASET)
    pos = np.array(args.instances)
    inst, idx = inst_all[pos], inst_idx_all[pos]
    Xtr, ytr, Xte, yte, _, _ = load_dataset(DATASET)

    targets, phis, ses, accs, tags = [], [], [], [], []
    if args.mode == "retrain":
        seeds = [0] + [s for s in args.seeds if s != 0]
        bg = bg0
        for s in seeds:
            mod = fit_model(DATASET, MODEL, s)
            accs.append(float((mod.predict(Xte) == yte).mean()))
            tags.append(f"retrain{s}")
            t, p, e = estimate_draw(mod, bg, inst, idx, tags[-1], args.reruns)
            targets.append(t); phis.append(p); ses.append(e)
            print(f"seed {s}: test acc {accs[-1]:.4f}, done", flush=True)
        kept = [abs(a - accs[0]) <= ACC_TOL for a in accs]
    else:
        mod = fit_model(DATASET, MODEL, 0)
        accs_one = float((mod.predict(Xte) == yte).mean())
        draws = [bg0]
        rng = np.random.default_rng(1000)
        for k in range(1, args.draws):
            draws.append(Xtr.iloc[rng.choice(len(Xtr), N_BACKGROUND, replace=False)].values.astype(float))
        for k, bg in enumerate(draws):
            accs.append(accs_one)
            tags.append(f"background{k}")
            t, p, e = estimate_draw(mod, bg, inst, idx, tags[-1], args.reruns)
            targets.append(t); phis.append(p); ses.append(e)
            print(f"draw {k}: done", flush=True)
        kept = [True] * len(draws)

    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, f"floor_{args.mode}_{DATASET}_{MODEL}.npz")
    meta = dict(mode=args.mode, dataset=DATASET, model=MODEL, coalitions=COALITIONS, reruns=args.reruns,
                instances=[int(p) for p in pos], inst_idx=[int(v) for v in idx], tags=tags,
                test_accuracy=accs, kept=kept, acc_tol=ACC_TOL,
                n_background=N_BACKGROUND, estimator="covert_unbiased", target="treeshap_raw")
    np.savez_compressed(out, target=np.array(targets), phi=np.array(phis), se=np.array(ses),
                        inst_idx=idx, kept=np.array(kept), accs=np.array(accs), meta=json.dumps(meta))
    with open(out.replace(".npz", ".json"), "w") as fh:
        json.dump(meta, fh, indent=1)
    print("saved", out, flush=True)


if __name__ == "__main__":
    main()
