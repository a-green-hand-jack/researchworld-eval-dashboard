"""Headline aggregation for Fig. 3, Table 1 and Table 2, read from results/summary/units.parquet (one row per cell x method x test model, mean
over design draws) and results/best_baseline.parquet. Same pooling rule as analysis' code/scripts/44_m_endpoint.py (so the numbers can be checked
against results/summary/m_headline.csv and suite_headline.csv): the test model (by name) is the resampling unit, resampled jointly across the benchmarks
of a suite; a headline is exp of the mean over the suite's benchmarks (and over the n of the pooling) of 0.5 log(MSE_a / MSE_b)."""
import numpy as np, pandas as pd

OPENLLM = ["mmlu_pro", "bbh", "gpqa", "ifeval", "musr", "arc_challenge", "openllm_math"]
VAR = {"family2": dict(main="confirm_main", baselines="confirm_baselines", strat="confirm_strat")}
BASE = ("anchor", "irt_anchor", "metabench")


def suite_of(b): return "openllm" if b in OPENLLM else "helm"


class Heads:
    def __init__(self, results, B=1000, seed=0):
        self.U = pd.read_parquet(f"{results}/summary/units.parquet")
        self.best = pd.read_parquet(f"{results}/best_baseline.parquet")
        self.ref_all = pd.read_csv(f"{results}/summary/reference_all_cells.csv")
        self.M = pd.read_parquet(f"{results}/models.parquet")
        self.B = B; self.rng = np.random.default_rng(seed)
        self.names = sorted(self.U.model.unique()); self.nid = {x: i for i, x in enumerate(self.names)}
        self.W = {}; self._s = {}
        # analysis' own pooled intervals (B=500): the point estimates agree with this pooling to 1e-15, the intervals differ by bootstrap noise,
        # so where analysis published the cell the paper prints its interval
        self.pub = {}
        for f, q in (("m_headline.csv", False), ("m_quartile_headline.csv", True), ("reference_all_headline.csv", False)):
            try: t = pd.read_csv(f"{results}/summary/{f}")
            except FileNotFoundError: continue
            for r in t[t.pooling == "pooled"].itertuples():
                self.pub[(q, r.protocol, r.suite, r.estimator, r.reference)] = (r.lo, r.hi)

    def weights(self, key):
        """one resample of test models per (protocol, suite) key, shared by every comparison within it"""
        if key not in self.W:
            idx = self.rng.integers(0, len(self.names), size=(self.B, len(self.names)))
            self.W[key] = np.stack([np.bincount(r, minlength=len(self.names)) for r in idx]).astype(float)
        return self.W[key]

    def series(self, bench, proto, method, variant=None):
        """units of `method` for one benchmark and protocol; 'best_baseline' is the baseline chosen per (split, n) by source-only inner CV"""
        k = (bench, proto, method, variant)
        if k in self._s: return self._s[k]
        v = VAR.get(proto, {}); mv = v.get("main", "main"); bv = v.get("baselines", "baselines"); sv = v.get("strat", "strat")
        u = self.U[(self.U.benchmark == bench) & (self.U.protocol == proto)]
        if method == "best_baseline":
            parts = []
            for (sp, n), g in self.best[(self.best.benchmark == bench) & (self.best.protocol == proto)].groupby(["split_id", "n"]):
                m = g.method.iloc[0]
                parts.append(u[(u.variant == (sv if m.startswith("strat") else bv)) & (u.method == m) & (u.split_id == sp) & (u.n == n)])
            out = pd.concat(parts) if parts else None
        elif method == "best_existing_all":   # the same choice over the five baselines, reg_random and aipw_published (analysis' reference_all_cells.csv)
            parts = []
            for (sp, n), g in self.ref_all[(self.ref_all.benchmark == bench) & (self.ref_all.protocol == proto)].groupby(["split_id", "n"]):
                a = self.series(bench, proto, g.chosen.iloc[0])
                if a is not None: parts.append(a[(a.split_id == sp) & (a.n == n)])
            out = pd.concat(parts) if parts else None
        else:
            var = variant or (sv if method.startswith("strat") else bv if method in BASE else mv)
            out = u[(u.variant == var) & (u.method == method)]
        if method == "model_only" and out is not None and len(out):   # the source-mean predictor uses no items: stored once at n=0, valid at every n
            out = pd.concat([out[out.n == 0].assign(n=n) for n in (25, 50, 100, 200)])
        out = out if out is not None and len(out) else None
        self._s[k] = out
        return out

    @staticmethod
    def pair(a, b, n):
        a = a[a.n == n].set_index(["split_id", "model"]); b = b[b.n == n].set_index(["split_id", "model"])
        j = a.index.intersection(b.index)
        return a.loc[j], b.loc[j]

    def tables(self, proto, suite, est, ref, ns, quart=False, est_variant=None, ref_variant=None, benches=None):
        tabs = {}
        for b in sorted(benches or {x for x in self.U[self.U.protocol == proto].benchmark.unique() if suite_of(x) == suite}):
            sa = self.series(b, proto, est, est_variant); sb = self.series(b, proto, ref, ref_variant)
            if sa is None or sb is None: continue
            for n in ns:
                a, r = self.pair(sa, sb, n)
                if len(a) == 0: continue
                if quart:   # strongest quartile of the test models of each split by true accuracy (at least 3)
                    keep = np.zeros(len(a), bool); sp = a.index.get_level_values(0)
                    for s_ in np.unique(sp):
                        ix = np.where(sp == s_)[0]; k = max(3, int(np.ceil(0.25 * len(ix))))
                        keep[ix[np.argsort(-a.truth.to_numpy()[ix])[:k]]] = True
                    a, r = a[keep], r[keep]
                ids = np.array([self.nid[x] for x in a.index.get_level_values(1)])
                tabs[(b, n)] = (ids, a.se.to_numpy(), r.se.to_numpy(), a.err.to_numpy(), r.err.to_numpy())
        return tabs

    def headline(self, proto, suite, est, ref, ns, quart=False, est_variant=None, ref_variant=None):
        """dict(ratio, lo, hi, nb, worse, bmin, bmax, per={benchmark: ratio}); None if no benchmark has both series"""
        tabs = self.tables(proto, suite, est, ref, ns, quart, est_variant, ref_variant)
        if not tabs: return None
        W = self.weights((proto, suite)); lr = []; lr0 = []
        for (b, n), (ids, sa, sb, _, _) in tabs.items():
            w = W[:, ids]
            lr.append(0.5 * np.log(np.maximum(w @ sa, 1e-30) / np.maximum(w @ sb, 1e-30)))
            lr0.append(0.5 * np.log(sa.mean() / sb.mean()))
        L = np.mean(lr, axis=0)
        per = {}
        for b in {k[0] for k in tabs}:
            per[b] = float(np.exp(np.mean([0.5 * np.log(v[1].mean() / v[2].mean()) for k, v in tabs.items() if k[0] == b])))
        lo, hi = float(np.exp(np.percentile(L, 2.5))), float(np.exp(np.percentile(L, 97.5)))
        if tuple(ns) == (50, 100) and est_variant is None and ref_variant is None:
            lo, hi = self.pub.get((quart, proto, suite, est, ref), (lo, hi))
        return dict(ratio=float(np.exp(np.mean(lr0))), lo=lo, hi=hi,
                    nb=len(per), worse=int(sum(x > 1 for x in per.values())), bmin=min(per.values()), bmax=max(per.values()), per=per)

    def curve(self, proto, suite, est, ref="random_mean", ns=(25, 50, 100, 200), **kw):
        rows = []
        for n in ns:
            h = self.headline(proto, suite, est, ref, (n,), **kw)
            if h: rows.append(dict(n=n, **{k: h[k] for k in ("ratio", "lo", "hi", "nb")}))
        return pd.DataFrame(rows)
