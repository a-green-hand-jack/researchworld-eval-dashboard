import glob, pandas as pd, numpy as np
df = pd.concat([pd.read_csv(f) for f in glob.glob("/work/results/dev/*.csv.gz")])
print(len(df), df.bench.nunique(), df.groupby("bench").split.nunique().min())
# per (bench,split,n): mean over reps ; ratio to random-mean MAE (random-mean doesn't depend on d / lam_t)
g = df.groupby(["bench","split","n","method","d","lam_t"]).mae.mean().reset_index()
base = g[g.method=="random-mean"].groupby(["bench","split","n"]).mae.mean().rename("base")
g = g.join(base, on=["bench","split","n"])
g["lr"] = np.log(g.mae/g.base)
res = g.groupby(["method","d","lam_t","n"]).lr.mean().reset_index()
pd.set_option("display.width",250); pd.set_option("display.max_rows",500)
for m in ["random-irt","random-cvdiff"]:
    t = res[res.method==m].pivot_table(index=["d","lam_t"], columns="n", values="lr")
    t["avg"] = t.mean(1); print(m, "(mean log MAE ratio vs random-mean; <0 better)"); print(t.round(3))
t = res[res.method.str.startswith("anchor-mix")].copy()
t["lam"] = t.method.str.replace("anchor-mix","").astype(float)
print("anchor mix (d,lam_t)=pivot over lam"); 
for (d,lt),x in t.groupby(["d","lam_t"]):
    print(d,lt, x.pivot_table(index="lam", columns="n", values="lr").round(3).to_string())
res.to_csv("/work/results/dev_summary.csv", index=False)
