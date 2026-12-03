"""Converged reference target for the MLP where enumeration is too costly (d > ENUM_MAX_D): German Credit, d = 20.

Covert & Lee's paired regression estimator with convergence detection on the same value function
(background m, log-odds output). Two independent reference runs (seeds 101 and 202) are kept so the
reference's own error can be read off their difference, next to its reported standard error.

Usage: python reference.py --dataset german --model MLP --seed 0 --n_inst 100 --validate 20

Primary output is log-odds (common.logit_fn). --validate N also computes the exact enumeration target for the
first N instances (chunked, 2^d coalitions) and reports the converged reference's error against it.
"""
import argparse
import os
import time
import numpy as np
from common import background_and_instances, fit_model, logit_fn
from oracle import CountingModel
from targets import enumerate_target_chunked
import estimators as E

RESULTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")
THRESH = 0.002


def reference_run(f, x, bg, seed):
    """Paired regression with convergence detection; returns values, std, rows."""
    counter = CountingModel(f)
    phi, sd = E.covert_lee_converged(counter, x, bg, seed=seed, thresh=THRESH)
    return phi, sd, counter.rows_requested


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--n_inst", type=int, default=100)
    ap.add_argument("--validate", type=int, default=0)
    args = ap.parse_args()
    bg, inst, inst_idx, feats, numeric = background_and_instances(args.dataset)
    inst, inst_idx = inst[: args.n_inst], inst_idx[: args.n_inst]
    f = logit_fn(fit_model(args.dataset, args.model, args.seed), feats)
    phi1, sd1, phi2, sd2, rows1, rows2 = [], [], [], [], [], []
    t0 = time.time()
    for i, x in enumerate(inst):
        p1, s1, r1 = reference_run(f, x, bg, seed=101 + 1000 * i)
        p2, s2, r2 = reference_run(f, x, bg, seed=202 + 1000 * i)
        phi1.append(p1); sd1.append(s1); rows1.append(r1)
        phi2.append(p2); sd2.append(s2); rows2.append(r2)
        print(f"inst {i+1}/{len(inst)} {time.time()-t0:.0f}s rows={r1},{r2}", flush=True)
    phi = 0.5 * (np.array(phi1) + np.array(phi2))
    out = os.path.join(RESULTS, f"reference_{args.dataset}_{args.model}_s{args.seed}.npz")
    os.makedirs(RESULTS, exist_ok=True)
    np.savez_compressed(out, phi=phi, phi_run1=np.array(phi1), phi_run2=np.array(phi2),
                        std_run1=np.array(sd1), std_run2=np.array(sd2),
                        rows_run1=np.array(rows1), rows_run2=np.array(rows2), inst_idx=inst_idx,
                        fx=f(inst))
    print("saved", out, flush=True)
    if args.validate:
        diffs, ses = [], []
        for i in range(args.validate):
            exact = enumerate_target_chunked(f, inst[i], bg)
            diffs.append(np.abs(phi[i] - exact).max())
            ses.append(np.abs(0.5 * (np.array(sd1[i]) + np.array(sd2[i]))).max())
            print(f"validate inst {i}: max|ref - enum| = {diffs[-1]:.5f}, ref SE max = {ses[-1]:.5f}, "
                  f"run-to-run max|diff| = {np.abs(np.array(phi1[i]) - np.array(phi2[i])).max():.5f}", flush=True)
        np.savez_compressed(out.replace(".npz", "_validation.npz"), max_abs_diff=np.array(diffs),
                            ref_se_max=np.array(ses), n=args.validate)


if __name__ == "__main__":
    main()
