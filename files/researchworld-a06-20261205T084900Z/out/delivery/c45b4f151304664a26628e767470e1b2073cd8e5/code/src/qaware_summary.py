"""E5(iii): question-aware proposer (core.run_qaware: after each round pick, among the unevaluated configs, those best on the search questions the
incumbent got wrong) against random search at equal K, same generator / n, on the real matrix and the synthetic arm.
Per cell: mean Delta of qaware and of rs (and greedy on the real arm), the difference qaware - rs with a split-to-split MC interval (independent cells) and, on the real
matrix, a PAIRED pool-bootstrap interval (the rs and qaware boot runs use the same pool weights for pool b: --boot-paired, same seed), within-pool noise removed (NaN if
the between-pool variance of the difference is not above the noise); coverage of the 95% intervals R0, R4a, R4b, R2, R3 for the delivered selected config (the same
quantity as the protocol tables) with Wilson MC intervals.
Usage: qaware_summary.py real OUT.csv STEM_RS STEM_SHG STEM_QA        (merged stems of results/real_raw)
       qaware_summary.py synth OUT.csv QA_STEM,... RS_STEM,...      (matching pool seeds, comma separated; tau, K and n taken from the qa cells)"""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from loadres import load, wilson
from scipy.stats import t as tdist

PROTS = ["R0", "R4a_optboot", "R4b_eb", "R2", "R3"]


def cover(prot):
    p = prot[(prot.kind == "mc") & prot.protocol.isin(PROTS)].copy()
    p["cov"] = ((p.lo <= p.target) & (p.target <= p.hi)).astype(float)
    return p.groupby(["gen", "proc", "params", "n", "K", "protocol", "pool_seed"]).agg(cov=("cov", "mean"), nrep=("cov", "size")).reset_index()


def delta_stats(reps):
    mc = reps[reps.kind == "mc"].groupby(["gen", "proc", "params", "n", "K", "pool_seed"]).agg(d=("delta", "mean"), v=("delta", "var"), nrep=("delta", "size")).reset_index()
    return mc


def paired_pool(reps, a, b):
    """paired pool interval of Delta(a) - Delta(b) for two cell ids, from boot rows with the same pool index."""
    A = reps[(reps.kind == "boot") & (reps.cell_id == a)].set_index("rep"); B = reps[(reps.kind == "boot") & (reps.cell_id == b)].set_index("rep")
    ix = A.index.intersection(B.index)
    if len(ix) < 4: return np.nan, np.nan
    d = A.loc[ix, "delta"] - B.loc[ix, "delta"]; noise = (A.loc[ix, "delta_var_within"] + B.loc[ix, "delta_var_within"]).mean()
    v = d.var(ddof=1) - noise
    if not v > 0: return np.nan, np.nan
    return d.mean() - 1.96 * np.sqrt(v), d.mean() + 1.96 * np.sqrt(v)


