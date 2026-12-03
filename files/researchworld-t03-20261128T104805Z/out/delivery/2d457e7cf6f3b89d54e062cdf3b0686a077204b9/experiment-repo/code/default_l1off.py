"""shap's default KernelExplainer with the feature selection switched off, on the same coalitions and rows.

The default (nsamples = 2M + 2048, l1_reg = "num_features(10)") draws its coalitions and then keeps the 10 features
that a LARS path picks before the weighted least squares. Here the same call runs with l1_reg = 0 and the same seed,
so the coalition draw and the model rows are the default's own (checked against its rows_default), and only the
solve differs. Any gap between the two is the truncation; the spread over reruns is the variance.

Instances, background and model are rebuilt from the cell's file (its instance indices, its fx check), and the
output goes to results/l1off/<cell>.npz, which analyze.py reads as the arm kernel_default_l1off.

Usage: python default_l1off.py ../results/cell_arrhythmia_d40_GBDT_s0_logodds.npz
"""
import argparse
import json
import os
import numpy as np

from common import background_and_instances, fit_model, logit_fn
from oracle import CountingModel
import estimators as E
from run_cell import derive_seed

RESULTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cell")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    z = np.load(args.cell, allow_pickle=True)
    meta = json.loads(str(z["meta"]))
    inst_idx, target, fx = z["inst_idx"], z["target"], z["fx"]
    d = meta["d"]
    R = meta["reruns"]
    # nsamples="auto" is shap's own default: 2 * M + 2**11 with M the number of features that vary over the background
    # for the instance (not d), so the coalition count is the default's own
    nsamples = "auto"

    bg, inst_all, idx_all, feats, numeric = background_and_instances(meta["dataset"], meta["d"] if meta["dataset"] == "arrhythmia" else None)
    pos = {int(j): p for p, j in enumerate(idx_all)}
    inst = inst_all[[pos[int(j)] for j in inst_idx]]
    mod = fit_model(meta["dataset"], meta["model"], meta["seed"], meta["d"] if meta["dataset"] == "arrhythmia" else None,
                    meta.get("depth", 3))
    f = logit_fn(mod, feats)
    fx_now = f(inst)
    if not np.allclose(fx_now, fx, atol=1e-8):
        raise SystemExit(f"fx mismatch: max abs {np.abs(fx_now - fx).max()}")

    N = len(inst)
    phi = np.full((N, R, d), np.nan)
    rows = np.zeros((N, R), dtype=np.int64)
    for i in range(N):
        model = CountingModel(f)
        for r in range(R):
            s = derive_seed(meta["dataset"], meta["model"], meta["seed"], meta["d"], int(inst_idx[i]), "kernel_default", r)
            model.rows_requested = 0
            p, _ = E.kernel_shap(model, inst[i], bg, nsamples, seed=s, l1_reg=0)
            phi[i, r] = p
            rows[i, r] = model.rows_requested
        print(f"inst {i+1}/{N} done", flush=True)

    rows_default = z["rows_default"]
    same_rows = bool(np.array_equal(rows, rows_default))
    print(f"rows equal the default's rows: {same_rows}; default rows mean {rows_default.mean():.0f}, "
          f"l1off rows mean {rows.mean():.0f}", flush=True)

    out = args.out or os.path.join(RESULTS, "l1off", os.path.basename(args.cell))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    out_meta = dict(source=os.path.basename(args.cell), nsamples="auto", l1_reg=0, seed_key="kernel_default",
                    rows_equal_default=same_rows, reruns=R, n_inst=N, d=d)
    np.savez_compressed(out, phi=phi, rows=rows, target=target, inst_idx=inst_idx, meta=json.dumps(out_meta))
    print("saved", out, flush=True)


if __name__ == "__main__":
    main()
