"""Run one suite for one graph; each cell is seeded from its labels (crc32), so any cell reruns on its own.

Usage: python3 scripts/run_grid.py GRAPH GRAPHS_DIR OUT_DIR [--suite NAME] [--reps 500] [--boot-reps 200]
                                    [--boot-B 200] [--cluster-set SET]
  main    mechanisms x p in {0.1,...,0.9} at gamma = 1, plus gamma = 0 at p = 0.5 (no-interference control)
  robust  interference size (gamma 0.5 and 2; equilibrium feedback 0.25 and 0.75), cluster-randomized
          assignment, noise sd 3 and no noise (sigma 0: pure design variance), all at p = 0.5
  size    mechanisms at p = 0.5, gamma = 1; run on the sample-size graphs (sbm_sparse_n500, sbm_sparse_n8000)
  projection  the main cells with noise-free outcomes (sigma 0), no bootstrap: the design mean of each estimator,
          for the exact projection bias (run with --reps 1000)
  variance    the main cells, and their sigma 0 versions at gamma 1; no REG-ML; network HAC and model-based bootstrap
          added (pre-registration rev. 6)
  degree      mechanisms x p at gamma 1, sigma 1 and sigma 0; no REG-ML; variance estimators added; run on the
          degree-sweep graphs (make_degree_graphs.py)
  scale       the six mechanisms at p = 0.5, gamma 1, sigma 1, cluster-randomised; run once per cluster set
          (--cluster-set s5, s20, s50, s200, s500; labels from make_scale_clusters.py); no REG-ML
  projection_cluster  the cluster-randomised design at gamma 1, sigma 0, every p: the noise-free design mean for the
          cluster designs (the projection bias of the scale sweep); run per cluster set; no REG-ML
  projection_ml       REG-ML added to the noise-free design mean (sigma 0, gamma 1, p = 0.5) for H3, Bernoulli and
          cluster-randomised; run with --reps 1000
  richer      the richer model-based bootstrap (i') on the degree cells at sigma 0, p = 0.5, gamma 1, first 200
          replications; two_hop also with the two-step exposure (pre-registration rev. 7); run on the degree graphs
  h6b        the degree cells at sigma 1 (H6 cells): REG-A refit on the exposures of range 1, 1+2, 1+2+3 walk lengths
          (pre-registration rev. 8); run on the degree graphs; no bootstrap
  h6c        the H6b cells with the paired SE of the range-3 minus range-1 difference (pre-registration rev. 9); run on
          the degree graphs; no bootstrap
  h9         the H6b cells: per-replication inputs of the honest interval under a curvature bound (pre-registration
          rev. 10): corner weights, conditional bias, worst-case bias over |f''| <= 1; run on the degree graphs
  icv        the richer-bootstrap cells (sigma 0, p = 1/2, gamma 1) with the generating class chosen by
          cross-validation (i-CV, pre-registration rev. 8); first 200 replications, B = 200; run on the degree graphs
  curve      the saturation-strength sweep (pre-registration rev. 13): sat_k<kappa> at p = 1/2, gamma 1, sigma 0 and 1,
          with the H9 inputs per replication (study.run_cell_h9); run on the degree graphs
"""

import argparse
import shutil
import sys
import time
import zlib
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from gate_sim import dgp, study  # noqa: E402

P_LEVELS = (0.1, 0.3, 0.5, 0.7, 0.9)


def main_cells():
    for mech in dgp.MECHANISMS:
        for p in P_LEVELS:
            yield dict(mech=mech, p=p, gamma=1.0)
        # No-interference control: gamma = 0 at p = 0.5 only (REG-A should then be unbiased for tau).
        yield dict(mech=mech, p=0.5, gamma=0.0)


def robust_cells():
    for mech in dgp.MECHANISMS:
        gammas = (0.5, 1.5) if mech == "equilibrium" else (0.5, 2.0)
        for gamma in gammas:
            yield dict(mech=mech, p=0.5, gamma=gamma)
        yield dict(mech=mech, p=0.5, gamma=1.0, design="cluster")
        yield dict(mech=mech, p=0.5, gamma=1.0, sigma=3.0)
        yield dict(mech=mech, p=0.5, gamma=1.0, sigma=0.0)


def size_cells():
    for mech in dgp.MECHANISMS:
        yield dict(mech=mech, p=0.5, gamma=1.0)


def projection_cells():
    """The main cells with noise-free outcomes: the mean of each estimator over the design (its projection bias)."""
    for cell in main_cells():
        yield dict(cell, sigma=0.0)


def variance_cells():
    """The main cells, and the noise-free version of each gamma = 1 cell (sigma 0: pure design variance)."""
    yield from main_cells()
    for mech in dgp.MECHANISMS:
        for p in P_LEVELS:
            yield dict(mech=mech, p=p, gamma=1.0, sigma=0.0)


