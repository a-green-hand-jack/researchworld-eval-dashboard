"""Paired bootstrap of the decomposition log k = log tau_IJ + log z_IJ + 1/2 log N_eff for two vote sets on IDENTICAL votes
(same rows, different verdicts): Arena-55k human vs one LLM judge; MT-Bench expert human vs GPT-4 on the same (question, turn, pair).
Each replicate resamples votes (naive, with replacement, the same indices for both sides) and refits both sides; the conclusion is
the pair (r, r+1) of the HUMAN full-sample ranking (identity fixed), oriented on each side and replicate so that its gap is >= 0.
z_IJ = gap / SD_IJ (first-order, no bootstrap SD), so every term is defined per replicate.  First-order budgets (removal / flip).
usage: paired_ci.py arena <j0> <j1> [B] | mtbench [B]     -> results/paired_<tag>.csv  (one row per judge/side/replicate/r/perturbation)"""
import sys, glob, os, zlib, time
sys.path.insert(0, "code")
import numpy as np, pandas as pd
import data, bt, analysis

JUDGES = sorted(os.path.basename(f)[:-6] for f in glob.glob(f"{data.DATA_DIR}/judges/prob-avg/*.jsonl"))


def side_rows(bd, th, nb, pairs, pert_rows, meta):
    bb = bd.with_counts(nb)
    _, H, _ = bt.grad_hess(bb, nb, th)
    Hinv = np.linalg.inv(H)
    out = []
    for r, a, b in pairs:
        cv = bt.contrast(bd, a, b)
        gap = float(cv @ th)
        if gap < 0:
            cv, gap = -cv, -gap
        rr, rf, _ = bt.influences(bb, nb, th, cv, Hinv)
        for mode, rv in (("removal", rr), ("flip", rf)):
            k_int, k_frac, _ = bt.first_order_k(rv, nb, gap)
            neff, sd = bt.n_eff_sd(rv, nb)
            out.append(dict(meta, r=r + 1, perturbation=mode, gap=gap, k_first=k_frac, n_eff=neff, sd_ij=sd,
                            log_k=np.log(k_frac), log_z=np.log(gap / sd), half_log_neff=0.5 * np.log(neff),
                            log_tau=np.log(k_frac / ((gap / sd) * np.sqrt(neff)))))
    return out


def run_pair(bh, bj, dataset, name, B, rows):
    th_h, th_j = bt.fit(bh), bt.fit(bj)
    pairs, _ = analysis.conclusion_pairs(th_h, bh.M)
    rng = np.random.default_rng(zlib.crc32(f"paired/{name}".encode()))
    N = len(bh.cls)
    t = time.time()
    # full sample (rep = -1)
    rows += side_rows(bh, th_h, bh.n, pairs, None, dict(dataset=dataset, unit=name, side="human", rep=-1))
    rows += side_rows(bj, th_j, bj.n, pairs, None, dict(dataset=dataset, unit=name, side="judge", rep=-1))
    for i in range(B):
        idx = rng.integers(0, N, N)
        nh = np.bincount(bh.cls[idx], minlength=3 * bh.P).astype(float)
        nj = np.bincount(bj.cls[idx], minlength=3 * bj.P).astype(float)
        rows += side_rows(bh, bt.fit(bh, nh, th_h, tol=1e-9), nh, pairs, None, dict(dataset=dataset, unit=name, side="human", rep=i))
        rows += side_rows(bj, bt.fit(bj, nj, th_j, tol=1e-9), nj, pairs, None, dict(dataset=dataset, unit=name, side="judge", rep=i))
    print(name, round(time.time() - t), "s", flush=True)


if __name__ == "__main__":
    which = sys.argv[1]
    rows = []
    if which == "arena":
        j0, j1 = int(sys.argv[2]), int(sys.argv[3]); B = int(sys.argv[4]) if len(sys.argv) > 4 else 200
        df, names, ix, y = data.arena55k()
        for j in JUDGES[j0:j1]:
            yj = data.judge_ids_labels(j, df)
            rr = np.where(~np.isnan(yj))[0]
            bh = data.arena_board(df, names, ix, y, rows=rr, label="arena_human_sub")
            bj = data.arena_board(df, names, ix, np.where(np.isnan(yj), 0.5, yj), rows=rr, label=f"arena_judge_{j}")
            run_pair(bh, bj, "Arena55k-judges", j, B, rows)
            pd.DataFrame(rows).to_csv(f"results/paired_arena_{j0}_{j1}.csv.gz", index=False, float_format="%.7g")
    else:
        B = int(sys.argv[2]) if len(sys.argv) > 2 else 200
        h = data.mtbench("human"); g = data.mtbench("gpt4")
        names = sorted(set(h.model_a) | set(h.model_b))
        h2 = h.copy(); h2["pair"] = [tuple(sorted((a, b))) for a, b in zip(h2.model_a, h2.model_b)]
        g2 = g.copy(); g2["pair"] = [tuple(sorted((a, b))) for a, b in zip(g2.model_a, g2.model_b)]
        g2["ys"] = np.where(g2.model_a == g2.pair.str[0], g2.y, 1 - g2.y)
        lut = {(q, t, p): v for q, t, p, v in zip(g2.question_id, g2.turn, g2.pair, g2.ys)}
        h2["ys"] = np.where(h2.model_a == h2.pair.str[0], h2.y, 1 - h2.y)
        yg = np.array([lut.get((q, t, p), np.nan) for q, t, p in zip(h2.question_id, h2.turn, h2.pair)])
        m = ~np.isnan(yg)
        hm, gm = h2[m].copy(), h2[m].copy()
        for d_, yy in ((hm, hm.ys.values), (gm, yg[m])):
            d_["model_a"], d_["model_b"], d_["y"] = d_.pair.str[0], d_.pair.str[1], yy
        run_pair(data.mtbench_board(hm, names, "mtbench_human_matched"), data.mtbench_board(gm, names, "mtbench_gpt4_matched"),
                 "MT-Bench", "mtbench_human_vs_gpt4", B, rows)
        pd.DataFrame(rows).to_csv("results/paired_mtbench.csv", index=False)
