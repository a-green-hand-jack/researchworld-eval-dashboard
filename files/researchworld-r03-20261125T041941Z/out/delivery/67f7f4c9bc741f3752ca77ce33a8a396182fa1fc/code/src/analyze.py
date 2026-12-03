"""Aggregate raw per-row records into skill tables and the declared contrasts.

Skill = 1 - sum(SSE)/sum(SSE_mean), pooled over test rows (z-unit squared error on the unrevealed benchmarks).
CIs: family-cluster bootstrap (families resampled with replacement), the SAME resamples for every method on a
board/split, so differences between methods are paired.  Random draws are averaged per row before pooling.
Outputs (results/tables): skill.csv, contrasts.csv, protocol_gap.csv.   Usage: python3 src/analyze.py [--B 2000]
"""
import argparse, glob, os
import numpy as np, pandas as pd

OUT = "results/tables"
os.makedirs(OUT, exist_ok=True)
KEYS = ["fold", "row", "fam", "sel", "imp", "k"]


def load(path):
    d = pd.read_parquet(path)
    return d.groupby(KEYS, sort=False)[["sse", "sse0", "nt", "nat_sse", "pv"]].mean().reset_index()


def parts(path):
    b = os.path.basename(path).replace(".records.parquet", "").split("__")
    return b[0], b[1], "__".join(b[2:])


class Boot:
    def __init__(self, g, B, seed=0, rows=None):
        if rows is not None:
            g = g[g.row.isin(rows)]
        self.g = g
        self.fams = np.array(sorted(g.fam.unique()))
        self.F = len(self.fams)
        rng = np.random.default_rng(seed)
        self.W = np.stack([np.bincount(rng.integers(0, self.F, self.F), minlength=self.F) for _ in range(B)]).astype(float)
        fi = {f: i for i, f in enumerate(self.fams)}
        self.tab = g.assign(fi=g.fam.map(fi)).groupby(["sel", "imp", "k", "fi"])[["sse", "sse0", "nt", "nat_sse"]].sum()
        self.cache = {}

    def vec(self, sel, imp, k):
        key = (sel, imp, k)
        if key not in self.cache:
            try:
                t = self.tab.loc[key]
            except KeyError:
                self.cache[key] = None
                return None
            s, s0, n, ns = np.zeros(self.F), np.zeros(self.F), np.zeros(self.F), np.zeros(self.F)
            s[t.index.values], s0[t.index.values], n[t.index.values], ns[t.index.values] = t.sse.values, t.sse0.values, t.nt.values, t.nat_sse.values
            self.cache[key] = (s, s0, n, ns)
        return self.cache[key]

    def skill(self, a):
        v = self.vec(*a)
        if v is None:
            return None
        return 1 - v[0].sum() / v[1].sum(), 1 - (self.W @ v[0]) / (self.W @ v[1])

    def rmse(self, a):
        v = self.vec(*a)
        if v is None:
            return None
        return np.sqrt(v[0].sum() / v[2].sum()), np.sqrt((self.W @ v[0]) / (self.W @ v[2]))

    def rmse_native(self, a):
        """RMSE in the board's native score units (pooled over unrevealed cells; boards are on one scale per run)"""
        v = self.vec(*a)
        if v is None:
            return None
        return np.sqrt(v[3].sum() / v[2].sum()), np.sqrt((self.W @ v[3]) / (self.W @ v[2]))

    def diff(self, a, b):
        sa, sb = self.skill(a), self.skill(b)
        if sa is None or sb is None:
            return None
        return sa[0] - sb[0], sa[1] - sb[1]


def ci(bs):
    return np.percentile(bs, [2.5, 97.5])


IMPS_MAIN = ["fa", "ens", "kernel", "knn", "ridge"]


