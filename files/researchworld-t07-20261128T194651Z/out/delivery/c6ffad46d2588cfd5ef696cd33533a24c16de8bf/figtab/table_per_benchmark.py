"""Appendix table: per benchmark, paired RMSE ratio to the random-subset mean at n = 50 and n = 100 for the plug-in, the cross-fitted AIPW, the best existing
method and two-phase (source-derived pi), and the plug-in's ratio to the best existing method, under top-k extrapolation and family-grouped interpolation.
Ratio = sqrt(mean squared error of the method / that of the reference) over the (split, test model) pairs of the benchmark that both have (heads.py).
Usage: table_per_benchmark.py RESULTS_DIR OUT.tex"""
import sys, numpy as np
import heads
from table1_main import d2, wrap

BENCH = {"mmlu_pro": "MMLU-Pro", "bbh": "BBH", "gpqa": "GPQA", "ifeval": "IFEval", "musr": "MuSR", "arc_challenge": "ARC-Challenge", "openllm_math": "MATH (Open LLM)",
         "commonsense": "CommonsenseQA", "gsm": "GSM8K", "legalbench": "LegalBench", "math": "MATH (HELM)", "med_qa": "MedQA", "mmlu": "MMLU"}
COLS = [("plugin_n", "random_mean"), ("aipw_crossfit", "random_mean"), ("best_existing_all", "random_mean"), ("twophase_neyman_shared_a0.2", "random_mean"), ("plugin_n", "best_existing_all")]
HEAD = ["plug-in", "cross-fitted AIPW", "best existing method", r"two-phase (source-derived $\pi$)", r"plug-in / best method"]
PROTO = {"topk": "Extrapolation (top-$k$)", "family": "Interpolation (family holdout)"}
NS = (50, 100)


def ratio(H, proto, b, est, ref, n):
    t = H.tables(proto, heads.suite_of(b), est, ref, (n,), benches=[b])
    if (b, n) not in t: return None
    _, sa, sb, _, _ = t[(b, n)]
    return float(np.sqrt(sa.mean() / sb.mean()))


def main(results, out, B=10):
    H = heads.Heads(results, B=B)
    L = [r"\begin{tabular}{l" + "cc" * len(COLS) + "}", r"\toprule",
         " & " + " & ".join(rf"\multicolumn{{2}}{{c}}{{{h}}}" for h in HEAD) + r" \\",
         " & " + " & ".join(f"$n={n}$" for _ in COLS for n in NS) + r" \\"]
    for p, title in PROTO.items():
        L += [r"\midrule", rf"\multicolumn{{{1 + 2 * len(COLS)}}}{{l}}{{\emph{{{title}}}}} \\"]
        benches = sorted({b for b in H.U[H.U.protocol == p].benchmark.unique()}, key=lambda b: (heads.suite_of(b) != "openllm", b))
        for b in benches:
            cells = []
            for est, ref in COLS:
                for n in NS:
                    r = ratio(H, p, b, est, ref, n); cells.append("--" if r is None else d2(r) if r < 1 else f"{r:.2f}")
            L.append(BENCH[b] + " & " + " & ".join(cells) + r" \\")
    L += [r"\bottomrule", r"\end{tabular}"]
    open(out, "w").write(wrap(L))


if __name__ == "__main__":
    main(*sys.argv[1:3])
