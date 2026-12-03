"""One row per cell: the data, the trained model's test quality and the run settings (Tab 1 of the paper).

Usage: python cells.py ../results/cell_*.npz --out ../results/tables/cells.csv
The model is refit from the cell's meta (same data split, model seed and depth as run_cell.py) and checked against
the cell's stored model outputs on its instances (fx_match). Accuracy and AUC are on the test split that the
instances are drawn from; the class balance is the positive share of the training and the test split.
"""
import argparse
import json
import os
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from common import N_BACKGROUND, background_and_instances, fit_model, load_dataset, logit_fn, prob_fn


def kind_of(name):
    """main (the cell of the Tier 1 grid), ext (budget extension, skip_default), subset (R = 200 subset), arms2
    (covert_unbiased extension), or the depth and output variants."""
    if "_ext" in name:
        return "ext"
    if "_r200" in name:
        return "subset"
    if "_arms2" in name:
        return "arms2"
    return "main"


def analyse(path):
    z = np.load(path, allow_pickle=True)
    meta = json.loads(str(z["meta"]))
    name = os.path.basename(path).replace(".npz", "")
    ds, model_name, seed = meta["dataset"], meta["model"], meta["seed"]
    d_arg = meta["d"] if ds == "arrhythmia" else None
    Xtr, ytr, Xte, yte, features, numeric = load_dataset(ds, d_arg)
    mod = fit_model(ds, model_name, seed, d_arg, meta.get("depth", 3))
    p_te = mod.predict_proba(Xte)[:, 1]
    p_tr = mod.predict_proba(Xtr)[:, 1]
    _, inst_all, idx_all, _, _ = background_and_instances(ds, d_arg)
    pos = {int(j): p for p, j in enumerate(idx_all)}
    inst = inst_all[[pos[int(j)] for j in z["inst_idx"]]]
    f = logit_fn(mod, features) if meta.get("output", "logodds") == "logodds" else prob_fn(mod, features)
    fx_match = bool(np.allclose(f(inst), z["fx"], atol=1e-8))
    return dict(
        cell=name, kind=kind_of(name), dataset=ds, model=model_name, output=meta.get("output", "logodds"), seed=seed,
        depth=meta.get("depth", 3) if model_name == "GBDT" else np.nan, d=meta["d"],
        n_rows_train=len(Xtr), n_rows_test=len(Xte), n_rows_total=len(Xtr) + len(Xte),
        pos_share_train=round(float(np.mean(ytr)), 4), pos_share_test=round(float(np.mean(yte)), 4),
        test_accuracy=round(float(np.mean((p_te >= 0.5).astype(int) == yte)), 4),
        test_auc=round(float(roc_auc_score(yte, p_te)), 4),
        train_accuracy=round(float(np.mean((p_tr >= 0.5).astype(int) == ytr)), 4),
        n_inst=meta["n_inst"], reruns=meta.get("reruns", z["phi"].shape[1]), budgets=" ".join(str(b) for b in meta.get("budgets", [])),
        arms=" ".join(meta.get("arms", [])), skip_default=meta.get("skip_default", False), background_m=N_BACKGROUND,
        target_method=meta.get("target_method", np.nan), exact_enumeration=meta.get("exact_enumeration", np.nan),
        skipped_additivity=len(meta.get("skipped_additivity", [])), fx_match=fx_match,
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cells", nargs="+")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    rows = [analyse(p) for p in args.cells]
    df = pd.DataFrame(rows).sort_values(["kind", "dataset", "model", "d", "depth", "cell"], na_position="last")
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    df.to_csv(args.out, index=False)
    print(f"wrote {len(df)} rows to {args.out}; fx_match all: {bool(df.fx_match.all())}")


if __name__ == "__main__":
    main()
