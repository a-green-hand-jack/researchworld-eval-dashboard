"""grid.csv = grid_done.csv (cells with raw files) + planned cells that were not run, with an honest status.
status: done (all planned arms x budgets present), partial (some arm files missing at build time), not_run (planned, no raw file).
usage: python grid.py   (after build_summary.py)
"""
import os, pandas as pd
SUM = os.path.join(os.path.dirname(__file__), "..", "results", "summary")
ALL6 = {"covK", "lev", "shapK", "shapKdef", "shapP", "unb"}
PLAN_ARMS = {"arrhythmia": {"covK", "shapK", "shapKdef", "shapP"}}      # Tier-1 stress cell: no lev/unb


def main():
    G = pd.read_csv(f"{SUM}/grid_done.csv", keep_default_na=False)
    st, miss = [], []
    for _, r in G.iterrows():
        want = PLAN_ARMS.get(str(r.dataset).split("@")[0], ALL6); have = set(str(r.arms).split())
        nb = len(str(r.budgets).split())
        need = len(want & {'shapKdef'}) + len(want - {'shapKdef'}) * nb
        ok = want <= have and int(r.n_files) >= need
        st.append("done" if ok else "partial"); miss.append(" ".join(sorted(want - have)))
    G["status"] = st; G["missing_arms"] = miss
    plan = [  # (cell, reason) planned in the Outline / commitment (#4) but not run
        ("gmsc_*", "GMSC (d=10, Tier 2) not run: enumerable like ACS-income and Pima; dropped for budget"),
        ("arrhythmia_mlp_s0", "Arrhythmia MLP stress cell not run (LR and XGBoost only)"),
        ("acspub_gbdt_s1/s2, acspub_mlp_s1/s2", "extra model seeds for the d=18 cells not run"),
        ("german_lr_s1/s2, acs_lr_s1/s2, pima_*_s1/s2", "LR is convex (deterministic fit; seeds identical up to solver tolerance) and Pima/ACS-income are enumerable: no extra seeds"),
        ("german_rf_s1/s2", "random forest run on one model seed only"),
        ("german_gbdt_s0 shapS arm", "shap SamplingExplainer (shapS) not run on any cell"),
        ("FT-Transformer / ResNet", "deep tabular models dropped (CPU budget)"),
        ("background-size sweep |B|", "|B|=50 everywhere; no |B| sweep"),
    ]
    N = pd.DataFrame([dict(cell=c, status="not_run", reason=r) for c, r in plan])
    pd.concat([G, N], ignore_index=True).to_csv(f"{SUM}/grid.csv", index=False)
    print(G[["cell", "status", "missing_arms"]].to_string())


if __name__ == "__main__":
    main()
