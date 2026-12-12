"""Top-1 agreement of judge and human boards on identical Arena battles, against a sampling-noise baseline.
usage: paired_top1_baseline.py [ncpu]   (reads results/paired_labeller.csv and the Arena data; writes results/paired_top1_baseline.csv)
For every judge (64-model prompt-bootstrap boards) and for the Llama-3-70B grid cells (m = 12, 30):
  top_full_*       top model of the unperturbed fit on the full 49,938 battles (human board, judge board) [boot rows]
  agree_obs        share of the paired draws in which judge board and human board name the same top model (paired_labeller.csv)
  hh_indep         agreement of two independent prompt-bootstrap boards of the HUMAN labels: sum_k p_h(k)^2, p_h = top distribution
                   over B refits of cluster bootstrap resamples of the human board (the noise floor of the human board itself)
  hj_indep         sum_k p_h(k) p_j(k): agreement of a human and a judge board if their tops were independent given the two distributions
  excess           agree_obs - hh_indep
For the grid rows p_h, p_j are estimated per paired draw (the board is that draw's battles) and averaged over draws."""
import os, sys
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, "/hutian/repo"); sys.path.insert(0, "/hutian/repo/scripts")
import numpy as np, pandas as pd
from multiprocessing import Pool
from lbstab import data, analysis, bt
from run_paired import JUDGES, SEED0, load_judge

R = "/hutian/repo/results"
B_FULL, B_GRID = 400, 100
PJ = JUDGES[0]


def top_dist(ds, B, rng):
    beta, _ = bt.fit(ds.design, ds.counts())
    m = ds.design.m
    full = ds.items[int(np.argmax(beta[:m]))]
    bs = analysis.boot_betas(ds, B, "cluster", rng, beta)
    tops = np.argmax(bs[:, :m], 1)
    p = pd.Series([ds.items[i] for i in tops]).value_counts(normalize=True)
    return full, p


def dot(p, q):
    return float(sum(p[k] * q.get(k, 0.0) for k in p.index))


def full_task(j):
    raw = load_judge(j)
    a, b, yh, yj, cl, items = raw
    rng = np.random.default_rng(SEED0 + 555 + JUDGES.index(j))
    dh = data.build("h", a, b, yh, cl, items_all=items); dj = data.build("j", a, b, yj, cl, items_all=items)
    fh, ph = top_dist(dh, B_FULL, rng); fj, pj = top_dist(dj, B_FULL, rng)
    return dict(judge=j, setting="64 models, 49,938 battles, prompt bootstrap", top_full_human=fh, top_full_judge=fj,
                p_top_human=ph.round(3).to_dict(), p_top_judge=pj.round(3).to_dict(),
                hh_indep=float((ph ** 2).sum()), hj_indep=dot(ph, pj), same_full_top=fh == fj)


def grid_task(task):
    m, n, rep = task
    raw = load_judge(PJ)
    a, b, yh, yj, cl0, items = raw
    seed = SEED0 + 7 * rep + 100000 * (m + 1000 * n) % 99991   # as run_paired.ar_task
    rng = np.random.default_rng(seed)
    tot = np.bincount(np.concatenate([a, b]), minlength=len(items)); pool = np.argsort(-tot)[:30]
    for _ in range(500):
        models = pool if m >= 30 else rng.choice(pool, m, replace=False)
        inm = np.zeros(len(items), bool); inm[models] = True
        cand = np.where(inm[a] & inm[b])[0]
        if len(cand) >= n:
            idx = rng.choice(cand, n, replace=False); cl = cl0[idx]
            if len(set(a[idx]) | set(b[idx])) == m:
                break
    else:
        return None
    dh = data.build("h", a[idx], b[idx], yh[idx], cl, items_all=items); dj = data.build("j", a[idx], b[idx], yj[idx], cl, items_all=items)
    r2 = np.random.default_rng(seed + 1)
    fh, ph = top_dist(dh, B_GRID, r2); fj, pj = top_dist(dj, B_GRID, r2)
    return dict(m=m, rep=rep, top_human=fh, top_judge=fj, hh_indep=float((ph ** 2).sum()), hj_indep=dot(ph, pj))


if __name__ == "__main__":
    ncpu = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    pl = pd.read_csv(f"{R}/paired_labeller.csv"); pl = pl[pl.source == "arena"]
    with Pool(ncpu) as pool:
        full = pool.map(full_task, JUDGES)
        grid = [r for r in pool.map(grid_task, [(m, n, r) for (m, n) in [(12, 2400), (30, 6000)] for r in range(1, 41)]) if r]
    rows = []
    for r in full:
        g = pl[(pl.judge == r["judge"]) & (pl.kind == "cluster bootstrap resample")]
        h = g[g.labeller == "human"].set_index("rep").top; j = g[g.labeller == "llm_judge"].set_index("rep").top
        r["draws"] = len(h); r["agree_obs"] = float((h == j.loc[h.index]).mean()); r["excess"] = r["agree_obs"] - r["hh_indep"]
        r["p_top_human"] = str(r["p_top_human"]); r["p_top_judge"] = str(r["p_top_judge"])
        rows.append(r)
    gd = pd.DataFrame(grid)
    for m, g in gd.groupby("m"):
        o = pl[(pl.judge == PJ) & (pl.kind == "grid") & (pl.m == m)]
        h = o[o.labeller == "human"].set_index("rep").top; j = o[o.labeller == "llm_judge"].set_index("rep").top
        obs = float((h.loc[g.rep.values] == j.loc[g.rep.values]).mean())
        rows.append(dict(judge=PJ, setting=f"grid m={m}, mean over {len(g)} paired draws (board = that draw's battles)", draws=len(g),
                         agree_obs=obs, hh_indep=float(g.hh_indep.mean()), hj_indep=float(g.hj_indep.mean()), excess=obs - float(g.hh_indep.mean())))
    out = pd.DataFrame(rows)
    out.to_csv(f"{R}/paired_top1_baseline.csv", index=False)
    pd.set_option("display.width", 250, "display.max_columns", 30, "display.max_colwidth", 70)
    print(out.drop(columns=["p_top_human", "p_top_judge"], errors="ignore").round(3).to_string())
