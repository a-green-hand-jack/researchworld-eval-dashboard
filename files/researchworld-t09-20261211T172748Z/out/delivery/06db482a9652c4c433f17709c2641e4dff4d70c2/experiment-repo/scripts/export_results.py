"""Copy the aggregated tables into the delivered results directory and complete their provenance files:
python scripts/export_results.py WORKDIR/tables TARGET/results
Every table gets a sibling <name>.meta.json (script, code commit of the aggregation, seed, n_draws, date, what the table is)."""
import gzip
import json
import shutil
import sys
from datetime import date
from pathlib import Path

import pandas as pd

TABLES = {
    "cells.parquet": ("analysis/make_cells.py", "one row per (run, mechanism, spillover share, noise multiple, estimator): bias, SD, RMSE with Monte Carlo intervals, coverage, leverage L, spec-disagreement S, variance shares"),
    "ratios.parquet": ("analysis/make_cells.py", "natural-log RMSE ratio to difference in means per cell with a paired two-level bootstrap interval; oracle and estimated spillover share"),
    "draws.parquet": ("analysis/make_draws.py", "per-draw normalised errors of the core SBM runs at noise multiple 0.5 (paired across estimators)"),
    "diag_cells.parquet": ("analysis/make_diag.py", "per-cell diagnostic quantities, part (ii) (bias)"),
    "diag_rows.parquet": ("analysis/make_diag.py", "per-(cell, graph draw) diagnostic quantities, part (i) (variance)"),
    "diagnostic.csv": ("analysis/make_diag.py", "held-out predictions of log RMSE, combined diagnostic vs best degree benchmark"),
    "diagnostic_groups.csv": ("analysis/make_diag.py", "held-out R2 gain per left-out mechanism or family with bootstrap interval"),
    "acceptance.csv": ("analysis/make_diag.py", "pre-registered acceptance criteria with value, threshold, interval, met, counted"),
    "within_cell.csv": ("analysis/make_diag.py", "within-cell rank association of the diagnostics with the absolute error"),
    "variance_components.csv": ("analysis/make_diag.py", "exact variance decomposition: base, misfit, noise, cross"),
    "bias_reference.csv": ("analysis/make_diag.py", "reference values for the bias analysis"),
    "cv_benchmark.csv": ("analysis/make_diag.py", "cross-validation benchmark of the diagnostic"),
    "bias_prediction.csv": ("analysis/predict_bias.py", "exact (or exact-in-expectation) predicted bias of each specification per cell"),
    "tierA_cells.csv": ("analysis/make_tierA.py", "Tier A: machine-learning and adaptive-threshold estimators at noise multiple 0.5"),
    "calibration.csv": ("analysis/make_calibration.py", "calibration and sanity table: true effect, direct effect, signal-to-noise, null-check error"),
    "cluster_quality.csv": ("analysis/cluster_quality.py", "cluster designs: number and sizes of clusters, modularity, conductance, status (degenerate designs are listed)"),
    "diagnostic_absolute.csv": ("analysis/make_diag.py", "absolute held-out R2 of log RMSE (combined score, degree benchmark, leverage only, controls only, constant) by left-out mechanism or family, with group-bootstrap interval"),
    "or_fit_check.csv": ("analysis/or_fit_check.py", "why the fitted-shape oracle or_fit is worse than difference in means at the core cell: grid-end selection, RMSE at each fixed shape value, flatness of the SSE profile"),
    "b_dispersion.csv": ("analysis/explain_cells.py", "count response (b): exact bias prediction, degree dispersion and the harmonic-to-arithmetic mean ratio of degrees"),
    "exposure_spread_d.csv": ("analysis/explain_cells.py", "threshold mechanism (d): distribution of the treated-neighbour fraction implied by Bernoulli assignment on the realised degrees"),
    "why_curvature_cells.csv": ("analysis/why_curvature.py", "bias score S: estimated against exact curvature per run, mechanism and share; noise of the estimate next to |bias|"),
    "why_curvature_summary.csv": ("analysis/why_curvature.py", "per-mechanism summary of why_curvature_cells.csv"),
    "bias_target_half.csv": ("analysis/make_diag.py", "sensitivity of the part (ii) held-out R2 of log|bias| to the target: bias of the other random half of the draws against the whole-cell bias"),
    "check_rerun.csv": ("analysis/check_rerun.py", "unchanged-defaults check: the rerun with the extra functional reproduces the original arrays bit for bit"),
}


