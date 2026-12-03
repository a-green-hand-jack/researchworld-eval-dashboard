"""Read-out of the noise floors (output of floors.py): how far the target and the covert_unbiased reruns move when
only the model seed, or only the background sample, changes, on the same instances.

Usage: python floors_analyze.py ../results/floors ../results/cell_german_GBDT_s0_logodds.npz --out ../results/tables/floors_german_GBDT.csv
Draw 0 is the cell's own model and background; its target must equal the cell's target on the same instances
(checked and printed). Every other draw is compared with draw 0 (the cell's target) and with its own target.

Rows of the output: (mode, subset, draw set, metric) with the mean over instances and a cluster-bootstrap 95%
interval over instances. Subset "all" uses every draw; "kept" uses the equal-accuracy draws (retrain only).
"""
import argparse
import json
import os
import numpy as np
import pandas as pd

from analyze import BOOT, cluster_ci, topk

KS = (1, 3, 5)
COALITION_INDEX = 2  # budgets 512, 1024, 2048, 4096: the floors run at 2048
ARM = "covert_unbiased"


def load_floor(path):
    z = np.load(path, allow_pickle=True)
    return dict(target=z["target"], phi=z["phi"], se=z["se"], kept=z["kept"], accs=z["accs"],
                meta=json.loads(str(z["meta"])), tags=json.loads(str(z["meta"]))["tags"])


def check_against_cell(fl, cell_path):
    """The floor's draw 0 uses the cell's own model and background: its target must be the cell's target."""
    z = np.load(cell_path, allow_pickle=True)
    pos = np.array(fl["meta"]["instances"])
    diff = np.max(np.abs(fl["target"][0] - z["target"][pos]))
    return float(diff)


def draw_metrics(fl, j, ref):
    """Metrics of draw j, against the cell's target (ref, shape (N, d)) and against its own target."""
    target_j = fl["target"][j]  # (N, d)
    phi = fl["phi"][j]          # (N, R, d)
    N, R, d = phi.shape
    rows = {}
    for k in KS:
        same_set = np.array([topk(target_j[i], k) == topk(ref[i], k) for i in range(N)], dtype=float)
        rows[f"target_top{k}_same_as_cell"] = same_set
        own = np.array([[topk(phi[i, r], k) == topk(target_j[i], k) for r in range(R)] for i in range(N)], dtype=float)
        rows[f"rerun_top{k}_vs_own_target"] = own.mean(axis=1)
        vs_cell = np.array([[topk(phi[i, r], k) == topk(ref[i], k) for r in range(R)] for i in range(N)], dtype=float)
        rows[f"rerun_top{k}_vs_cell_target"] = vs_cell.mean(axis=1)
    rows["target_rms_shift_vs_cell"] = np.sqrt(((target_j - ref) ** 2).mean(axis=1))
    rows["rerun_sd"] = phi.std(axis=1, ddof=1).mean(axis=1)
    rows["rerun_rms_error_vs_own_target"] = np.sqrt(((phi - target_j[:, None]) ** 2).mean(axis=(1, 2)))
    return rows


def summarise(mode, subset, fl, draws, ref, rng, out):
    per = {}
    for j in draws:
        for name, vals in draw_metrics(fl, j, ref).items():
            per.setdefault(name, []).append(vals)  # list over draws of (N,) per-instance values
    for name, lst in per.items():
        stacked = np.stack(lst)  # (draws, N)
        inst_mean = stacked.mean(axis=0)  # average over draws, per instance
        mean, lo, hi = cluster_ci(inst_mean, rng)
        out.append(dict(mode=mode, subset=subset, draws=f"{len(draws)}", metric=name, mean=mean, lo=lo, hi=hi,
                        min_draw=float(stacked.mean(axis=1).min()), max_draw=float(stacked.mean(axis=1).max())))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("floors", help="directory with floor_*_german_GBDT.npz")
    ap.add_argument("cell", help="the cell file whose target draw 0 must match")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    rng = np.random.default_rng(0)
    out = []
    for mode in ("retrain", "background"):
        path = os.path.join(args.floors, f"floor_{mode}_german_GBDT.npz")
        fl = load_floor(path)
        gap = check_against_cell(fl, args.cell)
        print(f"{mode}: draw 0 vs cell target, max |diff| {gap:.2e} over {len(fl['tags'])} draws", flush=True)
        ref = fl["target"][0]
        N = fl["target"].shape[1]
        draws_all = list(range(1, len(fl["tags"])))
        summarise(mode, "all", fl, draws_all, ref, rng, out)
        kept = [j for j in draws_all if fl["kept"][j]]
        if mode == "retrain":
            summarise(mode, "kept", fl, kept, ref, rng, out)
            print(f"retrain: {int(fl['kept'].sum())} of {len(fl['kept'])} models within the equal-accuracy tolerance "
                  f"(accuracy range {fl['accs'].min():.3f}-{fl['accs'].max():.3f})", flush=True)
    df = pd.DataFrame(out)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    df.to_csv(args.out, index=False, float_format="%.4f")
    print("wrote", args.out, flush=True)


if __name__ == "__main__":
    main()
