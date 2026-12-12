"""Apply the post hoc follow-up rules (DESIGN.md addendum E).  Usage: python -I code/evaluate_followup.py results/summary results/followup_hypotheses.json"""
import json, sys
import numpy as np
import pandas as pd

S = sys.argv[1]
df = pd.read_csv(f"{S}/summary_followup.csv")
df["valid_gain"] = (df.q_ppipp_t_hi < 0.99) & (df.coverage >= 0.94)
ref_cov = df[df.method == "ppipp_t"].set_index(["setting", "n", "N"]).coverage
df["ref_cov"] = [ref_cov[(s, n, N)] for s, n, N in zip(df.setting, df.n, df.N)]
df["not_worse"] = df.dcov_vs_ppipp_t >= -0.01
out = {}
g = df[(df.setting == "pool-gene_expression-raw") & (df.N == 10000) & df.n.isin([30, 50, 100, 200]) & (df.method == "ls1_t")]
raw = df[df.setting.str.endswith("-raw") & (df.N == 10000) & (df.n == 2000) & (df.method == "ls1_t")]
out["H10"] = dict(verdict="supported" if ((g.valid_gain & g.not_worse).all() and (abs(raw.q_ppipp_t - 1) <= 0.01).all()) else "refuted",
                  gene=g[["n", "q_ppipp_t", "q_ppipp_t_hi", "coverage", "ref_cov", "dcov_vs_ppipp_t"]].round(4).to_dict("records"),
                  raw_n2000=raw[["setting", "q_ppipp_t", "coverage"]].round(4).to_dict("records"))
rows, ok = [], []
rng = np.random.default_rng(11)
for s_ in ("nonlin-1", "nonlin-2"):
    for n in (300, 1000):
        cid = f"{s_}_n{n}_N10000"
        try:
            z = np.load(f"/work/results/followup/{cid}.npz")
        except FileNotFoundError:
            rows.append(dict(setting=s_, n=n, status="no such cell in the grid (untestable)")); continue
        names = [str(m) for m in z["methods"]]
        w = z["hi"] - z["lo"]; cov = (z["lo"] <= float(z["truth"])) & (float(z["truth"]) <= z["hi"])
        a, b = w[:, names.index("ls3_t")], w[:, names.index("sp3_t")]
        idx = rng.integers(0, len(a), size=(2000, len(a)))
        up = np.percentile(a[idx].mean(1) / b[idx].mean(1), 97.5)
        cl, cs = cov[:, names.index("ls3_t")].mean(), cov[:, names.index("sp3_t")].mean()
        rows.append(dict(setting=s_, n=n, pair="ls3_t vs sp3_t", ratio=a.mean() / b.mean(), ratio_upper=float(up), cov_ls=cl, cov_sp=cs))
        ok.append(bool(up < 0.97 and cl >= cs - 0.01))
        rows.append(dict(setting=s_, n=n, pair="ls5_t vs sp5_t", status="untestable: sp5_t was not run in the follow-up grid"))
out["H11"] = dict(verdict="supported" if all(ok) and len(ok) == 4 else "refuted", n_testable=len(ok), n_ok=int(sum(ok)), n_registered_pairs=8, cells=rows)
# H12: literal registered rule = the 119 cells of the first follow-up run (incl. covshift) with n >= 200 (+ the N-sweep cell), and iid-only variant
v1 = pd.read_csv(f"{S}/summary_followup_v1.csv")
def shares(d):
    return {m: float((d[d.method == m].coverage >= 0.94).mean()) for m in ("ls1_t", "ls3_t", "ls5_t", "ppipp_t", "sp3_t", "ppipp_z", "classical_t")}
lit = v1[((v1.n >= 200) & (v1.N == 10000)) | ((v1.setting == "nonlin-1") & (v1.n == 300) & (v1.N != 10000))]
iid = lit[~lit.setting.str.startswith("covshift") & (lit.setting != "plankton-shift")]
big = df[(df.n >= 200) & (df.N == 10000) | ((df.setting == "nonlin-1") & (df.n == 300) & (df.N != 10000))]
big = big[~big.setting.str.startswith("covshift") & (big.setting != "plankton-shift")]
sh_lit, sh_iid, sh_ext = shares(lit), shares(iid), shares(big)
out["H12"] = dict(verdict="refuted" if min(sh_lit["ls1_t"], sh_lit["ls3_t"], sh_lit["ls5_t"]) < 0.9 else "supported",
                  note="literal rule on the 119 registered cells (shift cells included) is refuted; restricted to iid cells (shift excluded, a deviation) it is supported",
                  share_literal_119=sh_lit, n_literal=int(len(lit[lit.method == "ls1_t"])),
                  share_iid_119=sh_iid, n_iid_119=int(len(iid[iid.method == "ls1_t"])),
                  share_cov_ge_094=sh_ext, n_cells=int(len(big[big.method == "ls1_t"])), share_extended_iid=sh_ext)
r = df[(df.setting == "nonlin-1") & (df.n == 300) & (df.N == 100)]
q3 = r[r.method == "ls3_t"].iloc[0]
qp = float(r[r.method == "sp3_t"].q_pred.iloc[0])
out["H13"] = dict(verdict="supported" if (q3.q_ppipp_t <= 1.02 and abs(q3.q_ppipp_t - qp) <= 0.03) else "refuted", q_pred=qp, q_ls3=float(q3.q_ppipp_t), q_ls1=float(r[r.method == "ls1_t"].q_ppipp_t.iloc[0]),
                  q_sp3=float(r[r.method == "sp3_t"].q_ppipp_t.iloc[0]), q_sp3_lam1=float(r[r.method == "sp3_lam1"].q_ppipp_t.iloc[0]))
json.dump(out, open(sys.argv[2], "w"), indent=1, default=str)
for k, v in out.items():
    print(k, v["verdict"])
