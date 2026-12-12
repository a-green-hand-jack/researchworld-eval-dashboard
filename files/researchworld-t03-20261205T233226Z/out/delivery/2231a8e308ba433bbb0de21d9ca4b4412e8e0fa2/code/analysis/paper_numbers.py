"""The paper's numbers: one key per number, each with the account of how it is computed (file, filter, estimator of the statistic).
usage: paper_numbers.py -> results/numbers.json, results/numbers.md
Everything is read from the delivered files in results/ (plus the per-cell files in $WORK for the compute ledger and the dataset sizes);
no number is typed by hand. A key's value is a number, string or list; `account` says what it is. Keys with the suffix `_n` give the count it is out of.
Primary setting unless the key says otherwise: tau = 0.9, population instances, claim reference = the exact value (estimand vs_reference),
operating point = smallest grid budget at which condition (ii) holds (op_ii_budget), `kernel_paired` = ks, `kernel_paired_cl` = ks_cl,
`permutation_antithetic` = perm, `kernel_default` = lib (library KernelSHAP as deployed)."""
import os, sys, glob, json
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")
WORK = os.environ.get("SHAPSTAB_WORK", "/hutian/work")
sys.path.insert(0, os.path.join(HERE, "..", "src"))
N = {}


def put(key, value, account):
    if isinstance(value, (np.floating, float)):
        value = None if np.isnan(value) else float(value)
    elif isinstance(value, np.integer):
        value = int(value)
    N[key] = dict(value=value, account=account)


def rd(f):
    return pd.read_csv(os.path.join(RES, f))


MAIN = ("pima", "acs", "german")
DAXIS = ("german10", "german14", "german17")
CLAIMS = ("top1", "topk3", "rbo", "sign")
EST = ("kernel_paired", "kernel_paired_cl", "permutation_antithetic")


def table1():
    ml = rd("model_level.csv")
    try:
        from shapstab import data
        for ds in MAIN + DAXIS:
            d = data.load(ds)
            put(f"table1.{ds}.n", len(d["y"]), "rows of the dataset after the loader's cleaning (shapstab.data.load)")
            put(f"table1.{ds}.positives", int(d["y"].sum()), "rows with y = 1 (the explained output is P(y=1))")
            put(f"table1.{ds}.n_train", len(d["Xtr"]), "rows the models are fit on (70% for Pima/German, 20000 random rows for ACS)")
            put(f"table1.{ds}.n_test", len(d["Xte"]), "held-out rows (instances to explain are drawn from them)")
    except Exception as e:  # raw data not available: model_level.csv still has n_train, n_test, pos_rate
        print("dataset sizes from the loader skipped:", e)
    for r in ml.itertuples():
        c = f"{r.dataset}_{r.model}"
        put(f"table1.{c}.test_auc", r.test_auc, "AUC of P(y=1) on the held-out rows (model_level.csv; model seed 0)")
        put(f"table1.{c}.test_acc", r.test_acc, "accuracy at threshold 0.5 on the held-out rows (model_level.csv)")
        put(f"table1.{c}.d", int(r.d), "number of features")
    il = pd.read_parquet(os.path.join(RES, "instance_level.parquet"))
    base = il[il.estimator_code == "ks"].drop_duplicates(["dataset", "model", "instance_set", "instance"])
    for (ds, m, s), g in base.groupby(["dataset", "model", "instance_set"]):
        put(f"table1.{ds}_{m}.instances.{s}", len(g), "distinct instances with scored runs in the cell (instance_level.parquet)")
        put(f"table1.{ds}_{m}.near_tied_share.{s}", g.near_tied.mean(), "share of those instances whose top-two |phi*| gap is < 1e-3 max|phi*| (instance_level.parquet near_tied)")
        put(f"table1.{ds}_{m}.unseparated_share.{s}", g.unseparated.mean(), "share whose top-two |phi*| tie within 1e-12 (instance_level.parquet unseparated)")
    for (ds, s), g in base.groupby(["dataset", "instance_set"]):
        put(f"table1.{ds}.near_tied_share_all_models.{s}", g.near_tied.mean(), "near_tied share over the four models' instances of the dataset")
    sl = rd("setting_level.csv")
    for ds, g in sl.groupby("dataset"):
        put(f"table1.{ds}.repeats", sorted(int(x) for x in g.n_repeats.unique()), "n_repeats found in setting_level.csv (the library is run with fewer repeats at some budgets, see README)")
    for ds in MAIN + DAXIS:
        f = os.path.join(RES, f"timing_{ds}.csv")
        z = [f for f in glob.glob(f"{WORK}/scores/{ds}_lr.npz")]
        if z:
            b = np.load(z[0])["budgets"]
            put(f"table1.{ds}.budget_grid", [int(x) for x in b], "budgets (model evaluations) of the grid; estimators with pair rounding realise a slightly different number (n_pairs in the files)")
    for ds in MAIN:
        f = os.path.join(RES, f"timing_{ds}.csv")
        if os.path.exists(f):
            t = pd.read_csv(f); me = t[t.component == "model_evals"]
            for m, g in me.groupby("model"):
                g = g.sort_values("budget"); top = g.iloc[-1]
                put(f"timing.{ds}_{m}.sec_per_model_evaluation", top.seconds_median / top.budget,
                    f"timing_{ds}.csv: median of 3 of one run's model time (m coalitions x K=50 background rows, one core) divided by m, at the largest grid budget; host load {top.host_load1m_at_start:.0f} at the time (contended host: an upper bound)")
            for e in ("ks", "ks_cl", "perm"):
                g = t[t.component == e].sort_values("budget"); top = g.iloc[-1]
                put(f"timing.{ds}.estimator_overhead_sec.{e}", top.seconds_median, f"timing_{ds}.csv: estimator's own cost of one run at the largest grid budget on a value table (no model calls)")