def degree_cells():
    for mech in dgp.MECHANISMS:
        for p in P_LEVELS:
            yield dict(mech=mech, p=p, gamma=1.0, sigma=1.0)
            yield dict(mech=mech, p=p, gamma=1.0, sigma=0.0)


def scale_cells():
    for mech in dgp.MECHANISMS:
        yield dict(mech=mech, p=0.5, gamma=1.0, design="cluster")


def projection_cluster_cells():
    for mech in dgp.MECHANISMS:
        for p in P_LEVELS:
            yield dict(mech=mech, p=p, gamma=1.0, design="cluster", sigma=0.0)


def projection_ml_cells():
    for mech in dgp.MECHANISMS:
        for design in ("bernoulli", "cluster"):
            yield dict(mech=mech, p=0.5, gamma=1.0, design=design, sigma=0.0)


def richer_cells():
    """Degree-cell settings of the richer bootstrap: sigma 0, p = 1/2; two_hop also with the two-step exposure."""
    for mech in dgp.MECHANISMS:
        yield dict(mech=mech, p=0.5, gamma=1.0, sigma=0.0)
        if mech == "two_hop":
            yield dict(mech=mech, p=0.5, gamma=1.0, sigma=0.0, second_order=True)


def h6b_cells():
    """The H6 cells (degree settings, sigma 1, gamma 1, every p) for the interference-range spread (rev. 8)."""
    for mech in dgp.MECHANISMS:
        for p in P_LEVELS:
            yield dict(mech=mech, p=p, gamma=1.0, sigma=1.0)


def h6c_cells():
    """The H6b cells, with the paired SE of the range-3 minus range-1 difference (rev. 9)."""
    yield from h6b_cells()


def h9_cells():
    """The H6b cells, for the honest interval under a curvature bound (rev. 10)."""
    yield from h6b_cells()


def icv_cells():
    """Richer-bootstrap settings (sigma 0, p = 1/2, gamma 1), with the class chosen by cross-validation (rev. 8)."""
    for mech in dgp.MECHANISMS:
        yield dict(mech=mech, p=0.5, gamma=1.0, sigma=0.0)


CURVE_KAPPAS = (0.0, 0.1, 0.25, 0.5, 1.0, 2.0, 3.0, 4.0, 6.0, 8.0, 16.0, 24.0, 32.0)


def curve_cells():
    """Saturation-strength sweep at p = 1/2, gamma 1, sigma 1 and 0 (pre-registration rev. 13)."""
    for kappa in CURVE_KAPPAS:
        for sigma in (1.0, 0.0):
            yield dict(mech=f"sat_k{kappa:g}", p=0.5, gamma=1.0, sigma=sigma)


SUITES = {"main": main_cells, "robust": robust_cells, "size": size_cells, "projection": projection_cells,
          "variance": variance_cells, "degree": degree_cells, "scale": scale_cells,
          "projection_cluster": projection_cluster_cells, "projection_ml": projection_ml_cells,
          "richer": richer_cells, "h6b": h6b_cells, "h6c": h6c_cells,
          "h9": h9_cells, "icv": icv_cells, "curve": curve_cells}
# Suites that add the variance estimators (network HAC and model-based bootstrap), those without REG-ML, and those
# without the block bootstrap (its values for the main and robust cells come from the same seeds, see the pre-registration).
VARIANCE_SUITES = ("variance", "degree", "scale")
NO_GBM_SUITES = ("projection", "variance", "degree", "scale", "projection_cluster")
NO_BLOCK_BOOT_SUITES = ("variance", "degree")


def cell_label(graph, mech, p, gamma, design, sigma, cluster_set="base"):
    label = f"{graph}|{mech}|{p}|{gamma}|{design}|{sigma}"
    return label if cluster_set == "base" else f"{label}|{cluster_set}"


