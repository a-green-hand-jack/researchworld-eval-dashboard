"""Assemble the delivered result tables in results/tables/ from the raw run files.
Run from the repo root after the grids have finished:  python3 src/assemble.py
Inputs : results/main/*.npz (E2 grid, A_P validation), results/e3/*.npz (variance components), results/e4/*.npz (diagnostics),
         results/pilot/pilot_cost.csv, results/main/linear_validation.parquet (E1)
Outputs: results/tables/{instance_agreement,cell_summary,cell_tests,verdict_table,noise_bias,doubling_effect,cross_explainer,
         variance_components,variance_sources,tied_retrain,model_accuracy,diagnostics,diagnostics_summary,adaptive_curve,
         pilot_cost,cells_not_run,singular_runs,tied_stratum,tau_sensitivity,lib_2d,variance_sources_bg_m,noise_bias_strict,
         r10_cell_tests,r10_verdicts,agreement_forms,agreement_forms_r10}.parquet and meta.json"""
import glob, json, os, subprocess, sys, platform
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze, tables, plan, lib2d
from analyze import MODEL_NAME
os.makedirs(os.environ.get("ASSEMBLE_OUT", "results/tables"), exist_ok=True)

OUT = os.environ.get("ASSEMBLE_OUT", "results/tables")


