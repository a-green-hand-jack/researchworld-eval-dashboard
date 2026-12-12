"""Active-feature count of each finished cell's model: the number of features the model uses.

Usage: python active.py ../results/cell_arrhythmia_d*_s0_logodds.npz --out ../results/tables/active_features.csv
n_active_model: GBDT, features with a positive importance (used by some tree); LR, features with a nonzero coefficient.
nonzero_target: per instance, the attributions of the exact target that are nonzero (min, median, max over instances). The model is refitted from the cell's metadata and checked
against the cell's own explained outputs fx, as in kappa_cells.py, before the count is taken.

shap's default KernelExplainer keeps at most 10 nonzero attributions whatever the model, so the count is read against
the default's error on the d-curve (analyze.py metrics), not as a cause of it.
"""
import argparse
import json
import os
import warnings
import numpy as np
import pandas as pd

from common import background_and_instances, fit_model, logit_fn, prob_fn, load_dataset

warnings.filterwarnings("ignore")


def active_count(model_name, mod, features):
    if model_name == "GBDT":
        return int((mod.feature_importances_ > 0).sum())
    if model_name == "LR":
        pre = mod.named_steps["columntransformer"]
        coef = mod.named_steps["logisticregression"].coef_[0]
        # the d-curve is numeric-only; one-hot blocks would need their output columns mapped back to features
        if any(name != "num" and len(cols) for name, _, cols in pre.transformers_):
            raise NotImplementedError("LR active count is written for numeric features only")
        owner = [col for _, _, cols in pre.transformers_ for col in cols]
        used = {owner[i] for i in np.flatnonzero(np.abs(coef) > 0)}
        return len(used)
    raise ValueError(model_name)


def cell_active(path):
    z = np.load(path, allow_pickle=True)
    meta = json.loads(str(z["meta"]))
    inst_idx = z["inst_idx"]
    _, _, Xte, _, _, _ = load_dataset(meta["dataset"], meta["d"])
    inst = Xte.values.astype(float)[inst_idx]
    _, _, _, feats, _ = background_and_instances(meta["dataset"], meta["d"])
    mod = fit_model(meta["dataset"], meta["model"], meta["seed"], meta["d"], meta.get("depth", 3))
    f = logit_fn(mod, feats) if meta["output"] == "logodds" else prob_fn(mod, feats)
    gap = np.abs(f(inst) - z["fx"]).max()
    if gap > 1e-8:
        raise SystemExit(f"{path}: refit does not reproduce fx (max gap {gap:.2e})")
    # attributions of the exact target that are nonzero on each instance: what the default's truncation has to keep
    nonzero = (np.abs(z["target"]) > 1e-10).sum(axis=1)
    name = os.path.basename(path).replace(".npz", "")
    return dict(cell=name, dataset=meta["dataset"], model=meta["model"], d=meta["d"],
                n_active_model=active_count(meta["model"], mod, feats), n_features=len(feats),
                nonzero_target_min=int(nonzero.min()), nonzero_target_median=float(np.median(nonzero)),
                nonzero_target_max=int(nonzero.max()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cells", nargs="+")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    df = pd.DataFrame([cell_active(p) for p in args.cells])
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    df.to_csv(args.out, index=False)
    print(df.to_string(index=False))


if __name__ == "__main__":
    main()
