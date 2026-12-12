"""H4 check (pre-registration rev. 11): REG-A on an observed graph with a fraction q of wrong edges. Read-only on the runs.

Usage: python3 scripts/h4_check.py H4_DIR H6B_DIR [CSV_PATH]

H4_DIR holds h4_GRAPH.csv.gz (run_h4.py); H6B_DIR the H6b rows of the same four graphs; with CSV_PATH the long
table of (2) is also written there (one row per graph, mechanism, range and q). Printed: (1) the q = 0 check
against H6b's est_r1 and est_r2 on every replication; (2) bias and RMSE by graph, range and mechanism at each q, with the
Monte Carlo error of the RMSE; (3) the graceful-degradation criterion RMSE(q = 0.1) <= 1.1 RMSE(q = 0) by graph,
mechanism and range; (4) the two-hop prior at range 1 (supported if the criterion fails on every graph).
"""

import sys

import numpy as np
import pandas as pd

GRAPHS = ("er_d10_n2000", "rr_d10_n2000", "er_d40_n2000", "rr_d40_n2000")
MECHS = ("linear", "saturating", "sigmoid", "interaction", "two_hop", "equilibrium")
KEY = ["graph", "mech", "p", "gamma", "sigma", "rep"]
RANGES = {1: "1", 2: "1+2"}
GRACEFUL = 1.1
Q_GRACE = 0.1
TOL = 1e-5  # the H6b rows are stored with six significant digits


def summary(df):
    """Per (graph, mech, q, range): bias and RMSE of the estimate, each with its Monte Carlo error."""
    rows = []
    for steps, label in RANGES.items():
        err = df[f"est_r{steps}"] - df["truth"]
        d = pd.DataFrame({"graph": df.graph, "mech": df.mech, "q": df.q, "kept": df.kept, "err": err, "sq": err ** 2})
        for keys, g in d.groupby(["graph", "mech", "q"]):
            n = len(g)
            rmse = float(np.sqrt(g.sq.mean()))
            rows.append({"graph": keys[0], "mech": keys[1], "q": keys[2], "range": label, "kept": g.kept.iloc[0],
                         "reps": n, "bias": g.err.mean(), "bias_mcse": g.err.std(ddof=1) / np.sqrt(n),
                         "rmse": rmse, "rmse_mcse": g.sq.std(ddof=1) / (2 * rmse * np.sqrt(n))})
    return pd.DataFrame(rows)


def main(h4_dir, h6b_dir, csv_path=None):
    h = pd.concat([pd.read_csv(f"{h4_dir}/h4_{g}.csv.gz") for g in GRAPHS], ignore_index=True)
    b = pd.concat([pd.read_csv(f"{h6b_dir}/h6b_{g}.csv.gz") for g in GRAPHS], ignore_index=True)

    base = h[h.q == 0].merge(b[KEY + ["est_r1", "est_r2"]], on=KEY, suffixes=("", "_h6b"), validate="one_to_one")
    d1 = (base.est_r1 - base.est_r1_h6b).abs().max()
    d2 = (base.est_r2 - base.est_r2_h6b).abs().max()
    print("(1) q = 0 against H6b (the true graph is the observed graph)")
    print(f"    replications matched: {len(base)} of {len(h[h.q == 0])}; max |est_r1 - H6b| {d1:.1e}; "
          f"max |est_r2 - H6b| {d2:.1e}; check {'PASS' if max(d1, d2) < TOL else 'FAIL'}")

    s = summary(h)
    if csv_path:
        s.to_csv(csv_path, index=False, float_format="%.6g")
    print(f"\n(2) bias and RMSE of REG-A, {int(s.reps.iloc[0])} replications per cell; kept = share of true edges in the observed graph")
    for graph in GRAPHS:
        g = s[s.graph == graph]
        print(f"\n{graph} (kept at q = 0.05, 0.1, 0.2, 0.4: "
              + ", ".join(f"{v:.3f}" for v in g[(g.mech == MECHS[0]) & (g.range == "1")].kept.iloc[1:]) + ")")
        for stat in ("bias", "rmse"):
            print(stat)
            print(f"{'range':<7}{'mech':<13}" + "".join(f"{'q=' + str(q):>16}" for q in sorted(g.q.unique())))
            for label in RANGES.values():
                for mech in MECHS:
                    c = g[(g.range == label) & (g.mech == mech)].sort_values("q")
                    cells = "".join(f"{getattr(r, stat):>9.3f}±{getattr(r, stat + '_mcse'):.3f}" for r in c.itertuples())
                    print(f"{label:<7}{mech:<13}{cells}")
            print()

    print(f"\n(3) graceful degradation: RMSE(q = {Q_GRACE}) <= {GRACEFUL} RMSE(q = 0), by range and mechanism (holds of 4 graphs)")
    ratios = []
    for (graph, mech, label), g in s.groupby(["graph", "mech", "range"]):
        r0 = g[g.q == 0].rmse.iloc[0]
        rq = g[g.q == Q_GRACE].rmse.iloc[0]
        ratios.append({"graph": graph, "mech": mech, "range": label, "ratio": rq / r0, "holds": rq / r0 <= GRACEFUL})
    ratios = pd.DataFrame(ratios)
    print(f"{'range':<7}{'mech':<13}{'holds':>7}{'ratio min':>11}{'ratio max':>11}")
    for label in RANGES.values():
        for mech in MECHS:
            c = ratios[(ratios.range == label) & (ratios.mech == mech)]
            print(f"{label:<7}{mech:<13}{int(c.holds.sum()):>5}/4{c.ratio.min():>11.3f}{c.ratio.max():>11.3f}")

    print("\n(4) two-hop prior at range 1 (supported if the criterion fails on every graph)")
    tw = ratios[(ratios.mech == "two_hop") & (ratios.range == "1")]
    for r in tw.itertuples():
        print(f"    {r.graph}: ratio {r.ratio:.3f}, {'holds' if r.holds else 'fails'}")
    fails = int((~tw.holds).sum())
    print(f"    fails on {fails} of {len(tw)} graphs: prior {'supported' if fails == len(tw) else 'not supported'}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
