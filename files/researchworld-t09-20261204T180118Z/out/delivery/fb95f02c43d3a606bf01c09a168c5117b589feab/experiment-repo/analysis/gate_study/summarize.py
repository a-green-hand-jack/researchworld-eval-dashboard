"""Validate the full simulation grid and summarize paired Monte Carlo error."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from scipy.stats import norm

from .design import DESIGNS
from .graphs import suite
from .models import CANDIDATES, FIXED
from .simulate import CURVATURE, MECHANISMS, METHODS, REGRESSIONS, RHOS


CELL = ["family", "n_nominal", "d_nominal"]
Z = norm.ppf(0.975)
PAIR_MODELS = [("cubic", "linear"), ("spline_weak", "linear"), ("cv", "linear"),
               ("two_hop", "linear"), ("local_interaction", "linear"), ("oracle", "linear")]
PAIR_DESIGNS = [("aligned20", "shuffled20"), ("aligned80", "shuffled80"),
                ("aligned20", "individual"), ("aligned80", "individual"),
                ("aligned20", "aligned80"), ("shuffled20", "individual")]


def mean_influence(values, ok):
    """Ratio estimator for E[value | observed] and its per-replicate influence."""
    values = np.asarray(values, dtype=float)
    ok = np.asarray(ok, dtype=bool)
    if not ok.any():
        return np.nan, np.full(values.shape, np.nan)
    mean = values[ok].mean()
    return mean, np.where(ok, values - mean, 0.) / ok.mean()


def strat_se(influence, graph_ids):
    """Asymptotic MC SE; fixed graphs, independent replicates within each graph."""
    n = len(influence)
    if not np.all(np.isfinite(influence)):
        return np.nan
    ss = 0.
    for gid in np.unique(graph_ids):
        v = influence[graph_ids == gid]
        if len(v) < 2:
            return np.nan
        ss += len(v) * np.var(v, ddof=1)
    return np.sqrt(ss) / n


def rmse(x, ok, gids):
    mean, inf = mean_influence(x*x, ok)
    se = strat_se(inf, gids)
    return (np.sqrt(mean), np.sqrt(max(mean - Z*se, 0.)) if np.isfinite(mean) else np.nan,
            np.sqrt(mean + Z*se), se)


def error_summary(out, grouping, methods=METHODS):
    result = []
    for key, g in out.groupby(grouping, dropna=False, sort=True):
        y, gids = g.truth.to_numpy(), g.graph_id.to_numpy()
        for name in methods:
            x = g[f"estimate_{name}"].to_numpy() - y
            ok = np.isfinite(x)
            bias, inf = mean_influence(x, ok)
            bse = strat_se(inf, gids)
            r, lo, hi, mse_se = rmse(x, ok, gids)
            result.append({**dict(zip(grouping, key)), "method": name, "n_total": len(g),
                           "n_available": int(ok.sum()), "bias": bias, "bias_lo": bias-Z*bse,
                           "bias_hi": bias+Z*bse, "sd": np.std(x[ok]) if ok.any() else np.nan,
                           "mae": np.mean(np.abs(x[ok])) if ok.any() else np.nan,
                           "rmse": r, "rmse_lo": lo, "rmse_hi": hi, "mse_mc_se": mse_se,
                           "max_abs_error": np.max(np.abs(x[ok])) if ok.any() else np.nan})
    return pd.DataFrame(result)


def paired_row(key, pairspec, x1, x0, gids):
    ok = np.isfinite(x1) & np.isfinite(x0)
    m1, i1 = mean_influence(x1*x1, ok)
    m0, i0 = mean_influence(x0*x0, ok)
    s = strat_se(i1-i0, gids)
    delta = m1 - m0
    r1, r0 = np.sqrt(m1), np.sqrt(m0)
    rs = strat_se(i1/(2*r1)-i0/(2*r0), gids) if r1 > 0 and r0 > 0 else np.nan
    return {**key, **pairspec, "n_total": len(ok), "n_joint": int(ok.sum()), "rmse1": r1, "rmse0": r0,
            "mse_diff": delta, "mse_diff_lo": delta-Z*s, "mse_diff_hi": delta+Z*s,
            "rmse_diff": r1-r0, "rmse_diff_lo": r1-r0-Z*rs, "rmse_diff_hi": r1-r0+Z*rs}


def paired(out):
    result = []
    grouping = [*CELL, "mechanism", "rho"]
    for key, cell in out.groupby(grouping, dropna=False, sort=True):
        a = dict(zip(grouping, key))
        err = {d: g.set_index(["graph_id", "rep"]).sort_index() for d, g in cell.groupby("design")}
        for d, g in err.items():
            gids = g.index.get_level_values(0).to_numpy()
            for m1, m0 in PAIR_MODELS:
                result.append(paired_row(a, {"design1": d, "design0": d, "method1": m1, "method0": m0},
                                         (g[f"estimate_{m1}"]-g.truth).to_numpy(),
                                         (g[f"estimate_{m0}"]-g.truth).to_numpy(), gids))
        for d1, d0 in PAIR_DESIGNS:
            g1, g0 = err[d1].align(err[d0], join="inner", axis=0)
            gids = g1.index.get_level_values(0).to_numpy()
            for m in ("linear", "cubic", "cv", "oracle"):
                result.append(paired_row(a, {"design1": d1, "design0": d0, "method1": m, "method0": m},
                                         (g1[f"estimate_{m}"]-g1.truth).to_numpy(),
                                         (g0[f"estimate_{m}"]-g0.truth).to_numpy(), gids))
    return pd.DataFrame(result)


def support(trials):
    rows = []
    grouping = [*CELL, "design"]
    for key, g in trials.groupby(grouping, dropna=False, sort=True):
        ids = g.graph_id.to_numpy()
        base = {**dict(zip(grouping, key)), "n_trials": len(g),
                "s_min_median": g.s_min.median(), "s_max_median": g.s_max.median(),
                "s_sd_median": g.s_sd.median(), "s_low_n_median": g.s_low_n.median(),
                "s_high_n_median": g.s_high_n.median()}
        for k, mask in {
            "blind": g.blind, "both_exact": (g.exact_on_n > 0) & (g.exact_off_n > 0),
            "both_fraction": (g.fraction_on_n > 0) & (g.fraction_off_n > 0),
        }.items():
            val = mask.to_numpy(dtype=float)
            # Wilson interval when all (or no) trials succeed as well as in the
            # interior. Finite fixed graph heterogeneity need not be binomial;
            # use Wilson as a pooled approximation, with exact counts alongside.
            n = len(val)
            p = val.mean()
            center = (p + Z**2/(2*n))/(1+Z**2/n)
            half = Z * np.sqrt(p*(1-p)/n+Z**2/(4*n*n))/(1+Z**2/n)
            base.update({f"{k}_prob": p, f"{k}_n": int(val.sum()),
                         f"{k}_lo": max(0., center-half), f"{k}_hi": min(1., center+half)})
        for m in FIXED:
            v = g[f"kappa_{m}"].to_numpy()
            ok = np.isfinite(v)
            mean, inf = mean_influence(v, ok)
            se = strat_se(inf, ids)
            base.update({f"kappa_{m}_mean": mean, f"kappa_{m}_lo": max(0., mean-Z*se),
                         f"kappa_{m}_hi": mean+Z*se,
                         f"kappa_{m}_median": np.median(v[ok]) if ok.any() else np.nan})
        rows.append(base)
    return pd.DataFrame(rows)


def paired_support(trials):
    rows = []
    for key, cell in trials.groupby(CELL, dropna=False, sort=True):
        ds = {d:g.set_index(["graph_id", "rep"]).sort_index() for d,g in cell.groupby("design")}
        for d1,d0 in PAIR_DESIGNS:
            a,b = ds[d1].align(ds[d0], join="inner", axis=0)
            ids = a.index.get_level_values(0).to_numpy()
            for m in FIXED:
                for kind in ("kappa", "iid_sd", "spatial_sd"):
                    k = f"{kind}_{m}"
                    x,y = a[k].to_numpy(), b[k].to_numpy()
                    ok = np.isfinite(x) & np.isfinite(y)
                    delta, inf = mean_influence(x-y, ok)
                    se = strat_se(inf, ids)
                    rows.append({**dict(zip(CELL,key)),"design1":d1,"design0":d0,"method":m,
                                 "metric":kind,"n_total":len(ok),"n_joint":int(ok.sum()),
                                 "mean1":mean_influence(x,ok)[0],"mean0":mean_influence(y,ok)[0],
                                 "diff":delta,"lo":delta-Z*se,"hi":delta+Z*se})
    return pd.DataFrame(rows)


def decomposition(out, trial):
    cols = ["graph_id", "rep", "design", *(f"{stat}_{m}" for m in ("dm", *FIXED)
                                         for stat in ("kappa", "iid_sd", "spatial_sd"))]
    result = []
    grouping = [*CELL, "design", "mechanism", "rho"]
    for key, g in out.merge(trial[cols], on=["graph_id", "rep", "design"], validate="many_to_one").groupby(
        grouping, dropna=False, sort=True
    ):
        d = dict(zip(grouping, key))
        for m in ("dm", *REGRESSIONS):
            est = g[f"estimate_{m}"].to_numpy()
            bias = g[f"conditional_bias_{m}"].to_numpy()
            sd = (g.oracle_conditional_noise_sd.to_numpy() if m == "oracle" else
                  g[f"{'iid' if d['rho'] == 0 else 'spatial'}_sd_{m}"].to_numpy())
            ok = np.isfinite(est)
            assert np.array_equal(ok, np.isfinite(bias) & np.isfinite(sd))
            eb2 = bias**2
            ev = sd**2
            r = {**d, "method": m, "n_available": int(ok.sum()),
                 "signed_structural_bias": mean_influence(bias, ok)[0],
                 "rms_structural_bias": np.sqrt(mean_influence(eb2, ok)[0]),
                 "rms_noise_sd": np.sqrt(mean_influence(ev, ok)[0]),
                 "rmse_integrated_noise": np.sqrt(mean_influence(eb2+ev, ok)[0])}
            K = CURVATURE.get(d["mechanism"])
            if K is not None and m in FIXED:
                maxbias = K * g[f"kappa_{m}"].to_numpy()
                if not np.all(np.abs(bias[ok]) <= maxbias[ok] + 2e-5):
                    raise AssertionError(f"Sensitivity bound violated: {d} {m}")
                r["rms_pointwise_bias_bound"] = np.sqrt(mean_influence(maxbias**2, ok)[0])
                r["rms_pointwise_rmse_bound"] = np.sqrt(mean_influence(ev + maxbias**2, ok)[0])
            result.append(r)
    return pd.DataFrame(result)


def twins(out, trials):
    keys = [*CELL, "graph_id", "design", "rep", "rho"]
    compared = [f"estimate_{m}" for m in METHODS if m != "oracle"]
    folds_loss = [f"cv_mse_{m}" for m in CANDIDATES]
    subset = out.loc[out.mechanism.isin(["linear", "tail"]),
                     [*keys, "mechanism", "truth", *compared, "cv_chosen", *folds_loss]]
    a = subset[subset.mechanism == "linear"].merge(subset[subset.mechanism == "tail"], on=keys,
                                                  suffixes=("_linear", "_tail"), validate="one_to_one")
    a = a.merge(trials[["graph_id", "design", "rep", "blind"]], on=["graph_id", "design", "rep"],
                validate="many_to_one")
    blind = a[a.blind]
    for k in (*compared, *folds_loss):
        assert np.allclose(blind[k+"_linear"], blind[k+"_tail"], rtol=0., atol=1e-12, equal_nan=True), k
    assert np.all(blind.cv_chosen_linear == blind.cv_chosen_tail)
    result = []
    grouping = [*CELL, "design", "rho"]
    for key, g in a.groupby(grouping, dropna=False, sort=True):
        gids = g.graph_id.to_numpy()
        pred_diff = (g.cv_mse_linear_tail - g.cv_mse_linear_linear).to_numpy()
        est_diff = (g.estimate_linear_tail - g.estimate_linear_linear).to_numpy()
        pd_mu,pd_if = mean_influence(pred_diff,np.isfinite(pred_diff))
        gd_mu,gd_if = mean_influence(est_diff,np.isfinite(est_diff))
        pse,gse = strat_se(pd_if,gids),strat_se(gd_if,gids)
        r = {**dict(zip(grouping, key)), "n_trials": len(g), "n_blind": int(g.blind.sum()),
             "mean_prediction_mse_diff":pd_mu,"prediction_diff_lo":pd_mu-Z*pse,"prediction_diff_hi":pd_mu+Z*pse,
             "n_joint":int(np.isfinite(est_diff).sum()),"mean_gate_estimate_diff":gd_mu,
             "gate_estimate_diff_lo":gd_mu-Z*gse,"gate_estimate_diff_hi":gd_mu+Z*gse,
             "mean_gate_error_diff":gd_mu-(g.truth_tail-g.truth_linear).mean(),
             "fraction_blind": g.blind.mean(), "truth_endpoint_gap": (g.truth_tail-g.truth_linear).mean(),
             "median_abs_prediction_rmse_gap": np.median(np.abs(np.sqrt(g.cv_mse_linear_tail) -
                                                                np.sqrt(g.cv_mse_linear_linear))),
             "median_abs_estimate_gap": np.nanmedian(np.abs(g.estimate_linear_tail - g.estimate_linear_linear)),
             "cv_linear_selection_tail": (g.cv_chosen_tail == "linear").mean(),
             "cv_linear_selection_linear": (g.cv_chosen_linear == "linear").mean()}
        result.append(r)
    return pd.DataFrame(result)


def prediction_summary(out):
    rows = []
    grouping = [*CELL, "design", "mechanism", "rho"]
    for key,g in out.groupby(grouping, dropna=False, sort=True):
        ids = g.graph_id.to_numpy()
        for model in CANDIDATES:
            loss = g[f"cv_mse_{model}"].to_numpy()
            dif = loss-g.cv_mse_linear.to_numpy()
            mean, influence = mean_influence(dif,np.isfinite(dif))
            se = strat_se(influence,ids)
            rows.append({**dict(zip(grouping,key)),"candidate":model,"n_trials":len(g),
                         "chosen_n":int((g.cv_chosen == model).sum()),
                         "prediction_mse_mean":loss.mean(),"paired_mse_vs_linear":mean,
                         "paired_mse_diff_lo":mean-Z*se,"paired_mse_diff_hi":mean+Z*se})
    return pd.DataFrame(rows)


def compact_read(raw, reps, ids):
    parts = {"trial": [], "outcome": []}
    metadata = []
    for i in ids:
        metadata += json.loads((raw/f"graph_{i:02d}.json").read_text())
        for d in DESIGNS:
            for name, rows in (("trial", reps), ("outcome", reps * len(RHOS) * len(MECHANISMS))):
                p = pd.read_parquet(raw / f"{name}_{i:02d}_{d}.parquet")
                expected = ["graph_id", "design", "rep"] + (["mechanism", "rho"] if name == "outcome" else [])
                assert len(p) == rows and p["rep"].nunique() == reps and not p.duplicated(expected).any()
                assert (p.graph_id == i).all() and (p.design == d).all()
                if name == "outcome":
                    assert set(p.mechanism) == set(MECHANISMS) and set(p.rho) == set(RHOS)
                parts[name].append(p)
    return (*(pd.concat(parts[name], ignore_index=True) for name in ("trial", "outcome")),
            pd.DataFrame(metadata))


def archive_precision(frame):
    """Compact per-case outputs; summaries always use original float64 values."""
    values = [c for c in frame.select_dtypes(include="float64") if c not in {"truth", "rho"}]
    archive = frame.astype({c: "float32" for c in values})
    for c in values:
        if np.isinf(archive[c]).any():
            raise ValueError(f"Float32 archive overflow in {c}")
    return archive


def write_archive(frame, path):
    table = pa.Table.from_pandas(archive_precision(frame), preserve_index=False)
    split = [f.name for f in table.schema if pa.types.is_floating(f.type) and f.name not in {"rho", "truth"}]
    pq.write_table(table, path, compression="zstd", compression_level=12,
                   use_byte_stream_split=split,
                   use_dictionary=[c for c in table.column_names if c not in split])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--reps", default=400, type=int)
    p.add_argument("--ids", help="Optional partial grid for smoke tests only")
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    ids = [int(i) for i in args.ids.split(",")] if args.ids else range(len(suite()))
    trial, out, meta = compact_read(args.raw, args.reps, ids)
    if np.isinf(out.select_dtypes(include="number").to_numpy()).any():
        raise ValueError("Infinite outcomes/estimates in simulation records")
    write_archive(trial, args.output / "trials.parquet")
    write_archive(out, args.output / "outcomes.parquet")
    idx = meta[["graph_id", *CELL]].drop_duplicates()
    trial = trial.merge(idx, on="graph_id", validate="many_to_one")
    out = out.merge(idx, on="graph_id", validate="many_to_one")
    common = ["design", "mechanism", "rho"]
    outputs = {"graphs": meta, "errors": error_summary(out, [*CELL, *common]),
               "errors_by_graph": error_summary(out, ["graph_id", *common]),
               "support": support(trial), "paired_support": paired_support(trial),
               "decomposition": decomposition(out, trial),
               "twins": twins(out, trial), "prediction": prediction_summary(out), "paired": paired(out)}
    for name, frame in outputs.items():
        frame.to_csv(args.output / (name + ".tsv"), sep="\t", index=False, float_format="%.12g")
    print(f"Validated {len(trial)} trials and {len(out)} outcomes from {len(idx)} graphs.")


if __name__ == "__main__":
    main()
