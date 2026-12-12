"""Shared matplotlib style: final-size figures, fixed method colours, vector output."""
import matplotlib as mpl

COL_W, TEXT_W = 3.25, 6.75  # inches, ICML 2027 (venue-repo): \columnwidth and figure*
MIN_PT = 8                  # ICML floor is 7 pt (\scriptsize); figures target 8 pt so none falls below 7

# one colour + marker per method, identical in every figure (Okabe-Ito, colour-blind safe)
METHODS = {
    "classical":     ("#666666", "x", ":"),
    "ppi":           ("#E69F00", "s", "--"),
    "ppi++":         ("#D55E00", "o", "-"),
    "calppi":        ("#0072B2", "D", "-"),
    "floor":         ("#000000", None, "-."),
    "strat_ppi":     ("#009E73", "^", "--"),
    "crossppi_1d":   ("#CC79A7", "v", "--"),
    "A_star":        ("#56B4E9", "P", "-"),
}
LABELS = {"classical": "classical", "ppi": "PPI", "ppi++": "PPI++", "calppi": "CalPPI", "floor": "floor",
          "strat_ppi": "strat. PPI", "crossppi_1d": "cross-PPI (1-D h)", "A_star": "A* (rich linear control)"}

def apply():
    mpl.rcParams.update({
        "font.size": MIN_PT, "axes.labelsize": MIN_PT, "axes.titlesize": MIN_PT,
        "xtick.labelsize": MIN_PT, "ytick.labelsize": MIN_PT, "legend.fontsize": MIN_PT,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.bbox": "tight",
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.alpha": 0.25, "lines.linewidth": 1.2, "lines.markersize": 4,
    })

PRIMARY_RULE = "inversion_rearranged_nullvar"  # quantile interval rule of the primary comparison (results/README.md)
PLAIN_RULE = "inversion"                       # packaged-equivalent PPI reference
CONT_SETS = ["gene_expression", "census_income", "acs_income", "california_housing"]
SET_LABEL = {"gene_expression": "gene expression", "census_income": "census income",
             "acs_income": "ACS income (CA)", "california_housing": "California housing"}
