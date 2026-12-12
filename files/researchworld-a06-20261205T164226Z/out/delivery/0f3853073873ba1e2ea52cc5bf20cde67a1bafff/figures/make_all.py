"""Make every figure and table whose input exists in results/, then verify. usage: python3 figures/make_all.py"""
import importlib, os, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__)); root = os.path.dirname(here)
sys.path[:0] = [here, os.path.join(root, "tables")]
from common import path

JOBS = [("fig_E1_gap", ["cells_real.csv"]), ("fig_E2_laws", ["predictors_real.csv"]), ("fig_E5_conclusions", ["conclusions_real.csv"]),
        ("fig_E6_coverage", ["cells_real.csv"]), ("fig_E7_matched", ["cells_real.csv"]), ("fig_E4_controls", ["controls.json"]),
        ("tab_E6_protocols", ["cells_real.csv"]), ("tab_E6_protocols_A", ["cells_real.csv"]), ("tab_E6_protocols_B", ["cells_real.csv"]), ("tab_E0_pilot", ["pilot_descriptives.csv"]),
        ("tab_E3_prederr", ["pred_err_real.csv"]), ("tab_E9_dspy", ["dspy_runs.csv"])]
if os.path.exists(path("pred_err_synth.csv")):
    JOBS.append(("tab_E3_prederr_synth", ["pred_err_synth.csv"]))
for mod, need in JOBS:
    if all(os.path.exists(path(n)) for n in need):
        importlib.import_module(mod).main()
    else:
        print("skipped", mod, "(missing", [n for n in need if not os.path.exists(path(n))], ")")
import facts, takeaways, make_map; facts.main(); takeaways.main(); make_map.main()
sys.exit(subprocess.call([sys.executable, os.path.join(here, "verify.py")]))
