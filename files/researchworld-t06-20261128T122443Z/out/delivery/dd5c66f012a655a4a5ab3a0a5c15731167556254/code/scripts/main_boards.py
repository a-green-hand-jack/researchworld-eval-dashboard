"""Main-results boards.  usage: main_boards.py {arena|mtbench|judges <j0> <j1>|arena_sub}
Output: results/main_<group>.csv (+ _rep.npz)."""
import sys, time, glob, os, zlib
sys.path.insert(0, "code")
import numpy as np, pandas as pd
import data, analysis, bt

B = 300
JUDGES = sorted(os.path.basename(f)[:-6] for f in glob.glob(f"{data.DATA_DIR}/judges/prob-avg/*.jsonl"))


def run(bd, tag, dataset, fixed_pairs=None, s3=True, rep_boot=True, null_reps=200):
    rng = np.random.default_rng(zlib.crc32(f"main/{tag}/{bd.label}".encode()))
    t = time.time()
    df, rep = analysis.analyze_board(bd, rng, B=B, s3=s3, null_reps=null_reps, rep_boot=rep_boot, fixed_pairs=fixed_pairs)
    df["dataset"] = dataset; df["variant"] = tag
    print(bd.label, tag, round(time.time() - t), "s", flush=True)
    return df, rep


def save(dfs, reps, name):
    pd.concat(dfs).to_csv(f"results/main_{name}.csv", index=False)
    if reps:
        np.savez_compressed(f"results/main_{name}_rep.npz", **{f"{k}__{kk}": v for k, r in reps.items() for kk, v in r.items() if r is not None})


def human_pairs(bd):
    th = bt.fit(bd)
    pairs, _ = analysis.conclusion_pairs(th, bd.M)
    return pairs


def main(group, args):
    dfs, reps = [], {}
    if group == "arena":
        bd = data.arena_board()
        d, r = run(bd, "human", "Arena55k"); dfs.append(d); reps[bd.label] = r
        save(dfs, reps, "arena")
    elif group == "mtbench":
        h = data.mtbench("human"); g = data.mtbench("gpt4")
        names = sorted(set(h.model_a) | set(h.model_b))
        bh = data.mtbench_board(h, names, "mtbench_human")
        hp = human_pairs(bh)
        d, r = run(bh, "human", "MT-Bench", s3=True); dfs.append(d); reps[bh.label] = r
        # GPT-4 on all its pairs, own ranking
        bg = data.mtbench_board(g, names, "mtbench_gpt4_all")
        d, r = run(bg, "gpt4_all", "MT-Bench"); dfs.append(d); reps[bg.label] = r
        d, r = run(bg, "gpt4_all_humanpairs", "MT-Bench", fixed_pairs=hp, rep_boot=False); dfs.append(d)
        # GPT-4 verdict repeated for every human vote on the same (question, turn, model pair): identical vote multiset structure
        key = ["question_id", "turn"]
        h2 = h.copy()
        h2["pair"] = [tuple(sorted((a, b))) for a, b in zip(h2.model_a, h2.model_b)]
        g2 = g.copy(); g2["pair"] = [tuple(sorted((a, b))) for a, b in zip(g2.model_a, g2.model_b)]
        # orient gpt4 verdict to the sorted pair
        g2["ys"] = np.where(g2.model_a == g2.pair.str[0], g2.y, 1 - g2.y)
        lut = {(q, t, p): y for q, t, p, y in zip(g2.question_id, g2.turn, g2.pair, g2.ys)}
        h2["ys"] = np.where(h2.model_a == h2.pair.str[0], h2.y, 1 - h2.y)
        yg = np.array([lut.get((q, t, p), np.nan) for q, t, p in zip(h2.question_id, h2.turn, h2.pair)])
        m = ~np.isnan(yg)
        print("human votes with a GPT-4 verdict on the same (question, turn, pair):", int(m.sum()), "of", len(h2), flush=True)
        hm = h2[m].copy(); gm = h2[m].copy()
        hm["model_a"], hm["model_b"], hm["y"] = hm.pair.str[0], hm.pair.str[1], hm.ys
        gm["model_a"], gm["model_b"], gm["y"] = gm.pair.str[0], gm.pair.str[1], yg[m]
        bhm = data.mtbench_board(hm, names, "mtbench_human_matched"); bgm = data.mtbench_board(gm, names, "mtbench_gpt4_matched")
        hpm = human_pairs(bhm)
        d, r = run(bhm, "human_matched", "MT-Bench"); dfs.append(d); reps[bhm.label] = r
        d, r = run(bgm, "gpt4_matched", "MT-Bench"); dfs.append(d); reps[bgm.label] = r
        d, r = run(bgm, "gpt4_matched_humanpairs", "MT-Bench", fixed_pairs=hpm, rep_boot=False); dfs.append(d)
        save(dfs, reps, "mtbench")
    elif group == "judges":
        j0, j1 = int(args[0]), int(args[1])
        df, names, ix, y = data.arena55k()
        for j in JUDGES[j0:j1]:
            yj = data.judge_ids_labels(j, df)
            m = ~np.isnan(yj)
            rows = np.where(m)[0]
            bh = data.arena_board(df, names, ix, y, rows=rows, label="arena_human_sub")
            hp = human_pairs(bh)
            bj = data.arena_board(df, names, ix, np.where(m, yj, 0.5), rows=rows, label=f"arena_judge_{j}")
            d, r = run(bj, f"judge_{j}", "Arena-judge", s3=False); dfs.append(d); reps[bj.label] = r
            d, r = run(bj, f"judge_{j}_humanpairs", "Arena-judge", fixed_pairs=hp, s3=False, rep_boot=False); dfs.append(d)
            if j0 == 0 and j == JUDGES[j0]:
                d, r = run(bh, "human_sub", "Arena55k", s3=False); dfs.append(d); reps[bh.label] = r
            save(dfs, reps, f"judges_{j0}_{j1}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
