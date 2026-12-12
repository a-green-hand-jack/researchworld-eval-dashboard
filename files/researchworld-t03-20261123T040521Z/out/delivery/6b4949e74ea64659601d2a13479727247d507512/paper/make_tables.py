"""Writes the appendix table bodies of the paper (paper/tables/*.tex) from results/. usage: python3 paper/make_tables.py (repository root)"""
import pandas as pd
from decimal import Decimal, ROUND_HALF_UP

def h(x, nd=2):
    return str(Decimal(repr(round(float(x), 9))).quantize(Decimal(1).scaleb(-nd), ROUND_HALF_UP))

def sg(x):
    t = h(x, 3)
    return "$0.000$" if float(t) == 0 else ("$+%s$" % t if float(t) > 0 else "$-%s$" % t.lstrip("-"))

NAMES = {"ACSEmployment_dfull_gbdt_s0": "ACS GBDT", "ACSEmployment_dfull_lr_s0": "ACS LR", "ACSEmployment_dfull_mlp_s0": "ACS MLP",
         "german_dfull_gbdt_s0": "German GBDT", "german_dfull_lr_s0": "German LR", "german_dfull_mlp_s0": "German MLP"}

# E0b: library KernelExplainer against the re-implementation
s = pd.read_csv("results/e0_library_summary.csv")
arm = {"kshap_default": "default", "kshap_l1off": "$\\ell_1$ off"}
rows = []
for c, n in NAMES.items():
    for a in ("kshap_default", "kshap_l1off"):
        r = s[(s.cell == c) & (s.arm == a)].iloc[0]
        rows.append("%s & %s & %s & %s & %s & %s & %s [%s, %s] \\\\" % (
            n, arm[a], h(r.mean_r3_library, 3), h(r.mean_r3_reimpl, 3), h(r.F3_library), h(r.F3_reimpl),
            sg(r.diff_r3), sg(r.diff_lo), sg(r.diff_hi)))
open("paper/tables/tab_e0b.tex", "w").write(" \\\\\n".join(r.removesuffix(" \\\\") for r in rows) + "\n")

# E8: SamplingExplainer against KernelSHAP
e = pd.read_csv("results/e8_sampling_summary.csv")
def g(c, m, st=None):
    x = e[(e.cell == c) & (e.method == m)]
    if st:
        x = x[x.setting.str.startswith(st)]
    assert len(x) == 1
    return x.iloc[0]
rows = []
for c, n in NAMES.items():
    a, b, c64 = g(c, "SamplingExplainer", "nsamples=1000"), g(c, "SamplingExplainer", "nsamples=31000"), g(c, "SamplingExplainer", "nsamples=64000")
    kd, ko = g(c, "kshap_default"), g(c, "kshap_l1off")
    rows.append("%s & %s & %s & %sk & %s & %s & %sk & %s & %s \\\\" % (
        n, h(a.rows, 0), h(a.r3), h(b.rows / 1e3, 0), h(b.r3), h(c64.r3), h(kd.rows / 1e3, 1), h(kd.r3), h(ko.r3)))
open("paper/tables/tab_e8.tex", "w").write(" \\\\\n".join(r.removesuffix(" \\\\") for r in rows) + "\n")
