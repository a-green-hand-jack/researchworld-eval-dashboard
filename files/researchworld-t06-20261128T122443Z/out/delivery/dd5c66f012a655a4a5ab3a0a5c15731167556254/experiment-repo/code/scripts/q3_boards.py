"""Q3 boards.  mode pilot: NBA 1947-1979 + Arena half A; mode test: NBA 1980-2015 + Arena half B.
Writes results/q3_{mode}_boards.csv (one row per board x conclusion) and results/q3_{mode}_rep.npz."""
import sys, time, zlib
sys.path.insert(0, "code")
import numpy as np, pandas as pd
import data, analysis, bt

SPLIT_SEED = 20261128
CHUNK = 1230


def arena_halves():
    df, names, ix, y = data.arena55k()
    rng = np.random.default_rng(SPLIT_SEED)
    perm = rng.permutation(len(df))
    h = len(df) // 2
    return df, names, ix, y, {"A": perm[:h], "B": perm[h:]}


def arena_m30_boards(df, names, ix, y, rows, tag, seed):
    sub = df.iloc[rows]
    cnt = pd.concat([sub.model_a, sub.model_b]).value_counts()
    top = list(cnt.index[:30])
    keep = sub.model_a.isin(top).values & sub.model_b.isin(top).values
    rows2 = rows[keep]
    rng = np.random.default_rng(seed)
    rows2 = rows2[rng.permutation(len(rows2))]
    nchunk = len(rows2) // CHUNK
    boards = []
    for c in range(nchunk):
        rr = rows2[c * CHUNK:(c + 1) * CHUNK]
        nm = sorted(top)
        jx = {m: i for i, m in enumerate(nm)}
        s = df.iloc[rr]
        boards.append(data.build_board(s.model_a.map(jx).values, s.model_b.map(jx).values, y[rr], cluster=s.prompt.values, names=nm, label=f"arenaM30_{tag}{c}"))
    return boards


def arena_b5_boards(df, names, ix, y, rows, tag, seed):
    rng = np.random.default_rng(seed)
    rows = rows[rng.permutation(len(rows))]
    return [data.arena_board(df, names, ix, y, rows=blk, label=f"arenaB5_{tag}{i}") for i, blk in enumerate(np.array_split(rows, 5))]


def main(mode, B=300):
    t0 = time.time()
    out, reps = [], {}
    seasons = data.nba_seasons()
    yrs = [y for y in seasons if (y <= 1979 if mode == "pilot" else y >= 1980)]
    half = "A" if mode == "pilot" else "B"
    df, names, ix, y, halves = arena_halves()
    boards = [(seasons[yr], "NBA") for yr in yrs]
    boards += [(b, "ArenaM30") for b in arena_m30_boards(df, names, ix, y, halves[half], half, SPLIT_SEED + 1)]
    boards += [(b, "ArenaB5") for b in arena_b5_boards(df, names, ix, y, halves[half], half, SPLIT_SEED + 2)]
    print(mode, len(boards), "boards", {d: sum(1 for _, x in boards if x == d) for d in ("NBA", "ArenaM30", "ArenaB5")}, flush=True)
    for i, (bd, dset) in enumerate(boards):
        rng = np.random.default_rng(zlib.crc32(f'{mode}/{bd.label}'.encode()))
        rep_boot = dset != "ArenaB5" or True
        df_b, rep = analysis.analyze_board(bd, rng, B=B, s3=False, null_reps=0, rep_boot=rep_boot)
        df_b["dataset"] = dset
        out.append(df_b)
        if rep is not None:
            reps[bd.label] = rep
        print(i, bd.label, round(time.time() - t0), "s", flush=True)
        pd.concat(out).to_csv(f"results/q3_{mode}_boards.csv", index=False)
    np.savez_compressed(f"results/q3_{mode}_rep.npz", **{f"{k}__{kk}": v for k, r in reps.items() for kk, v in r.items()})


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 300)
