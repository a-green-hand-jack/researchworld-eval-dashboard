"""Generate the main and supplemental displays using the frozen study results."""

from argparse import ArgumentParser
from pathlib import Path

import pandas as pd

from gate_study import simulate

from .figure_style import save, setup
from .render import ROOT, alignment_plot, degree_plot, kernel_plot, mapping_plot, twin_plot, write_manifest
from .table_fragments import (main_table, mapping_tradeoff, paired_diagnostics, prediction_tradeoff,
                              public_support, scaling)


def cell(family, n, d=None):
    return {"family": family, "n_nominal": n, "d_nominal": d}


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("--results", required=True, type=Path, help="Directory from gate_study.summarize")
    p.add_argument("--output", default=ROOT / "figtab" / "assets", type=Path)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    names = ("support", "decomposition", "errors", "twins", "paired", "graphs", "paired_support",
             "example_kernel", "prediction")
    paths = {key: args.results / f"{key}.tsv" for key in names}
    data = {key: pd.read_csv(path, sep="\t") for key, path in paths.items()}
    support, dec = data["support"], data["decomposition"]
    errors, pairs = data["errors"], data["paired"]
    snap = cell("snap", 4039)
    stan = cell("stanford3", 11586)
    reg = cell("regular", 4096, 128)
    reg8 = cell("regular", 4096, 8)
    sbm = cell("sbm", 4096, 32)
    ws = cell("ws", 4096, 32)
    ba = cell("ba", 4096, 32)
    cases = [
        ("SBM, aligned", "aligned20", sbm),
        ("SNAP, ind.", "individual", snap),
        ("SNAP, aligned", "aligned20", snap),
        ("Stanford3, ind.", "individual", stan),
        ("Stanford3, aligned", "aligned20", stan),
    ]
    comparison_cases = [
        (("Regular 128", "Individual"), "individual", reg),
        (("SBM", "Aligned 20"), "aligned20", sbm),
        (("SNAP", "Aligned 20"), "aligned20", snap),
        (("Stanford3", "Aligned 20"), "aligned20", stan),
    ]
    setup()
    objects = {}

    def plot(name, fig, sources, selection):
        name += ".pdf"
        size = save(fig, args.output / name)
        objects[name] = {"summaries": sources, "selection": selection, "minimum_label_pt_at_5_5in": size}
        print(f"{name}: smallest label {size:.2f} pt at 5.5 in")

    plot("degree_design", degree_plot(support, dec), ["support", "decomposition"],
         "Regular n=4096; d=8,32,128; individual, shuffled20, aligned20; linear OLS; kappa and RMS noise SD")
    plot("twin_responses", twin_plot(data["twins"], errors), ["twins", "errors"],
         "Regular n=4096, d=128, individual; independent noise; linear and tail DGPs; mechanism() for curves")
    plot("mapping_repair", mapping_plot(pairs, cases, rho=0.), ["paired"],
         "SBM and public graphs; independent noise; paired CV-selected and mechanism-matched OLS vs linear OLS")
    topologies = [("Regular 128", reg), ("Small world", ws), ("SBM", sbm),
                  ("Barabási–Albert", ba), ("SNAP", snap), ("Stanford3", stan)]
    plot("alignment", alignment_plot(pairs, topologies),
         ["paired"], "Cubic truth, linear OLS; aligned minus shuffled at fixed 20 or 80 clusters")
    plot("kernel_example", kernel_plot(data["example_kernel"]), ["example_kernel"],
         "Fixed example: graph ID 15 (regular n=4096, d=128), draw 0; linear OLS")
    for n in (1024, 16384):
        plot(f"degree_design_n{n}", degree_plot(support, dec, n), ["support", "decomposition"],
             f"Same selection as degree_design.pdf; regular n={n}")
    main_table(args.output / "estimator_accuracy.tex", errors, comparison_cases, "tail", 0.,
               ("dm", "linear", "cubic", "cv", "hajek_exact", "hajek_fraction"))
    objects["estimator_accuracy.tex"] = {"summaries": ["errors"], "selection":
        "Tail-change truth; independent noise; four named graph/design cells; RMSE and availability"}
    public_support(args.output / "public_support.tex", support, data["graphs"])
    objects["public_support.tex"] = {"summaries": ["support", "graphs"], "selection":
        "Both public topologies; each of five designs; support, edge cut and exact-HT noise diagnostic"}
    mapping_tradeoff(args.output / "mapping_tradeoff.tex", dec, pairs,
                     [("Regular 8, ind.", "individual", reg8), ("Regular 128, ind.", "individual", reg), *cases])
    objects["mapping_tradeoff.tex"] = {"summaries": ["decomposition", "paired"], "selection":
        "Two-step response: bias and noise decomposition before and after adding the true exposure form"}
    paired_diagnostics(args.output / "paired_diagnostics.tex", data["paired_support"], topologies)
    objects["paired_diagnostics.tex"] = {"summaries": ["paired_support"], "selection":
        "Aligned 20 minus shuffled 20 for mean kappa and mean conditional noise SD, fixed linear OLS"}
    scaling(args.output / "scaling.tex", errors, dec)
    objects["scaling.tex"] = {"summaries": ["errors", "decomposition"], "selection":
        "Linear OLS for regular d=128, individual, independent; linear and tail truth"}
    low_degree = (("Regular 8", "Individual"), "individual", reg8)
    benchmark_cases = [low_degree, comparison_cases[0], comparison_cases[1], comparison_cases[-1]]
    for mechanism in ("cubic", "threshold"):
        name = f"benchmark_{mechanism}.tex"
        methods = ("dm", "linear", "cubic", "cv", "hajek_exact", "hajek_fraction", "ht_exact", "ht_fraction",
                   "score1", "score3")
        selected_cases = benchmark_cases
        if mechanism == "threshold":
            methods = (*methods[:3], "spline_strong", *methods[3:], "oracle")
            selected_cases = [low_degree, comparison_cases[0],
                              (("Small world", "Aligned 20"), "aligned20", ws), comparison_cases[-1]]
        main_table(args.output / name, errors, selected_cases, mechanism, 0., methods)
        objects[name] = {"summaries": ["errors"], "selection":
            f"{mechanism.title()} truth, independent noise; additional non-regression benchmarks and availability"}
    prediction_tradeoff(args.output / "prediction_tradeoff.tex", data["prediction"], errors)
    objects["prediction_tradeoff.tex"] = {"summaries": ["prediction", "errors"], "selection":
        "Cubic truth; dense n=4096 regular graphs, individual assignment, independent noise; four CV candidates"}
    write_manifest(args.output / "manifest.json", [*paths.values(), Path(simulate.__file__)],
                   objects)


if __name__ == "__main__":
    main()
