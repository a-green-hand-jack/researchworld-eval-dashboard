"""Rebuild every figure and table: python3 -I figures/make_all.py <results_dir>  (writes figures/ and tables/ next to this file's parent).

Each generator reads only files of experiment-repo's results/ and refuses inputs that results/README.md does not mark `final`.
Plotting only: no random numbers are drawn here (the schematic Fig 1 uses a fixed seed).
"""
import os, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
res = sys.argv[1]
JOBS = [("fig1_setup.py", [], "figures"), ("fig2_law_synth.py", [], "figures"), ("fig3_law_real.py", [], "figures"),
        ("fig3_law_real.py", ["--panels", "aggregate"], "figures"), ("fig4_selinf.py", [], "figures"),
        ("fig5_conditions.py", [], "figures"), ("figA1_influence.py", [], "figures"), ("figA4_fourterm.py", [], "figures"), ("figA5_estimation.py", [], "figures"),
        ("tab1_profile.py", [], "tables"), ("tab2_kstar.py", [], "tables"), ("tab3_decomp.py", [], "tables"),
        ("tab4_conditions.py", [], "tables"), ("tab5_factorial.py", [], "tables"), ("tab7_learning.py", [], "tables"),
        ("tab6_kq.py", [], "tables"), ("tab8_llm.py", [], "tables")]
for script, extra, out in JOBS:
    args = [res, os.path.join(root, out)] if script != "fig1_setup.py" else [os.path.join(root, out)]
    subprocess.run([sys.executable, "-I", os.path.join(here, script)] + args + extra, check=True)