def compute_ledger():
    tab = sum(float(np.load(f)["seconds"]) for f in glob.glob(f"{WORK}/tables/*.npz"))
    run = sum(float(np.load(f)["seconds"]) for f in glob.glob(f"{WORK}/runs/*.npz"))
    e7 = 0.0
    for f in glob.glob(f"{WORK}/e7/*.npz") + glob.glob(f"{WORK}/e7/shards/*.npz"):
        z = np.load(f)
        if "seconds" in z.files:
            e7 += float(np.sum(z["seconds"]))
    put("compute.value_tables_cpu_hours", tab / 3600, "sum of the wall seconds of every value-table shard (tables/*.npz 'seconds'); each shard one core; wall time on a shared host, so an upper bound of the CPU time")
    put("compute.estimator_runs_cpu_hours", run / 3600, "sum of runs/*.npz 'seconds': simulating all estimator runs of every cell by lookup in the tables, one core each")
    put("compute.e7_refits_cpu_hours", e7 / 3600, "sum of the seconds stored with the E7 model refits (e7/*.npz and shards)")
    put("compute.not_metered", "library KernelSHAP runs, scoring, certificate, E4a, validity checks, timing", "not timed per job: each is minutes to about one hour of one core; the ledger above covers the three largest parts")


def operating_points():
    o = rd("operating_points_tidy.csv")
    o = o[(o.tau == 0.9) & (o.instance_set == "population") & (o.estimand == "vs_reference")]
    for ds in (MAIN + DAXIS):
        for e in EST + ("kernel_default",):
            for c in CLAIMS:
                g = o[(o.dataset == ds) & (o.estimator == e) & (o.claim == c)]
                if len(g) == 0:
                    continue
                r = g.op_ii_budget.notna()
                p = f"op.{ds}.{e}.{c}"
                put(p + ".cells", len(g), "model cells of the dataset in operating_points_tidy.csv (tau=0.9, population, vs_reference)")
                put(p + ".cells_reached", int(r.sum()), "cells where condition (ii) holds at some grid budget (the rest: not reached by the top budget, stated per cell by not_reached_note)")
                if r.any():
                    put(p + ".median_budget", g.op_ii_budget.median(), "median over the model cells that reached it of the smallest grid budget with condition (ii)")
                    put(p + ".max_over_default", g.op_ii_x_default.max(), "largest ratio of the operating point to the library default budget 2d+2048 over the cells")
                    put(p + ".min_budget", g.op_ii_budget.min(), "smallest operating point over the cells (the grid's first budget is a floor: values equal to it mean 'at or below')")
    for e in EST:
        g = o[(o.estimator == e) & (o.claim == "top1") & (o.dataset.isin(MAIN))]
        put(f"op.main.{e}.top1.max_fraction_of_2d", (g.op_ii_budget / 2.0 ** g.d).max(), "largest op_ii_budget / 2^d over the Pima, ACS, German cells (values above 1 mean enumeration is cheaper than sampling)")