def cell_seed(label):
    return zlib.crc32(label.encode())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("graph")
    ap.add_argument("graphs_dir")
    ap.add_argument("out_dir")
    ap.add_argument("--suite", choices=sorted(SUITES), default="main")
    ap.add_argument("--reps", type=int, default=500)
    ap.add_argument("--boot-reps", type=int, default=200)
    ap.add_argument("--boot-B", type=int, default=200)
    ap.add_argument("--cluster-set", default="base",
                    help="cluster labels: base (<graph>_clusters.npy) or a set from make_scale_clusters.py (s50, ...)")
    args = ap.parse_args()

    clusters_file = "clusters" if args.cluster_set == "base" else f"clusters_{args.cluster_set}"
    net, clusters = study.load_network(args.graphs_dir, args.graph, clusters_file)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    if args.suite in ("h6b", "h6c", "h9", "icv", "curve"):
        frames = []
        for cell in SUITES[args.suite]():
            label = cell_label(args.graph, cell["mech"], cell["p"], cell["gamma"], "bernoulli", cell["sigma"])
            if args.suite == "h6b":
                df = study.run_cell_h6b(net, args.graph, cell["mech"], cell["p"], cell["gamma"], args.reps,
                                        cell_seed(label), sigma=cell["sigma"])
            elif args.suite == "h6c":
                df = study.run_cell_h6c(net, args.graph, cell["mech"], cell["p"], cell["gamma"], args.reps,
                                        cell_seed(label), sigma=cell["sigma"])
            elif args.suite == "curve":
                df = study.run_cell_curve(net, args.graph, cell["mech"], cell["p"], cell["gamma"], args.reps,
                                          cell_seed(label), sigma=cell["sigma"])
            elif args.suite == "h9":
                df = study.run_cell_h9(net, args.graph, cell["mech"], cell["p"], cell["gamma"], args.reps,
                                       cell_seed(label), sigma=cell["sigma"])
            else:
                df = study.run_cell_icv(net, args.graph, cell["mech"], cell["p"], cell["gamma"], args.reps,
                                        cell_seed(label), boot_B=args.boot_B, sigma=cell["sigma"])
            frames.append(df)
            print(f"{args.graph} {label} done", flush=True)
        pd.concat(frames, ignore_index=True).to_csv(out / f"{args.suite}_{args.graph}.csv.gz", index=False,
                                                    compression="gzip", float_format="%.6g")
        print("done", args.graph, args.suite, flush=True)
        return
    if args.suite == "richer":
        frames = []
        for cell in richer_cells():
            label = cell_label(args.graph, cell["mech"], cell["p"], cell["gamma"], "bernoulli", cell["sigma"])
            frames.append(study.run_cell_richer(net, args.graph, cell["mech"], cell["p"], cell["gamma"], args.reps,
                                                cell_seed(label), boot_B=args.boot_B, sigma=cell["sigma"],
                                                second_order=cell.get("second_order", False)))
            print(f"{args.graph} {label} {'Q2' if cell.get('second_order') else 'Q'} done", flush=True)
        pd.concat(frames, ignore_index=True).to_csv(out / f"richer_{args.graph}.csv.gz", index=False,
                                                    compression="gzip", float_format="%.6g")
        print("done", args.graph, args.suite, flush=True)
        return
    if args.suite == "main":
        name = f"{args.graph}"
    elif args.suite == "scale" or (args.suite == "projection_cluster" and args.cluster_set != "base"):
        name = f"{args.suite}_{args.graph}_{args.cluster_set}"
    else:
        name = f"{args.suite}_{args.graph}"
    # Each finished cell is kept on disk: a job the world ends at its time limit resumes from them when rerun.
    ckpt = out / "checkpoint" / name
    ckpt.mkdir(parents=True, exist_ok=True)
    frames = []
    for cell in SUITES[args.suite]():
        t = time.time()
        design = cell.get("design", "bernoulli")
        sigma = cell.get("sigma", study.SIGMA)
        label = cell_label(args.graph, cell["mech"], cell["p"], cell["gamma"], design, sigma,
                           args.cluster_set if design == "cluster" else "base")
        part = ckpt / f"{label.replace('|', '_')}.pkl"
        if part.exists():
            frames.append(pd.read_pickle(part))
            print(f"{args.graph} {label} resumed", flush=True)
            continue
        seed = cell_seed(label)
        # Noise-free runs skip the bootstrap and the tree model: they only need the mean over the design.
        noiseless = args.suite.startswith("projection")
        df = study.run_cell(net, clusters, args.graph, cell["mech"], cell["p"], cell["gamma"], args.reps, seed,
                            boot_reps=0 if noiseless or args.suite in NO_BLOCK_BOOT_SUITES else args.boot_reps,
                            boot_B=args.boot_B, gbm=args.suite not in NO_GBM_SUITES, design=design, sigma=sigma,
                            cluster_set=args.cluster_set if design == "cluster" else "base",
                            variance=args.suite in VARIANCE_SUITES,
                            mb_reps=args.boot_reps if args.suite in VARIANCE_SUITES else 0)
        df.to_pickle(part)
        frames.append(df)
        print(f"{args.graph} {label} {time.time() - t:.1f}s", flush=True)
    pd.concat(frames, ignore_index=True).to_csv(out / f"{name}.csv.gz", index=False, compression="gzip",
                                                float_format="%.6g")
    shutil.rmtree(ckpt)
    print("done", args.graph, args.suite, args.cluster_set, flush=True)


if __name__ == "__main__":
    main()
