"""Static tables independent of model outcomes of the grid: data table with noise floors, family table, expected cells,
cells_not_run (expected minus found in raw dir), methods list.
usage: 13_tables.py <raw dir> <out dir>"""
import sys, os, glob, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from src import data
from src.splits import make_splits
raw, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
cfg = json.load(open(os.path.join(os.path.dirname(__file__), "..", "prespec.json")))
found = {}
for f in glob.glob(os.path.join(raw, "*.npz")):
    z = np.load(f, allow_pickle=False)
    found[(str(z["bench"]), str(z["split_id"]))] = set(tuple(str(k).split("|")) for k in z["keys"])
dt, fam_rows, exp_rows, nr_rows = [], [], [], []
for b in data.ALL:
    Y, names = data.load(b)
    M, N = Y.shape
    acc = Y.mean(1)
    ns = [n for n in cfg["n_grid"] if n <= max(10, N // 4)]
    row = dict(benchmark=b, models=M, items=N, acc_min=acc.min(), acc_median=np.median(acc), acc_max=acc.max(), n_cap=max(10, N // 4),
               n_run="|".join(map(str, ns)))
    for n in cfg["n_grid"]:
        # exact sd of the srs subset mean for a target with item mean a: sqrt(a(1-a)/n (1-n/N) * N/(N-1)); averaged in mean-square over models
        row[f"floor_rmse_srs_n{n}"] = float(np.sqrt(np.mean(acc * (1 - acc)) / n * (1 - n / N) * N / (N - 1))) if n <= max(10, N // 4) else np.nan
    dt.append(row)
    for n_cap_n in cfg["n_grid"]:
        if n_cap_n > max(10, N // 4):
            nr_rows.append(dict(benchmark=b, regime="all", split_id="all", n=n_cap_n, reason=f"n > max(10, N/4) = {max(10, N // 4)}"))
    if names is None:
        nr_rows.append(dict(benchmark=b, regime="family", split_id="all", n=-1, reason="model names not recoverable from the files (no family labels)"))
    splits, fams = make_splits(b, Y, names)
    if fams is not None:
        for m_, (nm, fm) in enumerate(zip(names, fams)):
            fam_rows.append(dict(benchmark=b, model=nm, family=fm))
    for sp in splits:
        sid = sp["split_id"]
        for n in ns:
            for sel in cfg["selections"]:
                if n not in cfg["sel_n"].get(sel, ns):
                    nr_rows.append(dict(benchmark=b, regime=sp["regime"], split_id=sid, n=n, sel=sel, reason="non-core selection only at n in sel_n (prespec)"))
                    continue
                have = found.get((b, sid), set())
                if not any(k[0] == str(n) and k[1] == sel for k in have):
                    nr_rows.append(dict(benchmark=b, regime=sp["regime"], split_id=sid, n=n, sel=sel, reason="job not finished or file missing"))
                exp_rows.append(dict(benchmark=b, regime=sp["regime"], split_id=sid, n=n, sel=sel, n_targets=len(sp["tgt"]), n_sources=len(sp["src"])))
pd.DataFrame(dt).to_csv(os.path.join(out, "data_table_floors.csv"), index=False)
pd.DataFrame(fam_rows).to_csv(os.path.join(out, "family_table.csv"), index=False)
pd.DataFrame(exp_rows).to_csv(os.path.join(out, "cells_expected.csv"), index=False)
nr = pd.DataFrame(nr_rows)
nr.to_csv(os.path.join(out, "cells_not_run.csv"), index=False)
print(nr.reason.value_counts().to_string())

METHODS = [  # est id, class, exact_unbiased, uses_target_labels beyond the subset, is_oracle, note
    ("mean", "baseline", "srs only", 0, 0, "unweighted subset mean; random baseline under srs; not a valid baseline under non-srs designs"),
    ("ht", "design-based", "yes", 0, 0, "Horvitz-Thompson mean"), ("hajek", "design-based", "approx", 0, 0, "Hajek ratio mean"),
    ("diff_src", "design-based + source f", "yes", 0, 0, "difference estimator with f = source item mean (PPI with fixed f)"),
    ("diff_rasch", "design-based + IRT f", "approx", 0, 0, "same-sample difference estimator, Rasch f-hat fitted to the subset"),
    ("diff_lr", "design-based + IRT f", "approx", 0, 0, "same-sample difference estimator, rank-2 logistic f-hat"),
    ("dsplit_rasch", "design-based + IRT f", "approx", 0, 0, "sample-split difference estimator, Rasch"),
    ("dsplit_lr", "design-based + IRT f", "approx", 0, 0, "sample-split difference estimator, rank-2"),
    ("oracle_lr", "ceiling", "yes", 1, 1, "f = rank-2 item model with the target's ability fitted on ALL its items; unattainable"),
    ("oracle_nn", "ceiling", "yes", 1, 1, "f = row of the source model nearest (Hamming, all items) to the target; unattainable"),
    ("pred_rasch", "predictor (IRT)", "no", 0, 0, "mean over all N items of the Rasch f-hat (ability fitted on the subset); no residual term"),
    ("pred_lr", "predictor (IRT)", "no", 0, 0, "mean over all N items of the rank-2 f-hat (ability fitted on the subset); no residual term"),
    ("pirt_rasch", "p-IRT-style (tinyBenchmarks)", "no", 0, 0, "(n/N) subset mean + (1-n/N) mean f-hat over unselected items, Rasch"),
    ("pirt_lr", "p-IRT-style (tinyBenchmarks)", "no", 0, 0, "same, rank-2"),
    ("gpirt_lr", "gp-IRT-style", "no", 0, 0, "lambda from source pseudo-targets (not shift-matched)"),
    ("poststrat", "design-based", "approx", 0, 0, "post-stratification on source-mean difficulty (min(10, n/5) equal-size bins)"),
    ("reg_src", "regression", "approx", 0, 0, "GREG estimator on f = source mean, slope fitted on the sample (srs only)"),
    ("ridge", "predictor (learned)", "no", 0, 0, "ridge regression of source accuracy on source answers to the n items; tuned with shift-matched inner folds"),
    ("knn", "predictor (learned)", "no", 0, 0, "mean accuracy of the k nearest sources on the n items; k tuned with shift-matched inner folds"),
    ("assessor", "predictor (learned)", "no", 0, 0, "assessor-style: logistic ridge on source-profile item features (PCA-16), fitted on the n items; (n/N) subset mean + predictions for unselected items"),
]
pd.DataFrame(METHODS, columns=["est", "class", "design_unbiased", "uses_target_full_labels", "is_oracle", "note"]).to_csv(os.path.join(out, "methods.csv"), index=False)

# published-method bundles <-> (selection|estimator). These are re-implementations on the common data and item model
# (not the authors' code and not their hyper-parameters); the column `implemented_as` says what is actually computed.
BUNDLES = [
    ("random subset mean", "srs|mean", "unweighted mean of a simple random sample"),
    ("tinyBenchmarks p-IRT", "srs|pirt_lr", "random subset; rank-2 logistic item model fitted on the sources; ability fitted on the subset; observed-fill"),
    ("tinyBenchmarks p-IRT (Rasch)", "srs|pirt_rasch", "same with the rank-0 (Rasch) item model"),
    ("tinyBenchmarks gp-IRT", "srs|gpirt_lr", "shrinkage of the HT mean towards p-IRT, weight from source pseudo-targets"),
    ("anchor points (weighted accuracy)", "anchor_det|anchor_w", "k-means clusters of source response vectors, the item nearest each centre, weights = cluster size / N; a re-implementation, not the reference package (k-medoids on correlation distance): the package's version is in crosscheck_benchpred*.csv"),
    ("anchor points + IRT predictor", "anchor_det|pirt_lr", "anchor items, then p-IRT"),
    ("metabench-style information selection + IRT", "info_det|pirt_lr", "the n items with highest item information of the rank-2 model, then p-IRT"),
    ("assessor", "srs|assessor", "logistic ridge on source-profile item features, fitted on the n answered items"),
    ("learned regression from sources (ridge)", "srs|ridge", "ridge regression of source accuracy on source answers to the n items"),
    ("learned regression from sources (kNN)", "srs|knn", "k nearest sources on the n items"),
    ("difference estimator, source mean (named primary)", "neyman|diff_src", "difference estimator with f = source item mean, defensive Neyman design"),
    ("difference estimator, low-rank f (same sample)", "neyman|diff_lr", "f = rank-2 item model, ability fitted on the sample"),
    ("difference estimator, low-rank f (sample split)", "neyman|dsplit_lr", "f fitted on half the sample, residual term on the other half"),
    ("target-informed ceiling (unattainable)", "srs|oracle_lr", "f uses all target labels; is_oracle = 1"),
]
pd.DataFrame(BUNDLES, columns=["bundle", "sel_est", "implemented_as"]).assign(
    is_oracle=lambda d: d.sel_est.str.contains("oracle").astype(int)).to_csv(os.path.join(out, "bundles.csv"), index=False)
