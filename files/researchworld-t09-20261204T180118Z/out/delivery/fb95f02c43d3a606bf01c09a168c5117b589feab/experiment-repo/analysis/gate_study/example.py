"""Deterministic allocation example for the linear-regression endpoint kernel."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from .graphs import rng, suite
from .models import curvature_knots, kernel, model_matrices, weights
from .simulate import graph_setup


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data-dir", default="data")
    p.add_argument("--output", required=True, type=Path)
    o = p.parse_args()
    spec, rep = suite()[15], 0  # regular n=4096, d=128, first graph and draw
    P, b, *_mid, designs, _meta = graph_setup(spec, o.data_dir)
    rows = []
    for name, design in designs.items():
        bits = rng(2, spec.id, rep).integers(0, 2, size=len(b)).astype(float)[:design.k]
        z, _, s = design.exposure(bits)
        X, c, core = model_matrices(z, s, np.clip(P @ s, 0., 1.), b)["linear"]
        w = weights(X, c, core)
        knots, idx = curvature_knots(s)
        counts = np.bincount(idx, minlength=len(knots))
        kv = kernel((knots,idx),w)
        for dose,n,k in zip(knots,counts,kv):
            rows.append({"graph_id":spec.id,"rep":rep,"design":name,"s":dose,"count":n,"kernel":k})
    o.output.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(o.output, sep="\t", index=False, float_format="%.12g")


if __name__ == "__main__":
    main()
