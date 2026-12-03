"""E2 design (synthetic known-truth sweep), fixed BEFORE any E2 width/coverage result was computed (the E2a variance check
and the E1/E3 designs did not look at it). Scenario = Synth(kind, strength, ytype, sigma, hetero); f ~ Beta(0.6, 1.2).

D_rel = D / E Var(Y|S) spans 0 to ~4 (log-spaced on purpose: the real screen values lie in 1e-4..1e-2, Table 1).
Cells: n in N_GRID, N/n in RATIOS, dropped if N > N_CAP. R draws per cell, same-draw pairing across methods.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from pwci.synth import Synth

N_GRID = [30, 50, 100, 200, 500, 1000]
RATIOS = [1, 10, 100]
N_CAP = 30000
R = 4000
SEED_BASE = 20261204

SCEN = {
    # designed no-gain: D = 0 exactly (linear m) and f useless (constant m)
    "linear_bin": Synth("linear", 1.0),
    "linear_cont_s0.3": Synth("linear", 1.0, ytype="cont", sigma=0.3),
    "const_bin": Synth("const", 1.0),
    "const_cont_s0.3": Synth("const", 1.0, ytype="cont", sigma=0.3),
    # miscalibration sweep, binary Y
    "sigmoid_bin_s0.5": Synth("sigmoid", 0.5),
    "sigmoid_bin_s1": Synth("sigmoid", 1.0),
    "concave_bin_s1": Synth("concave", 1.0),
    "ushape_bin_s0.5": Synth("ushape", 0.5),
    "step_bin_s0.5": Synth("step", 0.5),
    "ushape_bin_s1": Synth("ushape", 1.0),
    "step_bin_s1": Synth("step", 1.0),
    # continuous Y, sigma 0.3
    "concave_cont_s0.3": Synth("concave", 1.0, ytype="cont", sigma=0.3),
    "ushape_cont_s0.3_a0.5": Synth("ushape", 0.5, ytype="cont", sigma=0.3),
    "ushape_cont_s0.3_a1": Synth("ushape", 1.0, ytype="cont", sigma=0.3),
    "step_cont_s0.3_a1": Synth("step", 1.0, ytype="cont", sigma=0.3),
    # continuous Y, sigma 0.1 (high signal-to-noise)
    "sigmoid_cont_s0.1": Synth("sigmoid", 1.0, ytype="cont", sigma=0.1),
    "concave_cont_s0.1": Synth("concave", 1.0, ytype="cont", sigma=0.1),
    "ushape_cont_s0.1_a0.5": Synth("ushape", 0.5, ytype="cont", sigma=0.1),
    "ushape_cont_s0.1_a1": Synth("ushape", 1.0, ytype="cont", sigma=0.1),
    "step_cont_s0.1_a1": Synth("step", 1.0, ytype="cont", sigma=0.1),
    # heteroscedastic
    "ushape_het_a0.5": Synth("ushape", 0.5, ytype="cont", sigma=0.3, hetero=True),
    "step_het_a0.5": Synth("step", 0.5, ytype="cont", sigma=0.3, hetero=True),
}


def cells():
    return [(n, n * r) for n in N_GRID for r in RATIOS if n * r <= N_CAP]


if __name__ == "__main__":
    for k, S in SCEN.items():
        print(f"{k:26s} D={S.D:.5f} EVar={S.EVar:.4f} D_rel={S.D_rel:.4f}")
    print(cells())