def lib_check():
    l = rd("lib_check.csv")
    for ds, g in l.groupby("dataset"):
        put(f"libcheck.{ds}.pass", int(g["pass"].sum()), "lib_check.csv: (model, claim in top1/top3set/sign, j in -1,0,1) rows with |mean ks - mean lib| <= 0.05 and the same tau=0.9 label")
        put(f"libcheck.{ds}.total", len(g), "rows checked")


def h1_h2_e4():
    h = rd("h1_plugin.csv")
    for e, g in h.groupby("estimator_code"):
        put(f"h1.{e}.share_budgets_holds_mv", g.holds_mv.mean(), "share of (dataset, model, budget) rows of h1_plugin.csv where the oracle multivariate Gaussian plug-in has MAE <= 0.05 for top-1 (holds_mv)")
        put(f"h1.{e}.median_mae_mv", g.mae_mv.median(), "median over the same rows of the mean absolute error between the plug-in probability and the measured per-instance reliability")
        put(f"h1.{e}.rows", len(g), "rows")
    for r in rd("h2_cells.csv").itertuples():
        p = f"h2.{r.estimator}.{r.claim}"
        put(p + ".spearman", r.spearman_nonadd_vs_log2op, f"Spearman rank correlation over {r.n_cells_op_reached} real cells between model non-additivity (1-R^2 of the best additive fit of the value function) and log2 operating point")
        put(p + ".ci", [r.ci_lo, r.ci_hi], "95% bootstrap interval (cells resampled); supported = lower end > 0 as fixed in DESIGN")
        put(p + ".supported", None if pd.isna(r.supported) else bool(r.supported), "h2_cells.csv supported (null: operating point not reached in any cell, so no association is computable)")
    for r in rd("e4a_association.csv").itertuples():
        p = f"e4a.{r.estimator_code}.{r.claim}"
        put(p + ".spearman", r.spearman_nonadd_vs_log2op, f"Spearman over {r.n_cells_op_reached} synthetic cells of the interaction family between interaction strength and log2 operating point")
        put(p + ".ci", [r.ci_lo, r.ci_hi], "95% bootstrap interval")
        put(p + ".supported", None if pd.isna(r.supported) else bool(r.supported), "e4a_association.csv supported (null: operating point not reached in any cell)")
    e7 = rd("e7_context_ratio.csv")
    d = e7[e7.is_default]
    for (e,), g in d.groupby(["estimator"]):
        put(f"e7.{e}.median_ratio_at_default", g.ratio.median(), "median over cells of the ratio explainer variance / refit variance at the default budget (e7_context_ratio.csv; refit = same learner refitted on a bootstrap resample of the training rows (resample seed 7000+s, model seed s, s=1..5; scripts/e7_refit.py); the explainer variance is the mean over repeats and features of the squared deviation of a run from the exact phi* of the same model, i.e. variance plus squared bias, and the refit variance is the unbiased (ddof=1) variance of the exact phi* over the 5 refits, averaged over features; ratio of the means over the first 50 instances)")
        put(f"e7.{e}.share_cells_ratio_above_1", (g.ratio > 1).mean(), "share of cells where the explainer's noise exceeds the refit noise (ratio > 1)")
        put(f"e7.{e}.cells", len(g), "cells with E7")


