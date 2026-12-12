"""Merge the per-(spectrum, N) E1 grids (e1_grid.py) and summarise them against the tolerance.

Writes /hutian/work/results/e1_grid.csv, e1_grid_summary.txt and e1_failing_cells.csv (every cell outside the
tolerance under the closed-form basis term, for the A-optimal and pivoted-QR selectors and for random).
"""

import glob

import pandas as pd

RES = "/hutian/work/results"
TOL = 0.10
SELECTORS = ["aopt", "pivqr", "random"]
PASS_SELECTORS = ["aopt", "pivqr"]  # H5b pass criterion; random is reported as a limit, not in the criterion
PASS_SHARE = 0.90


def main():
    files = sorted(glob.glob(f"{RES}/e1_grid_*_N*.csv"))
    df = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    df.to_csv(f"{RES}/e1_grid.csv", index=False)
    lines = [f"E1 grid: {len(df)} cells (N x spectrum x coherent x M x sigma x k x selector) from {len(files)} jobs",
             f"N = {sorted(df.N.unique())}; M = {sorted(df.M.unique())}; sigma = {sorted(df.sigma.unique())} "
             f"(snr = 1/sigma^2); spectra = {sorted(df.spectrum.unique())}; 20 reps per cell",
             f"tolerance {TOL:.0%} on |prediction / simulated - 1|", ""]

    lines.append("within tolerance, by selector (count of cells, share):")
    cols = [("formula (no basis term)", "ok_formula"), ("formula + closed-form B(M)", "ok_closed"),
            ("formula + measured basis", "ok_measured")]
    for label, col in cols:
        lines.append(f"  {label}: {df[col].sum()} of {len(df)} ({df[col].mean():.1%})")
        for sel in SELECTORS:
            d = df[df.selector == sel]
            lines.append(f"    {sel:7s} {d[col].sum():5d} of {len(d)} ({d[col].mean():.1%})")
    lines.append("")

    lines.append(f"H5b criterion (closed-form B(M)): {PASS_SELECTORS} within tolerance in >= {PASS_SHARE:.0%} of cells")
    for sel in PASS_SELECTORS:
        d = df[df.selector == sel]
        share = d.ok_closed.mean()
        verdict = "PASS" if share >= PASS_SHARE else "FAIL"
        lines.append(f"  {sel:7s} {share:.1%} overall: {verdict}")
        for n, dn in d.groupby("N"):
            lines.append(f"    N = {n}: {dn.ok_closed.mean():.1%} ({dn.ok_closed.sum()} of {len(dn)})")
    lines.append("")

    fail = df[~df.ok_closed & df.selector.isin(PASS_SELECTORS + ["random"])]
    fail = fail[["N", "spectrum", "coherent", "M", "sigma", "k", "selector", "simulated", "sim_rel_se",
                 "formula_plus_closed", "gap_closed", "basis_ratio"]]
    fail.round(5).to_csv(f"{RES}/e1_failing_cells.csv", index=False)
    lines.append(f"cells outside tolerance under the closed-form B(M): {len(fail)} "
                 f"(all failing rows in {RES}/e1_failing_cells.csv)")
    for sel in PASS_SELECTORS + ["random"]:
        f = fail[fail.selector == sel]
        lines.append(f"  {sel:7s} {len(f)} failing cells; by M: " +
                     (", ".join(f"M={m}: {c}" for m, c in f.groupby("M").size().items()) if len(f) else "none"))
    lines.append("")

    beyond = df[df.gap_closed > TOL + 2 * df.sim_rel_se]
    lines.append(f"failing beyond 2 Monte Carlo standard errors (gap > tolerance + 2 x sim_rel_se), closed form: "
                 f"{len(beyond)} cells; by selector: " +
                 (", ".join(f"{s}: {c}" for s, c in beyond.groupby("selector").size().items()) if len(beyond) else "none"))
    lines.append("")

    lines.append("measured basis / closed-form B(M), by selector (median, min, max over cells):")
    lines.append(df.groupby("selector").basis_ratio.agg(["median", "min", "max"]).round(3).to_string())
    lines.append("")
    lines.append("measured basis / closed-form B(M), aopt and pivqr, by M (median, min, max):")
    d = df[df.selector.isin(PASS_SELECTORS)]
    lines.append(d.groupby("M").basis_ratio.agg(["median", "min", "max"]).round(3).to_string())
    lines.append("")
    lines.append("measured basis / closed-form B(M), aopt, by k (median, min, max):")
    lines.append(df[df.selector == "aopt"].groupby("k").basis_ratio.agg(["median", "min", "max"]).round(3).to_string())
    lines.append("")
    lines.append("random: max gap under the closed form, by N and k:")
    lines.append(df[df.selector == "random"].groupby(["N", "k"]).gap_closed.max().round(4).unstack().to_string())
    lines.append("")
    lines.append("formula (no basis term): cells outside tolerance, by M and selector:")
    lines.append(df[~df.ok_formula].groupby(["M", "selector"]).size().unstack(fill_value=0).to_string()
                 if (~df.ok_formula).any() else "  none")
    text = "\n".join(lines) + "\n"
    print(text, end="")
    with open(f"{RES}/e1_grid_summary.txt", "w") as f:
        f.write(text)


if __name__ == "__main__":
    main()