def contrasts_for(bt, ks, imps, add):
    for k in ks:
        # C1 design vs random at the same imputer
        for s in ["D", "A", "Aout", "wrapK"]:
            for imp in IMPS_MAIN:
                add("C1_design_vs_random", (s, imp, k), ("random", imp, k), k)
        # C1b design vs the other selectors (same imputer)
        for s in ["Aout", "wrapK"]:
            for imp in ["fa", "ens"]:
                for o in ["kmedoids", "pivqr", "leverage", "greedy_reg", "high_var", "most_observed", "D", "A", "wrapK"]:
                    if o != s:
                        add(f"C1b_vs_{o}", (s, imp, k), (o, imp, k), k)
        # C5 adaptive (query-by-committee) vs static A-out and vs random at the same imputer (E8)
        for imp in ["fa", "kernel", "knn", "ens"]:
            for an in ["adapt", "adapt_local"]:
                add(f"C5_{an}_vs_Aout", (an, imp, k), ("Aout", imp, k), k)
                add(f"C5_{an}_vs_random", (an, imp, k), ("random", imp, k), k)
        # C2 factor model vs 1-factor at the same selector
        for s in ["random", "D", "Aout", "practitioner"]:
            add("C2_fa_vs_fa1", (s, "fa", k), (s, "fa1", k), k)
        # C3 imputer comparison at the same selector (fa vs others)
        for s in ["Aout", "random"]:
            for imp in ["ens", "kernel", "knn", "ridge", "softimpute", "mean"]:
                add(f"C3_{imp}_vs_fa", (s, imp, k), (s, "fa", k), k)
        # C4 best method vs practitioner subset (practitioner with each imputer, and with its best in-sample imputer)
        for sel in ["Aout", "wrapK"]:
            for imp in ["fa", "ens"]:
                for pimp in ["mean", "fa", "ens", "kernel", "ridge", "knn"]:
                    add(f"C4_{sel}_{imp}_vs_practitioner", (sel, imp, k), ("practitioner", pimp, k), k)
        best = None
        for imp in imps:
            r = bt.skill(("practitioner", imp, k))
            if r is not None and (best is None or r[0] > best[1]):
                best = (imp, r[0])
        if best:
            for sel in ["Aout", "wrapK"]:
                for imp in ["fa", "ens"]:
                    add(f"C4_{sel}_{imp}_vs_practitioner_BEST", (sel, imp, k), ("practitioner", best[0], k), k)
        # metadata-only comparator at k = 0
        for sel in ["Aout", "wrapK", "random"]:
            for imp in ["fa", "ens"]:
                add(f"M_{sel}_{imp}_vs_metadata", (sel, imp, k), ("none", "meta", 0), k)
        # bounds (regret)
        for imp in ["fa"]:
            add("B_oracle_minus_Aout", ("oracle", imp, k), ("Aout", imp, k), k)
            add("B_exhbest_minus_Aout", ("exh_hist", imp, k), ("Aout", imp, k), k)
            add("B_exhbest_minus_D", ("exh_hist", imp, k), ("D", imp, k), k)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--B", type=int, default=2000)
    ap.add_argument("--glob", default="results/raw/*__z.records.parquet")
    a = ap.parse_args()
    skill_rows, con_rows, gap_rows = [], [], []
    loaded = {}
    for path in sorted(glob.glob(a.glob)):
        board, split, tag = parts(path)
        g = load(path)
        mp = path.replace("__" + tag + ".records", "__" + tag + "_meta.records")
        if tag == "z" and os.path.exists(mp):
            g = pd.concat([g, load(mp)], ignore_index=True)
        rp = path.replace(".records", "_randens.records")        # random selector under the imputers (kernel, ens) the main run omitted on N > 45 boards
        if tag == "z" and os.path.exists(rp):
            ge = load(rp)
            have = set(g[g.sel == "random"].imp.unique())
            g = pd.concat([g, ge[(ge.sel == "random") & ~ge.imp.isin(have)]], ignore_index=True)
        for at in ("_adapt", "_adaptlocal"):                      # E8: adaptive selectors (query by committee, local greedy), separate runs
            ap_ = path.replace(".records", at + ".records")
            if tag == "z" and os.path.exists(ap_):
                ga = load(ap_)
                g = pd.concat([g, ga[ga.sel.isin(["adapt", "adapt_local"])]], ignore_index=True)
        fp = path.replace(".records", "_floor.records")
        if os.path.exists(fp):
            g = pd.concat([g, load(fp)], ignore_index=True)
        fs = path.replace(".records", "_floorsame.records")
        if os.path.exists(fs):
            g = pd.concat([g, load(fs)], ignore_index=True)
        loaded[(board, split, tag)] = g
        bt = Boot(g, a.B)
        nrows = g.row.nunique()
        imps = sorted(g.imp.unique())
        ks = sorted(set(g[g.sel == "Aout"].k))
        for (sel, imp), gg in g.groupby(["sel", "imp"]):
            for k in sorted(gg.k.unique()):
                r = bt.skill((sel, imp, k))
                lo, hi = ci(r[1])
                rm = bt.rmse((sel, imp, k))
                rn = bt.rmse_native((sel, imp, k))
                skill_rows.append(dict(board=board, split=split, tag=tag, sel=sel, imp=imp, k=k, skill=r[0], lo=lo, hi=hi,
                                       rmse=rm[0], rmse_lo=ci(rm[1])[0], rmse_hi=ci(rm[1])[1], rmse_nat=rn[0], rmse_nat_lo=ci(rn[1])[0],
                                       rmse_nat_hi=ci(rn[1])[1], n_rows=nrows, n_fam=bt.F))

        def add(name, A, Bm, k):
            r = bt.diff(A, Bm)
            if r is None:
                return
            lo, hi = ci(r[1])
            con_rows.append(dict(board=board, split=split, tag=tag, contrast=name, k=k, a="|".join(map(str, A[:2])),
                                 b="|".join(map(str, Bm[:2])), diff=r[0], lo=lo, hi=hi, n_fam=bt.F, n_rows=nrows))

        contrasts_for(bt, ks, imps, add)

    # C0: protocol gap on common rows, pairs (a, b): diff = skill_b - skill_a and rmse_b - rmse_a (b = the stricter protocol)
    for board in sorted({b for b, _, t in loaded if t == "z"}):
        for sa_, sb_ in [("lomo", "lofo"), ("lomo", "temporal"), ("lofo", "temporal")]:
            ga, gb_ = loaded.get((board, sa_, "z")), loaded.get((board, sb_, "z"))
            if ga is None or gb_ is None:
                continue
            rows = set(ga[ga.sel == "random"].row.unique()) & set(gb_[gb_.sel == "random"].row.unique())
            if len(rows) < 20:
                continue
            ba = Boot(ga[~ga.sel.isin(["none", "floor", "floor_same"])], a.B, rows=rows)
            bb = Boot(gb_[~gb_.sel.isin(["none", "floor", "floor_same"])], a.B, rows=rows)
            bb.W, bb.fams, bb.F = ba.W, ba.fams, ba.F        # same family resamples (families identical for common rows)
            fi = {f: i for i, f in enumerate(ba.fams)}
            bb.tab = bb.g.assign(fi=bb.g.fam.map(fi)).groupby(["sel", "imp", "k", "fi"])[["sse", "sse0", "nt", "nat_sse"]].sum()
            bb.cache = {}
            for sel in ["random", "practitioner", "D", "A", "Aout", "wrapK", "greedy_reg", "kmedoids"]:
                for imp in ["fa", "ens", "mean"]:
                    for k in sorted(ga.k.unique()):
                        if k == 0:
                            continue
                        x, y = ba.skill((sel, imp, k)), bb.skill((sel, imp, k))
                        rx, ry = ba.rmse((sel, imp, k)), bb.rmse((sel, imp, k))
                        if x is None or y is None:
                            continue
                        lo, hi = ci(y[1] - x[1])
                        rlo, rhi = ci(ry[1] - rx[1])
                        gap_rows.append(dict(board=board, split_a=sa_, split_b=sb_, sel=sel, imp=imp, k=k, skill_a=x[0], skill_b=y[0],
                                             skill_gap=y[0] - x[0], lo=lo, hi=hi, rmse_gap=ry[0] - rx[0], rmse_lo=rlo, rmse_hi=rhi,
                                             n_rows=len(rows), n_fam=ba.F))
    pd.DataFrame(skill_rows).to_csv(f"{OUT}/skill.csv", index=False)
    pd.DataFrame(con_rows).to_csv(f"{OUT}/contrasts.csv", index=False)
    pd.DataFrame(gap_rows).to_csv(f"{OUT}/protocol_gap.csv", index=False)
    print(len(skill_rows), len(con_rows), len(gap_rows))


if __name__ == "__main__":
    main()