def e1b_e3():
    e = rd("e1b_oppoint.csv"); e = e[e.tau == 0.9]
    for (a, b, c), g in e.groupby(["estimator_a", "estimator_b", "claim"]):
        g = g[~(g.censored_a | g.censored_b)]
        if len(g):
            put(f"e1b.{a}_vs_{b}.{c}.median_log2_ratio", g.log2_ratio.median(), "median over cells (neither operating point censored) of log2(op_a/op_b): negative = a needs fewer evaluations")
            put(f"e1b.{a}_vs_{b}.{c}.cells", len(g), "cells")
    p = rd("e3_prediction.csv"); p = p[p.op_measured_reached & p.op_predicted_reached & ~p.op_measured_at_or_below_m0]
    for (e, s), g in p.groupby(["estimator", "sigma_source"]):
        put(f"e3.{e}.{s}.median_log2_error", g.log2_error.median(), "median over testable (cell, claim) of log2(predicted/measured operating point); cells whose measured operating point is at or below the pilot budget are excluded (untestable)")
        put(f"e3.{e}.{s}.share_within_1_doubling", (g.log2_error.abs() <= 1).mean(), "share of the same rows with |log2 error| <= 1")
        put(f"e3.{e}.{s}.n", len(g), "testable rows")
    for r in rd("e3_rate.csv").groupby("estimator").slope_median.median().items():
        put(f"e3.slope_median.{r[0]}", r[1], "median over cells of the per-cell median log-log slope of sigma(gap) in m (-0.5 is the 1/sqrt(m) rate)")


def validity():
    f = os.path.join(RES, "e0d.csv")
    if os.path.exists(f):
        e = pd.read_csv(f)
        put("validity.e0d.max_abs_z", e.z.abs().max(), "e0d.csv: largest |z| of the paired difference between stored prefix-of-stream runs and freshly seeded runs, over cells/estimators/claims/2 budgets")
        put("validity.e0d.rows", len(e), "rows")
        put("validity.e0d.identity_max_abs_diff", e.identity_max_abs_diff.max(), "same seed, single-budget call vs grid call: largest |phi difference|")
    f = os.path.join(RES, "validity_trees.json")
    if os.path.exists(f):
        for ds, v in json.load(open(f)).items():
            for m, j in v.items():
                put(f"validity.treeshap.{ds}.{m}.rel_to_scale", j["rel_to_scale"], f"max |interventional TreeSHAP - exact phi*| / max|phi*| on {j['n_instances']} instances ({j['output']} output)")
    f = os.path.join(RES, "validity.json")
    j = json.load(open(f))
    put("validity.tables_vs_closed_form_max_abs_diff", max(j[k] for k in j if k.startswith("exact_vs_analytic")), "validity.json: exact phi* from the table vs the closed form on additive and interaction games, d=8 and d=12")


def bigrun():
    f = os.path.join(RES, "bigrun_control.csv")
    if os.path.exists(f):
        b = pd.read_csv(f)
        for (e, c), g in b.groupby(["estimator", "claim"]):
            put(f"bigrun.{e}.{c}.median_diff", g["diff"].median(), "bigrun_control.csv: median over (cell, budget) of mean over instances of [share of 25 groups where the mean of 4 runs at budget b succeeds] - [share of single runs at 4x budget that succeed] (four small minus one large; negative = the single large run is better)")
            put(f"bigrun.{e}.{c}.min_diff", g["diff"].min(), "smallest such difference over the (cell, budget) rows (largest advantage of the single large run)")
            put(f"bigrun.{e}.{c}.n_interval_below0", int((g["diff_hi"] < 0).sum()), "(cell, budget) rows whose 95% instance-bootstrap interval of the difference lies below 0 (single large run reliably better); no multiplicity adjustment")
            put(f"bigrun.{e}.{c}.n_interval_above0", int((g["diff_lo"] > 0).sum()), "(cell, budget) rows whose interval lies above 0 (mean of four small runs reliably better)")
            put(f"bigrun.{e}.{c}.n_rows", int(len(g)), "(cell, budget) rows of this estimator and claim")
            put(f"bigrun.{e}.{c}.share_diff_negative", (g["diff"] < 0).mean(), "share of (cell, budget) rows where the single large run is better")