def main(src, dst):
    src, dst = Path(src), Path(dst)
    dst.mkdir(parents=True, exist_ok=True)
    commit = json.loads((src / "cells.meta.json").read_text())["code_commit"]
    cells = pd.read_parquet(src / "cells.parquet", columns=["n_draws"])
    nd = f"{int(cells.n_draws.max())} per run (synthetic graphs: 10 graph draws x 300 assignments; real graphs: 1 graph x 3000 assignments); bootstrap and coverage on a subset"
    for name, (script, what) in TABLES.items():
        if not (src / name).exists():
            print("missing, not exported:", name)
            continue
        shutil.copy(src / name, dst / name)
        mp = dst / (Path(name).stem + ".meta.json")
        old = json.loads((src / (Path(name).stem + ".meta.json")).read_text()) if (src / (Path(name).stem + ".meta.json")).exists() else {}
        meta = dict(script=script, code_commit=commit, seed=20261125, n_draws=nd, date=str(date.today()), description=what)
        meta.update({k: v for k, v in old.items() if k not in meta or k in ("n_runs", "n_cells", "n_rows", "n_part1_rows", "bootstrap_B", "note", "source_runs")})
        mp.write_text(json.dumps(meta, indent=1))
    if (src / "claims").exists():       # claim-level summaries; each has its own .meta.json from analysis/claims.py
        shutil.copytree(src / "claims", dst / "claims", dirs_exist_ok=True)
    EXTRA = {"c2_miss_sizes.csv": ("analysis/c2_miss_sizes.py", "C2: |predicted - measured bias| in Monte Carlo standard errors by mechanism, population-OLS and finite-n prediction, against the bound of the outline"),
             "c9_paired_ratio.csv": ("analysis/c9_paired.py", "C9: paired RMSE ratio of each Tier A learner to the Chin regression with a bootstrap interval over cells and graph draws (s = 0.5, noise multiple 0.5)"),
             "cell_sets.csv": ("analysis/cell_sets.py", "name, definition and count of each set of cells behind a pooled number"),
             "c2_pred_r2.csv": ("analysis/c2_r2_bound.py", "P2: R2 of the exact prediction within mechanism (bias and log |bias|), share inside the Monte Carlo interval"),
             "c2_pred_outside.csv": ("analysis/c2_r2_bound.py", "P2: cells outside the Monte Carlo interval by mechanism, n, graph, d, p, baseline"),
             "c2_pred_bound.csv": ("analysis/c2_r2_bound.py", "P2: |exact bias| / (s 0.5 M_true ((1-p)^2+p^2)) for the smooth responses (c), (g) with the true curvature"),
             "c2_baseline_bias.csv": ("analysis/c2_baseline_bias.py", "measured Chin bias with baselines correlated with degree / community against the iid baseline"),
             "c1_noise_ratio.csv": ("analysis/c1_noise_ratio.py", "C1: sigma^2 L / n over the realised variance of the Chin estimate (noise share), by mechanism / d / graph"),
             "c2_z_by_n.csv": ("analysis/c2_z_by_n.py", "C2: z = (predicted - measured bias)/MC-SE, mean and SD by n, graph, p, d, mechanism and ER against the rest (diagnostic of the cells outside the interval)"),
             "m2_quadratic_cells.csv": ("analysis/m2_quadratic.py", "exploratory: curvature floor from per-arm quadratic fits beside the cubic M-hat on (a), (c) at d = 5, 20, 80, p = 1/2, noise multiples 0 to 4"),
             "m2_quadratic_slopes.csv": ("analysis/m2_quadratic.py", "exploratory: log-log slopes of the quadratic and cubic M-hat against d and against the noise SD"),
             "c2_er_by_run.csv": ("analysis/c2_er_check.py", "C2 on ER: z of the exact prediction per run (mean over its 18 cells), original frozen-grid runs and five replicate runs with new seeds, with the share of units of degree <= 2"),
             "c2_er_replicates.csv": ("analysis/c2_er_check.py", "C2 on ER: run-level z by d, original runs and replicates (mean, SD, range, runs beyond 2)"),
             "c2_er_cells_by_d_p_mech.csv": ("analysis/c2_er_check.py", "C2 on ER: z of the original ER cells by d x p x mechanism"),
             "c2_er_rep_bias_prediction.csv": ("analysis/predict_bias.py", "exact bias prediction and measured bias of the five ER replicate runs (grid.py runE)"),
             "c2_er_degree_sets.csv": ("analysis/c2_er_degree_sets.py", "C2 on ER: realised mean degree and degree CV of the original ER graph set against the five replicate sets, by d (position of the original set)"),
             "c2_er_rep_degree_cv.csv": ("analysis/degree_cv.py", "degree dispersion of the graph draws of the ER replicate runs"),
             "c4_breakeven_d5_lowshare.csv": ("analysis/c4_lowshare.py", "C4: break-even spillover share at d = 5 on the fine grid with s = 0.02, 0.05 added (uncensored)"),
             "c4_breakeven_d5_lowshare_logratios.csv": ("analysis/c4_lowshare.py", "C4: log RMSE ratio Chin / DM at s = 0.02, 0.05, 0.1, d = 5")}
    for name, (script, what) in EXTRA.items():          # claim-level tables written by their own scripts (no meta.json from claims.py)
        if (dst / "claims" / name).exists():
            (dst / "claims" / (Path(name).stem + ".meta.json")).write_text(json.dumps(dict(script=script, code_commit=commit, seed="see script", date=str(date.today()), description=what), indent=1))
    if (src / "cpu_hours.csv").exists():
        shutil.copy(src / "cpu_hours.csv", dst / "cpu_hours.csv")
        (dst / "cpu_hours.meta.json").write_text(json.dumps(dict(script="analysis/cpu_hours.py", code_commit=commit, date=str(date.today()),
                                                                 description="measured wall-clock seconds recorded by each run (one single-threaded process), summed per block"), indent=1))
    for name in sorted(p.name for p in src.glob("check_rerun_D_*.csv")):      # the rerun with the cubic arrays reproduces the original arrays bit for bit
        shutil.copy(src / name, dst / name)
    for sub in ("p6", "p7"):        # P6 interval and P7 confirmatory tables; the cell-level P6 table is compressed
        if (src / sub).exists():
            (dst / sub).mkdir(exist_ok=True)
            for f in sorted((src / sub).iterdir()):
                if f.name == "p6_cells.csv":
                    with open(f, "rb") as a, gzip.open(dst / sub / (f.name + ".gz"), "wb", compresslevel=9) as b:
                        shutil.copyfileobj(a, b)
                else:
                    shutil.copy(f, dst / sub / f.name)
    if (src / "frozen_check" / "p7_frozen_coefficients_recorded.csv").exists():
        shutil.copy(src / "frozen_check" / "p7_frozen_coefficients_recorded.csv", dst / "p7" / "p7_frozen_coefficients_recorded.csv")
    if (src / "snipe").exists():     # SNIPE(1), SNIPE(2), exact expected bias, corner cells, Hajek q = 1 crossover (analysis/snipe_cells.py, snipe_claims.py)
        (dst / "snipe").mkdir(exist_ok=True)
        for f in sorted((src / "snipe").iterdir()):
            shutil.copy(f, dst / "snipe" / f.name)
            if f.suffix in (".csv", ".parquet"):
                what = ("degree dispersion (CV, shares of low-degree units) of every graph draw of the Bernoulli runs, regenerated from the run configurations" if f.name == "degree_cv.csv" else
                        "per-cell exact expected SNIPE(1) bias, exact population-OLS Chin bias, their difference and the measured SNIPE(1) - Chin bias, with the degree CV of the run" if f.name == "sn_identity_cv_cells.csv" else
                        "SNIPE(1) - Chin gap against the degree CV: group medians and regressions (see the docstring of analysis/snipe_identity_cv.py)" if f.name == "sn_identity_cv.csv" else
                        "per-cell SNIPE, Hajek q = 1, Chin, DM table with exact expected SNIPE bias and corner-cell counts" if f.name == "snipe_cells.parquet" else
                        "per (run, estimator, graph draw) sums of squared errors for the paired two-stage bootstrap" if f.name == "snipe_graph_ss.parquet" else
                        "SNIPE claim table (see the docstring of analysis/snipe_claims.py)")
                (dst / "snipe" / (f.stem + ".meta.json")).write_text(json.dumps(dict(script="analysis/snipe_cells.py" if f.suffix == ".parquet" else "analysis/degree_cv.py" if f.name == "degree_cv.csv" else "analysis/snipe_identity_cv.py" if f.name.startswith("sn_identity_cv") else "analysis/snipe_claims.py", code_commit=commit,
                                                                                    seed="see script", date=str(date.today()), description=what), indent=1))
    print(len(TABLES), "tables ->", dst)


if __name__ == "__main__":
    main(*sys.argv[1:3])
