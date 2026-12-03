"""Run the search-then-report grid on one world and write per-replication rows.

Each replication draws one search set D, then for every K (config subsets drawn once per K and shared by the optimisers)
and every optimiser runs `one_rep`. Pairwise comparisons between the winners of different K / optimisers on the same D
(paired tests on reported scores, reported vs fresh gap) are written to a second table.
  python run_grid.py --world synth --out results/synth_main --reps 500 --seed 1 [--null] ..."""
import argparse, os, sys, time, json, itertools, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rwe.loader import make_world
from rwe.replicate import one_rep, sample_cfgs, paired_p, LEVEL_REPORTERS

ap = argparse.ArgumentParser()
ap.add_argument("--world", default="synth"); ap.add_argument("--params", default="{}")
ap.add_argument("--matrix", default="")            # real: path to npz with YW, YO
ap.add_argument("--menu_cols", default="")         # real: restrict to the main menu columns, e.g. 0:60
ap.add_argument("--cols", default="")              # real: explicit comma list of matrix columns (first = default config c0), overrides --menu_cols
ap.add_argument("--force_bank", action="store_true")  # real: every search set contains the demo bank P (leakage factor: demos come from D)
ap.add_argument("--ns", default="50,100,200,500"); ap.add_argument("--Ks", default="5,10,25,50")
ap.add_argument("--opts", default="random,sh"); ap.add_argument("--reps", type=int, default=200)
ap.add_argument("--seed", type=int, default=0); ap.add_argument("--null", action="store_true")
ap.add_argument("--reporters", default=",".join(LEVEL_REPORTERS))
ap.add_argument("--m_frac", type=float, default=0.3)   # R1 / R0b report-set share of D
ap.add_argument("--out", required=True)
a = ap.parse_args()
rng = np.random.default_rng(a.seed)
world = make_world(a.world, a.params, a.matrix, a.cols or a.menu_cols, a.null, a.seed)
ns, Ks, opts = [int(x) for x in a.ns.split(",")], [int(x) for x in a.Ks.split(",")], a.opts.split(",")
reporters = tuple(a.reporters.split(","))
rows, prow = [], []
t0 = time.time()
# real worlds: disjoint blocks of W so that replications of one n use distinct questions
bank = np.load(a.matrix)["bank_W"] if a.force_bank else np.array([], int)
others = np.setdiff1d(np.arange(world.YW.shape[0]), bank) if a.world != "synth" else None
for n in ns:
    nn = n - len(bank)          # questions of a search set drawn from the rest of the working pool
    nblk = max(1, len(others) // nn) if a.world != "synth" else None
    for rep in range(a.reps):
        if a.world == "synth":
            Yd = world.draw(n, rng); block = rep; Yt = world.draw(n, rng)
        else:
            if rep % nblk == 0:
                perm = rng.permutation(others)
                permid = rep // nblk
            block = rep % nblk
            idx = np.concatenate([bank, perm[block * nn:(block + 1) * nn]]).astype(int)
            Yd = world.draw(n, rng, idx)
            tb_ = (block + 1) % nblk if nblk > 1 else None
            Yt = world.draw(n, rng, perm[tb_ * nn:(tb_ + 1) * nn]) if tb_ is not None else None
        M = Yd.shape[1]
        res = {}
        for K in Ks:
            if K > M:
                continue
            cf = sample_cfgs(M, K, rng)
            for o in opts:
                r = one_rep(world, Yd, cf, o, rng, reporters=reporters, Yt=Yt, m_frac=a.m_frac)
                col = r.pop("_winner_col"); r.pop("_Yobs")
                r["rep"], r["block"] = rep, block
                if a.world != "synth":     # fresh accuracy of the selected config / c0 on the rest of the working pool (not in D)
                    rest = np.ones(world.YW.shape[0], bool); rest[idx] = False
                    YE = getattr(world, "YW_eval", None)      # category-shift world: fresh accuracy from the other categories of W
                    if YE is not None:
                        rest = np.ones(YE.shape[0], bool)
                    r["perm"], r["nblk"] = permid, nblk
                    YR = YE if YE is not None else world.YW
                    r["theta_rest"] = float(YR[rest, r["cfg"]].mean()); r["theta_rest_c0"] = float(YR[rest, 0].mean())
                res[(K, o)] = (r, col)
                rows.append(r)
        keys = list(res)
        for ka, kb in itertools.combinations(keys, 2):
            (ra, ca), (rb, cb) = res[ka], res[kb]
            d, p = paired_p(ca, cb)
            pr = dict(n=n, rep=rep, block=block, Ka=ka[0], opt_a=ka[1], Kb=kb[0], opt_b=kb[1], rep_diff=d, p=p,
                      theta_a=ra["theta"], theta_b=rb["theta"], S_a=ra["S"], S_b=rb["S"])
            for R_ in ("R0c", "R1", "R2", "R3b"):    # reported score and its own target, for rank comparisons per reporter
                for tag_, rr in (("a", ra), ("b", rb)):
                    if f"{R_}_est" in rr:
                        pr[f"{R_}_est_{tag_}"] = rr[f"{R_}_est"]
                        pr[f"{R_}_tgt_{tag_}"] = rr.get({"R0c": "theta_R0ccfg", "R1": "theta_R1cfg", "R2": "theta_R2fold"}.get(R_, "theta"))
            prow.append(pr)
    print(f"n={n} done {time.time() - t0:.0f}s", flush=True)
os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
df = pd.DataFrame(rows); df["world"] = a.world + ("_null" if a.null else ""); df["seed"] = a.seed; df["params"] = a.params; df["matrix"] = a.matrix; df["menu_cols"] = a.cols or a.menu_cols; df["force_bank"] = a.force_bank
df.to_parquet(a.out + "_reps.parquet")
pd.DataFrame(prow).to_parquet(a.out + "_pairs.parquet")
print("wrote", a.out, len(df), flush=True)