def certificate():
    f = os.path.join(RES, "cert_auc_ece.csv")
    if not os.path.exists(f):
        return
    c = pd.read_csv(f)
    keys = ["estimator", "scheme", "heldout", "range", "scorer"]
    pooled = c[c.range != "within_budget"]
    for r in pooled.itertuples():
        k = ".".join(str(getattr(r, x)) for x in keys)
        put(f"cert.{k}.auc", r.auc, "cert_auc_ece.csv auc: AUC of the scorer's predicted reliability for 'this run's top-1 equals the exact top-1' on the held-out set, pooled over the budgets of the range; clustered bootstrap interval in the file")
        put(f"cert.{k}.ece", r.ece, "expected calibration error of the same predictions: up to 15 equal-count (quantile) bins of the scorer's predicted probability, weighted mean absolute gap between mean prediction and observed share (fewer bins where predictions tie); the reliability-diagram bins in cert_reliability_bins.csv are a different binning (10 equal-width bins)")
        put(f"cert.{k}.base_rate", r.base_rate, "share of runs that are correct in the evaluated set")
        put(f"cert.{k}.n_runs", int(r.n_runs), "runs in the evaluated set")
    wb = c[c.range == "within_budget"]
    for (e, sch, ho, sc), g in wb.groupby(["estimator", "scheme", "heldout", "scorer"]):
        g = g[(g.base_rate > 0) & (g.base_rate < 1) & g.auc.notna()]   # AUC defined only where both outcomes occur
        if len(g) == 0:
            continue
        k = f"cert.{e}.{sch}.{ho}.within_budget.{sc}"
        put(f"{k}.auc_median", g.auc.median(), "median over the budgets of the within-budget AUC on this held-out unit (cert_auc_ece.csv, range within_budget; budgets with only one outcome are dropped)")
        put(f"{k}.auc_min", g.auc.min(), "minimum over the budgets of the within-budget AUC")
        put(f"{k}.n_budgets", len(g), "number of budgets with both outcomes present")
    f = os.path.join(RES, "cert_escalation.csv")
    if os.path.exists(f):
        e = pd.read_csv(f)
        put("cert.escalation.rows", len(e), "rows of cert_escalation.csv (see the README for columns)")
        m = e[(e["mode"] == "fresh") & (e.frac_escalated > 0) & (e.frac_escalated < 1)].copy()
        m["win"] = (m.diff_vs_low_lo > 0) & (m.diff_vs_high_lo > 0)
        m["loss"] = (m.diff_vs_low_hi < 0) & (m.diff_vs_high_hi < 0)
        m["brackets_differ_in_sign"] = np.sign(m.diff_vs_low) != np.sign(m.diff_vs_high)
        for (sch, est, sc), g in m.groupby(["scheme", "estimator", "scorer"]):
            k = f"cert.escalation.{sch}.{est}.{sc}"
            put(f"{k}.n_cells", len(g), "(budget, theta) cells with 0 < share escalated < 1, fresh 4x re-run (primary rule)")
            put(f"{k}.n_robust_win", int(g.win.sum()), "cells where escalation beats the matched-cost uniform comparator under both the lower and the upper bracketing grid budget (95% instance-bootstrap interval of the difference above 0 for both)")
            put(f"{k}.n_robust_loss", int(g.loss.sum()), "cells where escalation is below uniform under both brackets (interval below 0 for both)")
            put(f"{k}.n_brackets_differ", int(g.brackets_differ_in_sign.sum()), "cells where the sign of the difference differs between the two brackets (indeterminate at main-grid resolution; see the .fine. keys for the exact comparator)")
            if "diff_fine" in g:
                put(f"{k}.fine.n_win", int(((g.diff_fine_lo > 0) & (g.diff_fine_vs_low_lo > 0) & (g.diff_fine_vs_high_lo > 0)).sum()), "cells where escalation beats the EXACT matched-total uniform comparator (stored streams re-evaluated on a grid of steps of 2^(1/4); linear interpolation between neighbouring fine points) and also each of the two neighbouring fine points; all three 95% instance-bootstrap intervals above 0")
                put(f"{k}.fine.n_loss", int(((g.diff_fine_hi < 0) & (g.diff_fine_vs_low_hi < 0) & (g.diff_fine_vs_high_hi < 0)).sum()), "cells where escalation is below the fine-grid uniform comparator and both neighbouring fine points (all three intervals below 0)")
                put(f"{k}.fine.n_undetermined", int((np.sign(g.diff_fine_vs_low) != np.sign(g.diff_fine_vs_high)).sum()), "cells where the sign of the difference still differs between the two neighbouring fine points (undetermined at a resolution of 2^(1/4))")
                put(f"{k}.fine.n_diff_gt0_interval_contains0", int(((g.diff_fine > 0) & (g.diff_fine_lo <= 0)).sum()), "cells with a positive point difference to the fine-grid comparator whose 95% interval contains 0")
                put(f"{k}.fine.max_diff", g["diff_fine"].max(), "largest difference rel_escalate - rel_uniform_fine over the cells")
                put(f"{k}.fine.min_diff", g["diff_fine"].min(), "smallest such difference")
            put(f"{k}.max_diff", g["diff"].max(), "largest difference rel_escalate - rel_uniform_matched (log2-interpolated comparator) over the cells")
            put(f"{k}.min_diff", g["diff"].min(), "smallest such difference")


