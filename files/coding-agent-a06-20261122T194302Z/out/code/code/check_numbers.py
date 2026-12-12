"""Independent recomputation of headline numbers directly from the raw replicate pickles and the cached matrices, compared with
(a) results/tables CSVs and (b) the numbers printed in the filled paper sources (paper/build/*.tex). Exits non-zero on mismatch."""
import sys, pickle, glob, re, numpy as np, pandas as pd
sys.path.insert(0, "/work/code")
from run_experiments import make_world
bad = 0
def chk(name, a, b, tol):
    global bad
    ok = abs(a - b) <= tol; bad += (not ok); print(("ok  " if ok else "FAIL"), name, a, b)
R = "/work/results/raw/"
d = pickle.load(open(R + "r15__grid__n100__m90.pkl", "rb"))["recs"]
gap = 100 * np.mean([r["m0"][0] - r["truth"] for r in d]); abs_ = 100 * np.mean([r["m0"][0] for r in d]); sel = 100 * np.mean([r["truth"] for r in d])
w = make_world("r15"); avg = 100 * w.Y.mean()
g = pd.read_csv("/work/results/tables/gap.csv"); row = g[(g.world == "r15") & (g["proc"] == "grid") & (g.n == 100) & (g.m == 90)].iloc[0]
chk("gap r15 n100 m90 vs gap.csv", gap, row.gap, 1e-9); chk("naive", abs_, row.naive, 1e-4); chk("sel", sel, row.true_sel, 1e-9)
chk("avg config acc", avg, pd.read_csv("/work/results/tables/world_stats.csv").set_index("world").loc["r15", "mean_acc"], 1e-3)
# truth recomputed from matrix for the stored selected config
j = np.array([r["j"] for r in d]); chk("truth of selected = pool column mean", 100 * np.mean(w.Y.mean(0)[j]), sel, 1e-4)
# claim false rate
c = pickle.load(open(R + "r15__claim_oracle__n100__m89.pkl", "rb"))["recs"]
fr = 100 * np.mean([x["claim_naive"] and x["true_diff"] <= 0 for x in c]); cc = pd.read_csv("/work/results/tables/claims.csv")
chk("oracle naive false claim", fr, 100 * cc[(cc.world == "r15") & (cc.baseline == "oracle") & (cc.n == 100) & (cc.m == 89) & (cc.method == "claim_naive")].false_claim_rate.iloc[0], 1e-9)
# coverage of naive
cov = 100 * np.mean([(r["m0"][1] <= r["truth"] <= r["m0"][2]) for r in d]); m = pd.read_csv("/work/results/tables/methods.csv")
chk("naive coverage", cov, 100 * m[(m.world == "r15") & (m["proc"] == "grid") & (m.n == 100) & (m.m == 90) & (m.method == "m0")].cover.iloc[0], 1e-9)
# numbers printed in abstract
ab = open("/work/paper/build/abstract.tex").read()
chk("abstract gap", float(re.search(r"\(gap ([0-9.]+) pp", ab).group(1)), gap, 0.05)
chk("abstract reported", float(re.search(r"accuracy is ([0-9.]+)\\%", ab).group(1)), abs_, 0.05); chk("abstract new", float(re.search(r"versus ([0-9.]+)\\%", ab).group(1)), sel, 0.05)
chk("abstract false claims", float(re.search(r"in ([0-9]+)\\% of runs \(\$n", ab).group(1)), fr, 0.5)
# unresolved placeholders
left = [f for f in glob.glob("/work/paper/build/*.tex") if "@@" in open(f).read()]; print("files with unresolved placeholders:", left); bad += len(left)
sys.exit(1 if bad else 0)
