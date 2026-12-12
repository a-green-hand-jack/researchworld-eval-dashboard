"""Run every explainer arm on one (dataset, model, model seed, d) cell and save the per-run outputs.

Usage: python run_cell.py --dataset german --model GBDT --seed 0 --reruns 20 --n_inst 50
       python run_cell.py --dataset arrhythmia --model LR --seed 0 --d 40 --budgets 1024 2048

Primary output is the log-odds of P(y=1|x) (--output logodds). The target is
- enumeration over all 2^d coalitions when d <= ENUM_MAX_D (value table; every model call is a lookup, counted);
- otherwise the closed form (LR) or interventional TreeSHAP in log-odds (GBDT), or for MLP the converged
  reference written by reference.py.
Budgets are coalition counts M (each coalition is evaluated on the m background rows). Budget-aware arms
run at every M; kernel_default runs once per rerun with shap's default arguments (its M is not a choice).
"""
import argparse
import hashlib
import json
import os
import time
import numpy as np

from common import background_and_instances, fit_model, logit_fn, prob_fn, N_BACKGROUND
from oracle import value_table, exact_shapley, RowOracle, CountingModel
from targets import ENUM_MAX_D, enumerate_target, lr_closed_form, tree_interventional
from shap.utils._exceptions import ExplainerError
import estimators as E

RESULTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")
BUDGETS = [512, 1024, 2048, 4096]  # coalitions: ~1/4, 1/2, 1 and 2 x shap's default (2d + 2048) at d = 16-20
# budget-aware arms; kernel_default is the shipped default and is stored apart
ARMS = {
    "kernel_wls": lambda m, x, bg, M, s: E.kernel_shap(m, x, bg, M, seed=s, l1_reg=0),
    "permutation": lambda m, x, bg, M, s: E.permutation_shap(m, x, bg, M, seed=s),
    "covert_paired": lambda m, x, bg, M, s: E.covert_lee(m, x, bg, M, seed=s),
    "covert_unbiased": lambda m, x, bg, M, s: E.covert_lee(m, x, bg, M, seed=s, unbiased=True),
    # opt-in (--arms): SamplingExplainer takes permutation samples, each about 2d coalitions; rows are counted in rows_per_run
    "sampling": lambda m, x, bg, M, s: E.sampling_shap(m, x, bg, max(M // (2 * len(x)), 1), seed=s),
    "leverage_shap": lambda m, x, bg, M, s: E.leverage_shap(m, x, bg, M, seed=s),
}
DEFAULT_ARMS = ["kernel_wls", "permutation", "covert_paired", "covert_unbiased"]


def derive_seed(*keys):
    """Deterministic 32-bit seed from a tuple of keys."""
    h = hashlib.sha256(repr(keys).encode()).digest()
    return int.from_bytes(h[:4], "little")


def exact_target(model_name, model, feats, bg, x, i, ref):
    """Target for instance i when d > ENUM_MAX_D: closed form (LR), TreeSHAP raw (GBDT), reference file (MLP)."""
    if model_name == "LR":
        return lr_closed_form(model, feats, x, bg), "closed_form"
    if model_name == "GBDT":
        return tree_interventional(model, bg, x), "treeshap_raw"
    return ref["phi"][i], "converged_reference"


def tree_additive(model, bg, inst, inst_idx, n):
    """The first n instances on which shap's TreeExplainer passes its additivity check (its sum equals the model's
    output). On Arrhythmia at d = 20 and 279 the check fails on a few instances (the sum is off by 0.03 to 0.3
    log-odds), so the target there is not the model's value; those instances are skipped and listed in the meta,
    and the next instances of the draw take their place."""
    keep, skipped = [], []
    for j in range(len(inst)):
        if len(keep) == n:
            break
        try:
            tree_interventional(model, bg, inst[j])
            keep.append(j)
        except ExplainerError:
            skipped.append(int(inst_idx[j]))
    return inst[keep], inst_idx[keep], skipped


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--d", type=int, default=None, help="arrhythmia: number of attributes (nested subsets)")
    ap.add_argument("--output", default="logodds", choices=["logodds", "prob"])
    ap.add_argument("--reruns", type=int, default=20)
    ap.add_argument("--n_inst", type=int, default=50)
    ap.add_argument("--depth", type=int, default=3, help="GBDT max depth (the interaction dial: 1, 3, 6)")
    ap.add_argument("--budgets", type=int, nargs="+", default=BUDGETS)
    ap.add_argument("--arms", nargs="+", default=DEFAULT_ARMS, choices=list(ARMS))
    ap.add_argument("--instances", type=int, nargs="+", default=None,
                    help="positions among the first n_inst instances (the R = 200 subset); reruns 0..19 match the full cell")
    ap.add_argument("--skip_default", action="store_true", help="do not run shap's default (saved as NaN)")
    ap.add_argument("--m", type=int, default=N_BACKGROUND, help="background rows (the background-size sweep; default 50)")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    bg, inst, inst_idx, feats, numeric = background_and_instances(args.dataset, args.d, args.m)
    d = len(feats)
    enum = d <= ENUM_MAX_D
    mod = fit_model(args.dataset, args.model, args.seed, args.d, args.depth)
    skipped = []
    if args.model == "GBDT" and not enum and args.output == "logodds":
        inst, inst_idx, skipped = tree_additive(mod, bg, inst, inst_idx, args.n_inst)
    else:
        inst, inst_idx = inst[: args.n_inst], inst_idx[: args.n_inst]
    if args.instances:
        inst, inst_idx = inst[args.instances], inst_idx[args.instances]
    N = len(inst)
    budgets = list(args.budgets)
    f = logit_fn(mod, feats) if args.output == "logodds" else prob_fn(mod, feats)
    fx = f(inst)
    ref = None
    if args.output == "logodds" and not enum and args.model == "MLP":
        ref = np.load(os.path.join(RESULTS, f"reference_{args.dataset}_{args.model}_s{args.seed}.npz"))
    if args.output == "prob" and not enum:
        raise SystemExit("probability output needs enumeration (d <= ENUM_MAX_D)")

    names = list(args.arms)
    A, B, R = len(names), len(budgets), args.reruns
    phi = np.full((N, A, B, R, d), np.nan)
    se = np.full_like(phi, np.nan)
    rows = np.zeros((N, A, B, R), dtype=np.int64)
    phi_def = np.full((N, R, d), np.nan)
    rows_def = np.zeros((N, R), dtype=np.int64)
    target = np.zeros((N, d))
    method = None
    check = []
    t0 = time.time()

    for i in range(N):
        x = inst[i]
        if enum:
            v, trows, tpred = value_table(f, x, bg)
            target[i] = exact_shapley(v, d)
            model = RowOracle(trows, tpred)
            method = "enumeration"
            if i == 0 and args.model == "LR":
                check.append(("closed_form_vs_enum_max_abs", float(np.abs(lr_closed_form(mod, feats, x, bg) - target[i]).max())))
            if i == 0 and args.model == "GBDT" and args.output == "logodds":
                check.append(("treeshap_vs_enum_max_abs", float(np.abs(tree_interventional(mod, bg, x) - target[i]).max())))
        else:
            target[i], method = exact_target(args.model, mod, feats, bg, x, i, ref)
            model = CountingModel(f)
        for a, name in enumerate(names):
            for b, M in enumerate(budgets):
                for r in range(R):
                    s = derive_seed(args.dataset, args.model, args.seed, args.d, int(inst_idx[i]), name, M, r)
                    model.rows_requested = 0
                    p, sd = ARMS[name](model, x, bg, M, s)
                    phi[i, a, b, r] = p
                    if sd is not None:
                        se[i, a, b, r] = sd
                    rows[i, a, b, r] = model.rows_requested
        for r in range(R if not args.skip_default else 0):
            s = derive_seed(args.dataset, args.model, args.seed, args.d, int(inst_idx[i]), "kernel_default", r)
            model.rows_requested = 0
            p, _ = E.kernel_shap_default(model, x, bg, seed=s)
            phi_def[i, r] = p
            rows_def[i, r] = model.rows_requested
        print(f"inst {i+1}/{N} done, {time.time()-t0:.0f}s", flush=True)

    out = args.out or os.path.join(
        RESULTS, f"cell_{args.dataset}{'' if args.d is None else f'_d{args.d}'}_{args.model}"
                 f"{'' if args.depth == 3 else f'_depth{args.depth}'}_s{args.seed}_{args.output}.npz")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    meta = dict(dataset=args.dataset, model=args.model, seed=args.seed, d=d, output=args.output,
                n_background=len(bg), n_inst=N, reruns=R, target_method=method,
                instances=None if args.instances is None else [int(p) for p in args.instances],
                skip_default=args.skip_default, depth=args.depth, skipped_additivity=skipped,
                exact_enumeration=enum, checks=check, budgets=budgets, arms=names,
                seconds=round(time.time() - t0, 1))
    np.savez_compressed(out, phi=phi, se=se, rows=rows, phi_default=phi_def, rows_default=rows_def,
                        target=target, fx=fx, inst_idx=inst_idx, arms=np.array(names),
                        budgets=np.array(budgets), meta=json.dumps(meta))
    with open(out.replace(".npz", ".json"), "w") as fh:
        json.dump(meta, fh, indent=1)
    print("saved", out, flush=True)


if __name__ == "__main__":
    main()
