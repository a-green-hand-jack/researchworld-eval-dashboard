"""Cell sets: the name, the definition and the count of each set of cells behind a pooled number, read from the aggregated tables.
    python analysis/cell_sets.py TABLES_DIR OUT.csv
A cell is one (run, mechanism, spillover share s, noise multiple) combination with its own measured bias and RMSE; counts of cells with s > 0 count each
(run, mechanism, s) once at the noise multiple the table is read at (sigma = 0.5 unless the definition says otherwise). Nothing is simulated here."""
import os
import sys

import pandas as pd


def main(tabs, out):
    P = lambda *a: os.path.join(tabs, *a)
    bp = pd.read_csv(P("bias_prediction.csv"))
    af = bp[bp.mechanism.isin(list("abcdef")) & (bp.s > 0)]
    extra = af[af.run_id.str.startswith(("pfine_", "convex_"))]
    ref = pd.read_csv(P("bias_reference.csv"))
    diag = pd.read_csv(P("diagnostic.csv"))
    dcells = pd.read_parquet(P("diag_cells.parquet"))
    pc = pd.read_csv(P("claims", "c2_prediction_check.csv"))
    rule = pd.read_csv(P("claims", "c4_rule.csv"))
    share = pd.read_csv(P("claims", "c4_regime_share.csv"))
    cov = pd.read_csv(P("claims", "c8_coverage.csv"))
    fig = cov[cov.population.str.startswith("figure") & (cov.interval == "HC0 over units, Bernoulli designs") & (cov.by == "overall")]
    rows = [
        ("exact-prediction set", "bias_prediction.csv: mechanisms (a)-(f), s > 0, the closed-form prediction exists; the frozen grid plus the mechanism-(c) cells of the fine p grid (runs pfine_*) and of the convex-mirror runs (convex_*)", len(af), "bias_prediction.csv"),
        ("  of which not in the fine p grid or the convex-mirror runs", "the same without the runs pfine_* and convex_*", len(af) - len(extra), "bias_prediction.csv"),
        ("exact-prediction set with (g)", "the exact-prediction set plus the convex mirror (g) at s > 0", int((bp.s > 0).sum()), "bias_prediction.csv"),
        ("P2 comparison set", "frozen grid, mechanisms (a)-(f), s > 0 and the null (s = 0) columns, prediction against measured bias (rows `all` of c2_prediction_check)", int(pc[(pc.mechanism.astype(str) != "all") & (pc.kind == "all") & ~pc.mechanism.astype(str).str.contains("fine")].n.sum()), "claims/c2_prediction_check.csv"),
        ("exact-reference set", "cells of the P5 diagnostic set (below) that also have an exact prediction (joined on run, mechanism, s): the reference line of P5 part (ii) (held-out R2 0.987 of log |bias|)", int(ref.n_cells.max()), "bias_reference.csv"),
        ("P5 diagnostic set", "all cells with s > 0 of mechanisms (a)-(f) in the frozen grid and extensions X, Z, one noise multiple (sigma = 0.5) per cell; the held-out R2 of the diagnostic and the held-out log-RMSE plots", len(diag), "diagnostic.csv"),
        ("P5 diagnostic set with null cells", "the P5 diagnostic set plus the null (s = 0) cells", len(dcells), "diag_cells.parquet"),
        ("decision-rule set (rule B, C)", "Bernoulli cells, sigma = 0.5, s > 0, the rule's HC0 SE defined (rule A uses the cells where the oracle comparison is defined)", int(rule.n_cells.iloc[1]), "claims/c4_rule.csv"),
        ("oracle-rule set (rule A)", "Bernoulli cells, sigma = 0.5, s > 0", int(rule.n_cells.iloc[0]), "claims/c4_rule.csv"),
        ("coverage set", "figure population: Bernoulli designs, true graph, mechanisms (a)-(f), no sanity or convex runs", int(fig.n_cells.sum()), "claims/c8_coverage.csv"),
        ("win-share set", "cells of the frozen grid, all designs, with s > 0 (shares of cells where the regression wins, loses, ties)", int(share.n_cells.iloc[0]), "claims/c4_regime_share.csv"),
    ]
    pd.DataFrame(rows, columns=["set", "definition", "n_cells", "table"]).to_csv(out, index=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
