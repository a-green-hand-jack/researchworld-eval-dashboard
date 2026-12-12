"""Export tidy per-case files from results/raw: results/runs.parquet, results/reference.parquet, results/datasets.csv, results/cost.csv.
One row of runs.parquet = one run (cell, instance, run)."""
import sys, os, glob, json, pickle, zlib
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np, pandas as pd, pyarrow as pa, pyarrow.parquet as pq
ART = os.environ.get("EXP_ART", "/hutian/artifacts")
def sid(*a): return int(np.random.SeedSequence([zlib.crc32(str(x).encode()) for x in a]).generate_state(1)[0] % 2**31)

def main():
    runs, refs, ds_rows = [], [], []
    for c in sorted(glob.glob("results/raw/*_*")):
        name, model = os.path.basename(c).rsplit("_", 1)
        A = pickle.load(open(f"{ART}/{name}.pkl", "rb")); cols = A["cols"]
        T = None
        if model == "gbt" and os.path.exists(f"results/treeshap/{name}_gbt.npz"):
            t = np.load(f"results/treeshap/{name}_gbt.npz"); T = {int(i): t["phi"][j] for j, i in enumerate(t["test_idx"])}
        d = len(cols)
        for f in sorted(glob.glob(c + "/inst*.npz")):
            k = int(os.path.basename(f)[4:7]); r = dict(np.load(f)); bud = r["budgets"]; ti = int(r["test_idx"]); stratum = str(r["stratum"])
            refs.append(dict(dataset=name, model=model, d=d, instance_id=ti, stratum=stratum, p=float(r["p"]), base_value=float(r["v0"]),
                             exact=r["ref_exact"].tolist() if not np.isnan(r["ref_exact"]).any() else None,
                             e1_ref65536_run0=r["ref_e1_0"].tolist(), e1_ref65536_run1=r["ref_e1_1"].tolist(),
                             treeshap_prob_interventional=T[ti].tolist() if T is not None and ti in T else None,
                             ref_floor_relL2=float(np.linalg.norm(r["ref_e1_0"] - r["ref_e1_1"]) / np.linalg.norm(0.5 * (r["ref_e1_0"] + r["ref_e1_1"])))))
            for est in ("E1", "E2"):
                for bi in range(len(bud)):
                    P, S, U, T_ = r[f"{est}_b{bi}_phi"], r[f"{est}_b{bi}_se"], r[f"{est}_b{bi}_used"], r[f"{est}_b{bi}_t"]
                    for j in range(len(P)):
                        runs.append(dict(dataset=name, model=model, d=d, estimator=est, l1_reg="False", output="prob", budget_coalitions=int(bud[bi]),
                                         n_sampled_coalitions=float(U[j]), budget_evals=float(U[j]) * 100, wallclock_s=float(T_[j]), instance_id=ti, instance_k=k, stratum=stratum,
                                         run=j, seed=sid(name, model, k, est, bi, j), fx=float(r["p"]), base_value=float(r["v0"]), phi=P[j].tolist(), se=S[j].tolist()))
            if "E1d_phi" in r:
                for j in range(len(r["E1d_phi"])):
                    runs.append(dict(dataset=name, model=model, d=d, estimator="E1", l1_reg="num_features(10)", output="prob", budget_coalitions=int(r["default"]),
                                     n_sampled_coalitions=float(r["E1d_used"][j]), budget_evals=float(r["E1d_used"][j]) * 100, wallclock_s=np.nan, instance_id=ti, instance_k=k, stratum=stratum,
                                     run=j, seed=sid(name, model, k, "E1d", j), fx=float(r["p"]), base_value=float(r["v0"]), phi=r["E1d_phi"][j].tolist(), se=[np.nan] * d))
        ds_rows.append(dict(dataset=name, model=model, attribute_names=";".join(cols)))
    pq.write_table(pa.Table.from_pandas(pd.DataFrame(runs)), "results/runs.parquet", compression="zstd")
    pq.write_table(pa.Table.from_pandas(pd.DataFrame(refs)), "results/reference.parquet", compression="zstd")
    rows = []
    for fn in sorted(glob.glob(f"{ART}/*.info.json")):
        nm = os.path.basename(fn)[:-10]; i = json.load(open(fn))
        rows.append(dict(dataset=nm, n_rows=i["n_rows"], d=i["d"], n_train=i["n_train"], n_test=i["n_test"], pos_rate=i["pos_rate"], auc_lr=i["auc_lr"], auc_gbt=i["auc_gbt"], auc_mlp=i["auc_mlp"],
                         regime_at_default="enumerated (deterministic)" if i["d"] <= 11 else "sampled (2d+2048 coalitions)"))
    pd.DataFrame(rows).to_csv("results/datasets.csv", index=False)
    pd.DataFrame(sum([json.load(open(f)) for f in sorted(glob.glob("results/cost_*.json"))], [])).to_csv("results/cost.csv", index=False)
    pd.DataFrame(ds_rows).to_csv("results/attribute_names.csv", index=False)
    print(len(runs), "run rows,", len(refs), "reference rows")
if __name__ == "__main__":
    main()