def main():
    files = sorted(glob.glob("results/main/*.npz"))
    cells = analyze.group_cells(files)
    ia = analyze.build_instance_table(files)
    # tie by the spread of the exact gap over retrained models (E3), attached to the seed-0 main-grid rows
    tr = f"results/e3/tied_retrain.parquet"
    if os.path.exists(tr):
        t = pd.read_parquet(tr)[["dataset", "model", "instance", "k", "tied_retrainSD", "gap_sd_retrain"]]
        ia = ia.merge(t, on=["dataset", "model", "instance", "k"], how="left")
    ia.to_parquet(f"{OUT}/instance_agreement.parquet", index=False)
    cs = analyze.add_verdicts(analyze.cell_summary(ia))
    cs = tables.with_labels(cs)
    cs.to_parquet(f"{OUT}/cell_summary.parquet", index=False)
    vt, ct = tables.verdict_table(ia)
    vt.to_parquet(f"{OUT}/verdict_table.parquet", index=False); ct.to_parquet(f"{OUT}/cell_tests.parquet", index=False)
    tables.tied_stratum(ia).to_parquet(f"{OUT}/tied_stratum.parquet", index=False)
    tables.tau_sensitivity(ia).to_parquet(f"{OUT}/tau_sensitivity.parquet", index=False)
    if os.path.isdir("results/q2d"): lib2d.main("results/q2d", f"{OUT}/lib_2d.parquet")
    tables.noise_bias(cs).to_parquet(f"{OUT}/noise_bias.parquet", index=False)
    tables.noise_bias_strict(ia).to_parquet(f"{OUT}/noise_bias_strict.parquet", index=False)
    tables.agreement_forms(ia).to_parquet(f"{OUT}/agreement_forms.parquet", index=False)
    # R-matched re-test (review of paper-repo#12): cells with R=20 runs per instance re-tested on 10 runs, the terms of the ACSPublicCoverage cells
    rt, vt10, af10 = tables.r10_check(files)
    af10.to_parquet(f"{OUT}/agreement_forms_r10.parquet", index=False)
    key = ["dataset", "model", "arm", "nominal_s", "conclusion"]
    nat = ct[key + ["test", "pass_share", "ci_lo", "n_non_tied"]].rename(columns={"test": "test_native", "pass_share": "pass_share_native", "ci_lo": "ci_lo_native", "n_non_tied": "n_non_tied_native"})
    Rn = ia.groupby(["dataset", "model", "arm", "nominal_s"])["R"].max().rename("R_native").reset_index()
    rt = rt.merge(nat, on=key, how="left").merge(Rn, on=["dataset", "model", "arm", "nominal_s"], how="left")
    rt.to_parquet(f"{OUT}/r10_cell_tests.parquet", index=False)
    nv = vt[vt.verdict_kind.isin(["default", "min_sufficient_budget", "default_standin_A_P"])][["dataset", "model", "arm", "conclusion", "verdict_kind", "verdict"]].rename(columns={"verdict": "verdict_native"})
    v10 = vt10.merge(nv, on=["dataset", "model", "arm", "conclusion", "verdict_kind"], how="left").rename(columns={"verdict": "verdict_r10"})
    v10.to_parquet(f"{OUT}/r10_verdicts.parquet", index=False)
    tables.doubling_effect(ia).to_parquet(f"{OUT}/doubling_effect.parquet", index=False)
    tables.cross_explainer(cells).to_parquet(f"{OUT}/cross_explainer.parquet", index=False)
    # E3
    for n in ("variance_components", "variance_sources", "tied_retrain"):
        p = f"results/e3/{n}.parquet"
        if os.path.exists(p): pd.read_parquet(p).to_parquet(f"{OUT}/{n}.parquet", index=False)
    # C4 robustness to the background size: variance sources of two d>=12 cells with m = 50, 100 (results/e3) and 200 background rows
    vb = []
    for m, tag in ((50, "e3m50"), (100, "e3"), (200, "e3m200")):
        p = f"results/{tag}/variance_sources.parquet"
        if not os.path.exists(p): continue
        v = pd.read_parquet(p)
        v = v[((v.dataset == "german") & (v.model == "RF")) | ((v.dataset == "acspubcov") & (v.model == "GBDT"))]
        vb.append(v.assign(background_m=m))
    if vb: pd.concat(vb, ignore_index=True).to_parquet(f"{OUT}/variance_sources_bg_m.parquet", index=False)
    # model accuracy of the main-grid models (seed 0) and of the E3 retrains
    rows = []
    for name, fs in sorted(cells.items()):
        m = json.load(open(fs[0].replace(".npz", ".json")))
        rows.append(dict(dataset=m["dataset"], model=MODEL_NAME[m["model"]], cell="main", model_seed=m["seed"], acc=m["acc"], auc=m["auc"], d=m["d"]))
    acc = pd.DataFrame(rows)
    p = "results/e3/model_accuracy.parquet"
    if os.path.exists(p): acc = pd.concat([acc, pd.read_parquet(p).assign(cell="e3")], ignore_index=True)
    acc.to_parquet(f"{OUT}/model_accuracy.parquet", index=False)
    # runs of arm B whose Kernel SHAP normal matrix was numerically singular (min-norm least squares used); see explain._solve_efficient
    rows = []
    for f in sorted(glob.glob("results/main/*.npz")):
        z = np.load(f)
        sk = [k for k in z.files if k.startswith("sing__B__")]
        if not sk: continue
        m = json.load(open(f.replace(".npz", ".json")))
        for k in sk:
            a = z[k]; rows.append(dict(dataset=m["dataset"], model=MODEL_NAME[m["model"]], d=m["d"], arm="B", n_coalitions=int(k.split("__")[2]),
                                       n_runs=int(a.size), singular_runs=int(a.sum()), singular_share=float(a.mean())))
    sr = pd.DataFrame(rows)   # a (cell, budget) can sit in two parts (the extension part `w` repeats B at the same budgets with more instances): keep the larger
    sr = sr.sort_values("n_runs").drop_duplicates(["dataset", "model", "d", "arm", "n_coalitions"], keep="last").sort_values(["dataset", "model", "n_coalitions"])
    sr.to_parquet(f"{OUT}/singular_runs.parquet", index=False)
    # E4
    for n in ("diagnostics", "diagnostics_summary", "adaptive_curve"):
        p = f"results/e4/{n}.parquet"
        if os.path.exists(p): pd.read_parquet(p).to_parquet(f"{OUT}/{n}.parquet", index=False)
    pd.read_parquet("results/main/linear_validation.parquet").to_parquet(f"{OUT}/linear_validation.parquet", index=False)
    pc = pd.read_csv("results/pilot/pilot_cost.csv")[["ds", "model", "d", "arm", "s", "sec_run", "coal"]]
    pc.to_parquet(f"{OUT}/pilot_cost.parquet", index=False)
    # cells not run: expected by the plan but absent, plus design items that were never scheduled
    have = {}
    for name, fs in cells.items():
        meta, inst, exact, phis = analyze.load_cell(fs)
        have[(meta["dataset"], meta["model"])] = set(phis)
    nr = []
    for ds in ("german", "pima", "gmsc", "acsincome", "acspubcov"):
        for mk in plan.MODELS:
            sp = plan.cell_spec(ds, mk)
            for arm, bl in sp.items():
                for s in bl:
                    key = f"phi__{arm}__{s}"
                    if key not in have.get((ds, mk), set()):
                        nr.append(dict(dataset=ds, model=MODEL_NAME[mk], arm=analyze.ARM_NAME[arm], budget=int(s), reason="planned but no result file (job unfinished or failed)"))
    design = [("arrhythmia", "all", "all", "dataset not run: thin-tier extension cut by the CPU budget"),
              ("all", "SVM", "all", "model not run: extension cut by the CPU budget"),
              ("all", "all", "C", "explainer arm not run (Leverage SHAP / other estimators): extension cut"),
              ("all", "all", "LIME", "explainer not run: out of scope (not a Shapley estimator)"),
              ("all", "all", "G&H test", "Goldwasser-Hooker procedure not implemented in the study")]
    for ds, mdl, arm, why in design: nr.append(dict(dataset=ds, model=mdl, arm=arm, budget=-1, reason=why))
    pd.DataFrame(nr).to_parquet(f"{OUT}/cells_not_run.parquet", index=False)
    # meta
    import shap, sklearn, xgboost, scipy
    cpu = {}
    for f in glob.glob("results/*/*.json"):
        try: cpu[os.path.basename(f)[:-5]] = json.load(open(f)).get("total_s", 0.0)
        except Exception: pass
    # number of d>=12 cells behind "explainer is the smallest source" (E3, library-default budget 2d+2048, top-1 and top-3 agreement)
    expl = {}
    vs = pd.read_parquet(f"{OUT}/variance_sources.parquet") if os.path.exists(f"{OUT}/variance_sources.parquet") else None
    if vs is not None:
        dd = {"german": 20, "acspubcov": 18}
        x = vs[vs.dataset.isin(dd) & vs.source.isin(["explainer", "background", "retrain"])]
        x = x[x.budget == x.dataset.map(lambda a: 2 * dd[a] + 2048)]
        for m in ("top1", "jac3"):
            pv = x.pivot_table(index=["dataset", "model"], columns="source", values=m)
            expl[m] = dict(n_cells=int(len(pv)), explainer_strictly_highest_agreement=int(((pv.explainer > pv.background) & (pv.explainer > pv.retrain)).sum()),
                           explainer_highest_or_tied=int(((pv.explainer >= pv.background) & (pv.explainer >= pv.retrain)).sum()),
                           ties_with_retrain=sorted(f"{a} {b}" for a, b in pv.index[pv.explainer == pv.retrain]))
    meta = dict(explainer_smallest_source=dict(note="d>=12 cells (german, acspubcov x LR, RF, GBDT, MLP) at the library-default budget: cells in which the explainer's single-run disagreement is strictly smaller than both retrain and background, or equal to retrain (additive LR: retrain and explainer give 0 disagreement)", **expl),
                agreement_forms_note="agreement_forms: per cell, conclusion (top1, top3) and stratum (non_tied@0.05, all): share_unanimous = share of instances on which all R runs give the same top-1 feature / the same top-3 set (CP interval unanimous_lo/hi); share_at_bar = share passing the verdict bar (top-1 pair-mean agreement >= 0.95, which is unanimity for R <= 39; top-3 pair-mean Jaccard >= 0.8, not unanimity); mean_agree = mean over instances of the pair-mean agreement (top-1 agreement; top-3 Jaccard); mean_vs_truth = mean over instances of the run-vs-exact-reference agreement. agreement_forms_r10: the same on the first 10 runs per instance (R_used = 10) with the mean/min/max over 20 random 10-subsets in the draws_* columns",
                noise_bias_strict_note="noise_bias_strict: top-1, non-tied@0.05; noise_unanimous = share of instances with all R runs equal, bias_unanimous = share with all R runs equal to the exact top-1 (same terms, so bias > noise cannot arise from R), bias_native = the share-of-runs >= 0.95 bar of noise_bias (tolerates one deviating run at R=20, none at R=10); mean_pair_agree / mean_vs_truth = the continuous means; r10_cell_tests / r10_verdicts: cells with 20 runs per instance re-tested on the first 10 runs (draws_* = tally over 20 random 10-subsets), verdict_r10 beside verdict_native",
                tau_sensitivity_note="tau_sensitivity: A_K default cells (d>=12) and the A_P stand-in D@500, tie threshold tau in {0.01, 0.02, 0.05, 0.10} (tie iff exact gap < tau*sum|phi_ref|), tied share, pass share on non-tied and tied strata with Clopper-Pearson intervals, cell test on the non-tied stratum; tau = 0.05 equals cell_tests",
                lib_2d_note="lib_2d: shap 0.51.0 KernelExplainer at nsamples = 2d and 4d (coalitions_per_run is what the library actually evaluated) on german GBDT, german RF, acspubcov GBDT, 100 instances x 5 runs, vs the exact TreeSHAP reference: arms A_kernel (library default l1_reg=num_features(10)), A_kernel_l1off (same sampler, l1_reg=0) and B; shares over runs with cluster-bootstrap intervals over instances; maxphi_gt_10x = max|phi| of the run above 10x the exact max|phi|",
                e4_oracle_note="diagnostics_summary rows oracle_gap (exact normalised gap of the instance), oracle_err (minus |run gap - exact gap|) and oracle_z (exact gap / SD over the R runs of the paired gap; computed from the same runs that define the label, hence an in-sample ceiling) need the exact reference: only LR/RF/GBDT cells and d<=11 cells of E4 (not MLP at d>=12); not available to a deployed run",
                commit=subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
                versions=dict(python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__, scipy=scipy.__version__,
                              sklearn=sklearn.__version__, shap=shap.__version__, xgboost=xgboost.__version__),
                ci_method=analyze.CI_METHOD, primary=dict(top1=dict(measure="top1_agree", k=1, threshold=0.95),
                                                         top3=dict(measure="jaccard_k", k=3, threshold=0.8), cell_pass_share=0.90, tie_tau=0.05),
                noise_bias_rule=("noise = share of non-tied@0.05 instances whose top-1 agreement between two runs (all run pairs) is >= 0.95; "
                                 "bias = share of the same instances whose share of runs with top-1 equal to the reference top-1 is >= 0.95 "
                                 "(measure top1_vs_truth). Same instance set, same 0.95 rule; Clopper-Pearson 95% intervals."),
                model_accuracy_note="acc and auc: held-out 30% stratified test split (split seed 0) of the whole dataset, not the explained instances; "
                                    "test rows: german 300, pima 231, gmsc 45000, acsincome 15003, acspubcov 10688",
                model_seeds="E2 main grid: one trained model per (dataset, model), model_seed 0, so every E2 verdict is for that one trained model. Retrain seeds appear only in E3 (variance_components)",
                min_sufficient_rule="verdict_table kind min_sufficient_budget: smallest budget of {2d,4d,8d,16d,s_def} (s_def = 2d+2048 for d>=12; the exact default at d<=11 is not a sampling budget and is excluded for arm B) at which the cell test passes and stays passing at every larger budget of that set; the 4x-default point enters only the default verdict (kind default, A_K)",
                e4_note="E4 diagnostics are for arm B at budgets 4d,8d,16d,32d (not A_K); non_repro = a run whose top-1 (top-3 Jaccard) agreement with the other runs of the same instance and budget averages below 0.95 (0.8); dev = first half of the cell instances, test = second half; base_rate in diagnostics_summary = share of non_repro over the test-half (instance, run) pairs pooled over the budgets (per-budget rows: that budget); the logistic combination is trained on German dev, other datasets are held out. adaptive_curve gain = adaptive reproducibility minus one run at the same mean cost (log2-interpolated fixed levels), gain_lo/gain_hi = cluster bootstrap over test instances (B=1000; the dev quantile cut is held fixed)",
                variance_sources_note="within (dataset, model, budget) the retrain, background and explainer columns are computed on the same instances (the E3 cell instance set); explainer is averaged over the ten E3 cells",
                wall_seconds_per_part=cpu, wall_seconds_total=sum(cpu.values()), background_m=analyze.M_BG,
                parts_per_cell={n: [os.path.basename(f) for f in fs] for n, fs in cells.items()})
    json.dump(meta, open(f"{OUT}/meta.json", "w"), indent=1, default=str)
    print("assembled", len(ia), "instance rows;", len(cs), "summary rows;", len(vt), "verdict rows")


if __name__ == "__main__":
    main()
