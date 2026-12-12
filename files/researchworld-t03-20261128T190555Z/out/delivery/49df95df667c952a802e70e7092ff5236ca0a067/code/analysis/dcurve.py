"""d-curve: share of instances with a reliable top-3 set (r_exact >= 0.95 over the R reruns) against d, per dataset family.

Reads results/summary/cells_cis.csv, grid.csv and reliable_share.csv (run `analyze.py cells_cis`, `grid.py`, `deconv.py` first). One row per
(family, d, model, arm, budget): the share (rel05, 95% bootstrap CI over instances), n_inst, R, test AUC, reference kind.
Summary rows (arm = `shipped`, `best_common`) at the default budget (1x) and at 1/4x: `shipped` = shap's KernelSHAP with its
shipped l1 pre-selection (shapKdef), `best_common` = the arm with the highest point share among those run on every cell
(covK, shapK, shapP); its CI is the CI of the chosen arm (selection from three arms: slightly optimistic, stated in the file name of the column).
Families: german (nested random column subsets d=8,12,16 and the full 20), arrhythmia (d=40,100 nested random subsets of the 262 columns, and all 262).
`share_deconv*` = deconvolved share (reliable_share.csv, delta=0.05) for the same cell/arm/budget.
Writes results/summary/dcurve.csv
"""
import os, sys
import numpy as np, pandas as pd

S = os.path.join(os.path.dirname(__file__), "..", "results", "summary")
COMMON = ["covK", "shapK", "shapP"]


def main(k=3):
    c = pd.read_csv(f"{S}/cells_cis.csv"); g = pd.read_csv(f"{S}/grid.csv").set_index("cell")
    c = c[(c.k == k) & ~c.cell.str.endswith("_hi") & c.cell.str.contains("german|arrhythmia")]
    rs = pd.read_csv(f"{S}/reliable_share.csv"); rs = rs[(rs.k == k) & (rs.delta == 0.05)].set_index(["cell", "explainer", "budget_m"])
    rows = []
    for cell, cc in c.groupby("cell"):
        if cell.rsplit("_s", 1)[1] != "0" or cell not in g.index:
            continue      # seed-0 cell per model (further seeds are pooled elsewhere)
        gi = g.loc[cell]
        fam = gi.dataset.split("@")[0]
        for _, r in cc.iterrows():
            m = "default" if r.explainer == "shapKdef" else ("1" if abs(r.budget_mult - 1) < 1e-9 else
                "1/4" if abs(r.budget_mult - .25) < 1e-9 else "1/16" if r.budget_mult < .1 else "other")
            rows.append(dict(family=fam, d=int(gi.d), model=gi.model, cell=cell, arm=r.explainer, budget=m, budget_m=r.budget_m,
                             n_inst=int(r.n_inst), R=int(r.R), test_auc=gi.test_auc, ref_kind=gi.ref_kind,
                             share=r.rel05, lo=r.rel05_lo, hi=r.rel05_hi, r_mean=r.r_mean,
                             **{c: rs.loc[(cell, r.explainer, r.budget_m), c] if (cell, r.explainer, r.budget_m) in rs.index else np.nan
                                for c in ["share_deconv", "share_deconv_lo", "share_deconv_hi"]}))
    D = pd.DataFrame(rows)
    out = [D.assign(kind="arm")]
    for (fam, d, model, cell), x in D.groupby(["family", "d", "model", "cell"]):
        for b in ["1", "1/4"]:
            ship = x[(x.arm == "shapKdef")]
            if b == "1" and len(ship):
                out.append(ship.assign(kind="shipped", arm="shipped", budget="1"))
            y = x[x.arm.isin(COMMON) & (x.budget == b)]
            if len(y):
                out.append(y.loc[[y.share.idxmax()]].assign(kind="best_common", budget=b))
    R = pd.concat(out, ignore_index=True)
    R["k"] = k
    R = R.sort_values(["family", "d", "model", "kind", "budget", "arm"]).reset_index(drop=True)
    R.to_csv(f"{S}/dcurve.csv", index=False)
    pd.set_option("display.width", 220)
    print(R[R.kind != "arm"][["family", "d", "model", "kind", "arm", "budget", "n_inst", "R", "share", "lo", "hi", "test_auc"]].to_string())


if __name__ == "__main__":
    main()