def controls():
    f = os.path.join(RES, "controls.csv")
    if not os.path.exists(f):
        return
    c = pd.read_csv(f)
    for (a, e, cl), g in c.groupby(["analysis", "estimator", "claim"]):
        k = f"controls.{a}.{e}.{cl}"
        loo = g[g.setting.str.contains("leave out")]
        put(f"{k}.loo_min_spearman", loo.spearman.min(), "controls.csv: smallest Spearman over the leave-one-out refits (H2: 3 datasets + 4 model classes; E4a: 6 interaction strengths + 3 seeds); point estimates, no interval")
        put(f"{k}.loo_max_spearman", loo.spearman.max(), "largest Spearman over the same leave-one-out refits")
        for st, nm in (("tau=0.8", "tau0.8"), ("tau=0.95", "tau0.95"), ("tau=0.9 conservative (share lower bound >= 0.90)", "conservative")):
            r = g[g.setting == st]
            if len(r):
                put(f"{k}.{nm}_spearman", r.spearman.iloc[0], f"controls.csv: Spearman between non-additivity and log2 operating point at setting '{st}' ({int(r.n_cells.iloc[0])} cells with the operating point reached)")


NOT_RUN = [
    "GMSC (OpenML 404; the dataset could not be fetched), Arrhythmia (2^279 coalitions: exact reference impossible)",
    "Slack et al. Bayesian KernelSHAP and the Shapley-bandit (Kolpaczki) baselines: not implemented; no claim depends on them",
    "reference-half ceiling: moot, the reference is the exact value",
    "d>20 arm (Spambase d=57): not completed at this delivery (planned, may be cut; no claim depends on it)",
    "E8 appendix experiment: not run",
]


def main():
    table1(); compute_ledger(); operating_points(); lib_check(); h1_h2_e4(); e1b_e3(); validity(); bigrun(); certificate(); controls()
    put("not_run.list", NOT_RUN, "what was cut or not run, with the reason")
    json.dump(N, open(os.path.join(RES, "numbers.json"), "w"), indent=1, sort_keys=True)
    with open(os.path.join(RES, "numbers.md"), "w") as f:
        f.write("# numbers\n\nGenerated by `analysis/paper_numbers.py` from the files in this directory. One row per key; `account` says what the number is.\n\n| key | value | account |\n|---|---|---|\n")
        for k in sorted(N):
            v = N[k]["value"]
            v = f"{v:.4g}" if isinstance(v, float) else str(v)
            f.write(f"| {k} | {v} | {N[k]['account']} |\n")
    print(len(N), "keys")


if __name__ == "__main__":
    main()
