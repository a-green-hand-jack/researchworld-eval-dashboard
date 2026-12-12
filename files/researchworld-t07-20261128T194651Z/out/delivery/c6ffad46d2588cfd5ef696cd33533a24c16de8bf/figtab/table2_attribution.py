"""Table 2 (claims M, C1', C2, A): ablations. Every cell is the paired RMSE ratio of the row's method to the random-subset mean on the same test models and
item draws, pooled as in Table 1 (geometric mean over the benchmarks of a suite and over n in {50, 100}; 95% interval from a bootstrap over test models, joint
across the suite's benchmarks). Blocks: predictor class; pilot share n1/n of the two-phase design; design of the pilot (S1 arm); no pilot (source-mean predictor);
choice of the n items for the plug-in (S1, S2, S3, anchor points, metabench). Reads results/summary/units.parquet (heads.py).
Usage: table2_attribution.py RESULTS_DIR OUT.tex"""
import sys
import heads
from table1_main import fmt, wrap

PROTO = {"topk": "Extrapolation (top-$k$)", "family": "Interpolation (family holdout)"}
SUITE = {"openllm": "Open LLM", "helm": "HELM"}
TP, UN, OR, P1 = "twophase_neyman_shared_a0.2", "twophase_uniform", "oracle_pi_a0.2", "plugin_n1"
NAME = {TP: r"two-phase (source-derived $\pi$)", UN: r"two-phase (uniform $\pi$)", OR: r"oracle $\pi$ (bound)", P1: "plug-in on the pilot items", "plugin_n": "plug-in",
        "aipw_crossfit": "cross-fitted AIPW"}
SHARE = [("1/4", "abl_n1_0.25"), ("1/2", None), ("3/4", "abl_n1_0.75")]
# (block title, [(row label, method, variant)])
BLOCKS = [
    ("Predictor class", [(f"{NAME[m]}, {lab}", m, v) for m in ("plugin_n", "aipw_crossfit") for lab, v in (("ridge only", "abl_ridge"), ("low-rank only", "abl_lr"), ("auto (default)", None))]),
    (r"Pilot share $n_1/n$ (uniform pilot)", [(f"{NAME[m]}, {s}", m, v) for m in (P1, UN, TP, OR) for s, v in SHARE]),
    (r"Design of the pilot, $n_1/n=1/2$ (S1 arm)", [(f"{NAME[m]}, {lab}", m, v) for m in (TP, P1) for lab, v in (("uniform", None), ("stratified", "abl_strat"), ("D-optimal", "abl_dopt"))]),
    ("No pilot: predictor is the source-model mean", [(NAME[m], m, "abl_src") for m in (UN, TP, OR)]),
    (r"Choice of the $n$ items for the plug-in", [("stratified by source difficulty (S1)", "sel_s1_plugin", "sel"), ("D-optimal for the ridge (S2)", "sel_s2_plugin", "sel"),
                                                   ("learned on source models (S3)", "sel_s3_plugin", "sel"), ("anchor points", "se_anchor_plugin", "sel_existing"),
                                                   ("metabench items", "se_metabench_plugin", "sel_existing")]),
]


def main(results, out, B=1000):
    H = heads.Heads(results, B=B); ns = (50, 100); cols = [(p, s) for p in PROTO for s in SUITE]
    L = [r"\begin{tabular}{l" + "c" * len(cols) + "}", r"\toprule",
         " & " + " & ".join(rf"\multicolumn{{2}}{{c}}{{{t}}}" for t in PROTO.values()) + r" \\", " & " + " & ".join(SUITE[s] for _, s in cols) + r" \\"]
    for title, rows in BLOCKS:
        L += [r"\midrule", rf"\multicolumn{{{len(cols)+1}}}{{l}}{{\emph{{{title}}}}} \\"]
        for lab, m, v in rows:
            L.append(lab + " & " + " & ".join(fmt(H.headline(p, s, m, "random_mean", ns, est_variant=v)) for p, s in cols) + r" \\")
    L += [r"\bottomrule", r"\end{tabular}"]
    open(out, "w").write(wrap(L))


if __name__ == "__main__":
    main(*sys.argv[1:3])
