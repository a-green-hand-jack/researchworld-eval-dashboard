"""Known-answer tests. Run: python3 tests/test_gatelib.py  (prints each check; non-zero exit on failure)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from gatelib import graphs, outcomes, designs, theory, runner, estimators as E
fails = []
def check(name, ok, info=""):
    print(("PASS " if ok else "FAIL ") + name, info, flush=True)
    if not ok: fails.append(name)

inst = graphs.make("BA", 4000, 10, 11)
# 1. exact limit == pooled limit == closed form (no isolates; quadratic truth, fraction feature)
oc = outcomes.Outcome("quad", 2.0, alpha_sd=0)
for p in (.3, .5, .8):
    lim, gate = theory.exact_limit_bern(inst, oc, "reg_frac", p)
    pl, _ = theory.pooled_limit(inst, oc, "reg_frac", designs.Design("bern", p), K=200, seed=1)
    cf = theory.bias_quad_closed(inst.deg, p, 2.0)
    check(f"exact==closed p={p}", abs((lim - gate) + cf) < 1e-6, f"exact bias {lim-gate:.5f} closed {-cf:.5f}")   # est - GATE = -(GATE-est)
    check(f"pooled~exact p={p}", abs(pl - lim) < 0.02, f"pooled {pl-gate:.4f} exact {lim-gate:.4f}")
# 2. DiM recovers tau when Gamma = 0; regression unbiased for linear truth; oracle_form unbiased for every form
inst = graphs.make("ER", 3000, 8, 5)
des = designs.Design("bern", .4)
ocs = [outcomes.Outcome("linear", gamma=0.0, name="nog")] + [outcomes.Outcome(f, par, alpha_sd=0.0, name=f + str(par)) for f, par in
       [("linear", 0), ("quad", 1.0), ("sat", 4.0), ("convex", 4.0), ("thresh", .5), ("hetdeg", 0), ("countlin", 0)]]
df = runner.run_cell(inst, des, ocs, ["dim", "reg_frac", "reg_count", "oracle_form"], 300, ("test", 1))
s = runner.summarize(df).set_index(["outcome", "estimator"])
check("DiM unbiased for tau without interference", abs(s.loc[("nog", "dim"), "bias"]) < 3 * s.loc[("nog", "dim"), "bias_se"] + 1e-3)
check("reg_frac unbiased for linear-in-fraction truth", abs(s.loc[("linear0", "reg_frac"), "bias"]) < 3 * s.loc[("linear0", "reg_frac"), "bias_se"] + 1e-3)
check("reg_count unbiased for linear-in-count truth", abs(s.loc[("countlin0", "reg_count"), "bias"]) < 3 * s.loc[("countlin0", "reg_count"), "bias_se"] + 1e-3)
for o in ocs[1:]:
    r = s.loc[(o.label, "oracle_form")]
    check(f"oracle_form unbiased for {o.label}", abs(r.bias) < 3 * r.bias_se + 1e-3, f"bias {r.bias:.4f} se {r.bias_se:.4f}")
# 2b. with heterogeneous baselines, the realised graph's chance correlation of alpha with degree gives an instance-level bias
#     that the exact limit predicts (it enters the normal equations through alpha_i)
oa = outcomes.Outcome("countlin", alpha_sd=1.0, name="a1")
dfa = runner.run_cell(inst, designs.Design("bern", .4), [oa], ["reg_count"], 600, ("test", 22))
ra = runner.summarize(dfa).iloc[0]; lim, gate = theory.exact_limit_bern(inst, oa, "reg_count", .4)
check("exact limit predicts instance-level bias from baselines", abs(ra.bias - (lim - gate)) < 3 * ra.bias_se + 0.005, f"sim {ra.bias:.4f}+-{ra.bias_se:.4f} exact {lim-gate:.4f}")
# 3. variance law in the idealised graph-free case is checked in idea-repo; here on ER, realised leverage vs formula
des = designs.Design("bern", .3); inst = graphs.make("ER", 4000, 16, 3)
df = runner.run_cell(inst, des, [outcomes.Outcome("linear", alpha_sd=0, name="l0")], ["reg_frac"], 600, ("test", 2))
r = runner.summarize(df).iloc[0]; Lf = theory.L_frac(inst.deg, .3)
ratio = inst.n * r.sd ** 2 / Lf
check("variance law n Var = L (ER, linear truth)", abs(ratio - 1) < 0.1 + 2 * np.sqrt(2 / 600), f"ratio {ratio:.3f}, realised L {r.L_mean:.2f} vs formula {Lf:.2f}")
# 4. rank-deficient design -> NaN, not garbage
inst = graphs.make("ER", 1000, 40, 2)
df = runner.run_cell(inst, designs.Design("bern", .9), [outcomes.Outcome("thresh", .5)], ["oracle_form"], 3, ("test", 3))
check("rank-deficient oracle design gives NaN", df.est.isna().all())
# 5. null: leverage is outcome-free (identical across outcome forms), and Hajek is unbiased for the GATE under cluster design w/ full exposure
inst = graphs.make("SBM", 3000, 6, 4, K=30, homophily=.95); lab = inst.blocks
des = designs.Design("cluster", .5, lab)
df = runner.run_cell(inst, des, [outcomes.Outcome("linear", alpha_sd=0, name="a"), outcomes.Outcome("sat", 4., alpha_sd=0, name="b")], ["reg_frac", "hajek_1"], 400, ("test", 4))
Ls = df[df.estimator == "reg_frac"].groupby("outcome").L.mean()
check("leverage is outcome-free", abs(Ls.iloc[0] - Ls.iloc[1]) < 1e-9)
sh = runner.summarize(df).set_index(["outcome", "estimator"])
for o in "ab":
    rr = sh.loc[(o, "hajek_1")]
    check(f"Hajek(full exposure, cluster design) ~unbiased for GATE ({o})", abs(rr.bias) < 4 * rr.bias_se + 0.02, f"bias {rr.bias:.3f} se {rr.bias_se:.3f}")
# 6. bootstrap SEs with an isolate (degree-0 indicator column, design.md amendment 6): iid bootstrap SE ~ sandwich SE, defined in every rep; block bootstrap defined
import numpy as _np
inst = graphs.make("ER", 3000, 8, 0)
while not inst.iso.any():   # an instance with isolates
    inst = graphs.make("ER", 3000, 8, int(_np.random.default_rng(5).integers(1, 50)))
df = runner.run_cell(inst, designs.Design("bern", .3), [outcomes.Outcome("linear", alpha_sd=0, name="l0")], ["reg_frac"], 40, ("test", 6), ci_for=["reg_frac"], B=100,
                     ci_labels=inst.partition(seed=0), ci_want=("hc", "bi", "bb"))
d6 = df[df.estimator == "reg_frac"]
check("bootstrap SEs defined with isolates", d6.se_bi.notna().all() and d6.se_bb.notna().all(), f"isolates {int(inst.iso.sum())}, NaN bi {d6.se_bi.isna().mean():.2f}, bb {d6.se_bb.isna().mean():.2f}")
check("iid bootstrap SE ~ sandwich SE", abs(d6.se_bi.mean() / d6.se_hc.mean() - 1) < 0.15, f"{d6.se_bi.mean():.4f} vs {d6.se_hc.mean():.4f}")
# 7. saturation designs (design.md amendment 8): cluster levels have mean p and SD `spread`; on a graph with no cross-cluster edges the realised leverage of the pooled fit is
#    close to the closed form L_sat(p, spread^2, d) (equal-degree approximation, d = harmonic mean degree)
inst = graphs.make("SBM", 4000, 12, 1, K=20, homophily=1.0); dh = 1 / theory.m_k(inst.deg, 1)
check("no cross-cluster edges (cut fraction 0)", inst.cut_fraction(inst.blocks) == 0.0)
for kind, p_, sp in (("sat", .5, .3), ("satu", .5, 0.0), ("satw", .3, 0.0)):
    des = designs.Design(kind, p_, inst.blocks, sp); rng = np.random.default_rng(0)
    lv = []
    for _ in range(4000):
        if kind == "sat": lv.append(p_ + sp * rng.choice([-1.0, 1.0]))
        elif kind == "satu": lv.append(rng.uniform(des.lo, 2 * p_ - des.lo))
        else: lv.append(des.hi if rng.random() < des.q else des.lo)
    check(f"{kind} level mean p and SD spread", abs(np.mean(lv) - p_) < 0.02 and abs(np.std(lv) - des.spread) < 0.02, f"mean {np.mean(lv):.3f}, SD {np.std(lv):.3f} vs {des.spread:.3f}")
    df = runner.run_cell(inst, des, [outcomes.Outcome("linear", alpha_sd=0, name="l0")], ["reg_frac"], 200, ("test", 7)); Lr = runner.summarize(df).iloc[0].L_mean
    Lc = theory.L_sat(p_, des.spread ** 2, dh)
    check(f"{kind} realised L vs closed form L_sat", abs(Lr / Lc - 1) < (0.15 if kind != "satw" else 0.30), f"realised {Lr:.2f}, closed form {Lc:.2f}")
sys.exit(1 if fails else 0)