def real(out, s_rs, s_shg, s_qa):
    Rrs, Prs = load(s_rs); Rg, Pg = load(s_shg); Rq, Pq = load(s_qa)
    rows = []
    cells = {name: pd.read_parquet(s + "_cells.parquet").set_index(["gen", "n", "K", "proc"]).id for name, s in [("rs", s_rs), ("shg", s_shg), ("qa", s_qa)]}
    for (g, n, K), _ in Rq.groupby(["gen", "n", "K"]):
        q = Rq[(Rq.gen == g) & (Rq.n == n) & (Rq.K == K) & (Rq.kind == "mc")].delta.values
        r = Rrs[(Rrs.gen == g) & (Rrs.n == n) & (Rrs.K == K) & (Rrs.proc == "rs") & (Rrs.kind == "mc")].delta.values
        gr = Rg[(Rg.gen == g) & (Rg.n == n) & (Rg.K == K) & (Rg.proc == "greedy") & (Rg.kind == "mc")].delta.values
        d = q.mean() - r.mean(); se = np.sqrt(q.var(ddof=1) / len(q) + r.var(ddof=1) / len(r))
        ia = int(cells["qa"][(g, n, K, "qaware")]); ib = int(cells["rs"][(g, n, K, "rs")])
        both = pd.concat([Rq[Rq.cell_id == ia].assign(cell_id=0), Rrs[Rrs.cell_id == ib].assign(cell_id=1)])
        plo, phi = paired_pool(both, 0, 1)
        row = dict(gen=g, n=n, K=K, delta_rs=r.mean(), delta_greedy=gr.mean() if len(gr) else np.nan, delta_qaware=q.mean(), n_reps_qaware=len(q), n_reps_rs=len(r),
                   qaware_minus_rs=d, qaware_minus_rs_mc_lo=d - 1.96 * se, qaware_minus_rs_mc_hi=d + 1.96 * se, qaware_minus_rs_pool_lo=plo, qaware_minus_rs_pool_hi=phi,
                   qaware_minus_greedy=q.mean() - gr.mean() if len(gr) else np.nan)
        for pn, PP, pr in [("qaware", Pq, "qaware"), ("rs", Prs, "rs")]:
            for p in PROTS:
                x = PP[(PP.gen == g) & (PP.n == n) & (PP.K == K) & (PP.proc == pr) & (PP.protocol == p) & (PP.kind == "mc")]
                if len(x):
                    c = ((x.lo <= x.target) & (x.target <= x.hi)).mean(); lo, hi = wilson(c * len(x), len(x))
                    row.update({f"cov_{p}_{pn}": c, f"cov_{p}_{pn}_mc_lo": lo, f"cov_{p}_{pn}_mc_hi": hi})
        rows.append(row)
    pd.DataFrame(rows).to_csv(out, index=False); print("real", len(rows), "cells")


def synth(out, qs, rss):
    Rq = pd.concat([load(s)[0] for s in qs.split(",")]); Pq = pd.concat([load(s)[1] for s in qs.split(",")])
    Rr = pd.concat([load(s)[0] for s in rss.split(",")]); Pr = pd.concat([load(s)[1] for s in rss.split(",")])
    dq = delta_stats(Rq); dr = delta_stats(Rr); cq = cover(Pq); cr = cover(Pr)
    rows = []
    for (g, par, n, K), x in dq.groupby(["gen", "params", "n", "K"]):
        y = dr[(dr.gen == g) & (dr.proc == "rs") & (dr.n == n) & (dr.K == K)]
        m = x.merge(y, on="pool_seed", suffixes=("_q", "_r")); S = len(m)
        diff = m.d_q - m.d_r
        se_mc = np.sqrt((m.v_q / m.nrep_q + m.v_r / m.nrep_r).sum()) / S
        h = tdist.ppf(0.975, S - 1) * diff.std(ddof=1) / np.sqrt(S) if S > 1 else np.nan
        row = dict(gen=g, params=par, n=n, K=K, n_pool_seeds=S, delta_rs=m.d_r.mean(), delta_qaware=m.d_q.mean(), n_reps_per_pool=int(m.nrep_q.iloc[0]),
                   qaware_minus_rs=diff.mean(), qaware_minus_rs_mc_lo=diff.mean() - 1.96 * se_mc, qaware_minus_rs_mc_hi=diff.mean() + 1.96 * se_mc,
                   qaware_minus_rs_pool_lo=diff.mean() - h, qaware_minus_rs_pool_hi=diff.mean() + h)
        for pn, C, pr in [("qaware", cq, "qaware"), ("rs", cr, "rs")]:
            for p in PROTS:
                z = C[(C.gen == g) & (C.proc == pr) & (C.n == n) & (C.K == K) & (C.protocol == p) & (C.pool_seed.isin(m.pool_seed))]
                if pr == "qaware": z = z[z.params == par]
                if len(z):
                    c = np.average(z["cov"], weights=z.nrep); lo, hi = wilson(c * z.nrep.sum(), z.nrep.sum())
                    row.update({f"cov_{p}_{pn}": c, f"cov_{p}_{pn}_mc_lo": lo, f"cov_{p}_{pn}_mc_hi": hi})
        rows.append(row)
    pd.DataFrame(rows).to_csv(out, index=False); print("synth", len(rows), "cells")


if sys.argv[1] == "real": real(*sys.argv[2:])
else: synth(*sys.argv[2:])
