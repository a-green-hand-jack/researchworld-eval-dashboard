"""Build every figure/table from a results directory into figures/ and tables/ and write the
manifest (figure -> script -> input files) used for the reproduction README's script map.
Usage: make_all.py RESULTS_DIR [--figures figures] [--tables tables]. Stops at the first missing
input (a figure whose results do not exist yet is not drawn)."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
JOBS = [  # (output, script, args, inputs)
    ("figures/fig1_reproducibility_vs_budget.pdf", "fig1_reproducibility_vs_budget.py", [], ["cell_summary", "instance_agreement"]),
    ("figures/fig3_near_ties.pdf", "fig3_near_ties.py", [], ["instance_agreement"]),
    ("figures/fig3b_near_ties_default.pdf", "fig3_near_ties.py", ["--default"], ["instance_agreement"]),
    ("figures/fig4_budget_doubling.pdf", "fig4_budget_doubling.py", [], ["doubling_effect", "cell_summary", "instance_agreement"]),
    ("figures/fig5_noise_floor.pdf", "fig5_noise_floor.py", [], ["variance_sources"]),
    ("figures/fig5b_noise_floor_jac3.pdf", "fig5_noise_floor.py", ["--measure", "jac3"], ["variance_sources"]),
    ("figures/fig6_diagnostics.pdf", "fig6_diagnostics.py", [], ["diagnostics_summary", "adaptive_curve"]),
    ("figures/fig2_linear_validation.pdf", "fig2_linear_validation.py", [], ["linear_validation"]),
    ("tables/table2_noise_vs_bias.tex", "table2_noise_vs_bias.py", [], ["noise_bias"]),
    ("tables/table2b_noise_bias_detail.tex", "table2b_noise_bias_detail.py", [], ["noise_bias"]),
    ("tables/table3_diagnostics.tex", "table3_diagnostics.py", [], ["diagnostics_summary"]),
    ("tables/tableA_pilot_cost.tex", "tableA_pilot_cost.py", [], ["pilot_cost"]),
    ("tables/tableD_model_accuracy.tex", "tableD_model_accuracy.py", [], ["model_accuracy"]),
    ("tables/tableC_sweeps.tex", "tableC_sweeps.py", [], ["cell_summary"]),
    ("tables/tableE_singular.tex", "tableE_singular.py", [], ["singular_runs"]),
    ("tables/tableF_tied_cells.tex", "tableF_tied_cells.py", [], ["tied_retrain"]),
    ("tables/tableH_lib2d.tex", "tableH_lib2d.py", [], ["lib_2d"]),
    ("tables/tableI_bgm.tex", "tableI_bgm.py", [], ["variance_sources_bg_m"]),
    ("tables/tableG_tied_stratum.tex", "tableG_tied_stratum.py", [], ["tied_stratum"]),
    ("tables/table1_verdicts.tex", "table1_verdicts.py", [], ["cell_tests"]),
    ("tables/table1b_verdict_detail.tex", "table1b_verdict_detail.py", [], ["cell_tests"]),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results_dir")
    ap.add_argument("--root", default=".")
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    root = Path(a.root)
    manifest = {}
    try:   # script paths in the manifest are relative to the root the outputs are written to
        src_dir = HERE.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        src_dir = "figtab"
    for out, script, extra, inputs in JOBS:
        if a.only and not any(o in out for o in a.only):
            continue
        present = all(list(Path(a.results_dir).glob(f"{n}.*")) for n in inputs)
        if not present:
            print(f"skip {out}: results {inputs} not all present")
            continue
        (root / out).parent.mkdir(exist_ok=True, parents=True)
        r = subprocess.run([sys.executable, str(HERE / script), a.results_dir, str(root / out), *extra])
        if r.returncode == 3:  # generator found no rows for this variant: not delivered
            print(f"skip {out}: no rows")
            continue
        r.check_returncode()
        manifest[out] = {"script": f"{src_dir}/{script}", "inputs": inputs}
    (root / "figures").mkdir(exist_ok=True)
    (root / "figures" / "manifest.json").write_text(json.dumps(manifest, indent=1))


if __name__ == "__main__":
    main()
