"""Tier 2: addition budgets (offline, on the logs; an analysis tool, not a recipe).  Admissible pool: any vote on a pair that occurs in
the logged data (any outcome); budget = number of ADDED votes (greedy, exact refit, refit-verified witness) that reverses the conclusion.
Reported next to the removal budget of the same conclusion and the share of the target's logged traffic that the budget represents.
usage: tier2_add.py {arena|mtbench|nba|m30}"""
import sys, zlib
sys.path.insert(0, "code"); sys.path.insert(0, "code/scripts")
import numpy as np, pandas as pd
import bt, flip, data, analysis
import q3_boards as q


def add_rows(bd, tag, dataset):
    th = bt.fit(bd)
    pairs, fam = analysis.conclusion_pairs(th, bd.M)
    rows = []
    for r, a, b in pairs:
        g = flip.greedy(bd, th, a, b, "add", eta=0.0)
        gr = flip.greedy(bd, th, a, b, "remove")
        n_a = float(sum(bd.n[3 * p:3 * p + 3].sum() for p in np.where(bd.D[:, a] != 0)[0]))
        n_b = float(sum(bd.n[3 * p:3 * p + 3].sum() for p in np.where(bd.D[:, b] != 0)[0]))
        valid = flip.witness_ok(bd, g["x"], a, b, "add") if g["ok"] else False
        # where the added votes go: on the (a,b) pair itself, or on other pairs
        cls = np.where(g["x"] > 0)[0]
        share_ab = float(sum(g["x"][c] for c in cls if bd.D[c // 3, a] != 0 and bd.D[c // 3, b] != 0) / max(g["k"], 1)) if g["ok"] else np.nan
        rows.append(dict(board=bd.label, dataset=dataset, variant=tag, r=r + 1, family=fam[r], a=bd.names[a], b=bd.names[b], N=bd.N,
                         k_add=g["k"], k_add_valid=valid, k_rem=gr["k"], k_add_over_na=g["k"] / n_a, k_add_over_nb=g["k"] / n_b,
                         share_added_on_ab_pair=share_ab))
        print(rows[-1]["board"], r + 1, rows[-1]["k_add"], rows[-1]["k_rem"], flush=True)
    return rows


if __name__ == "__main__":
    which = sys.argv[1]
    rows = []
    if which == "arena":
        rows += add_rows(data.arena_board(), "human", "Arena55k")
    elif which == "mtbench":
        h = data.mtbench("human"); g = data.mtbench("gpt4"); names = sorted(set(h.model_a) | set(h.model_b))
        rows += add_rows(data.mtbench_board(h, names, "mtbench_human"), "human", "MT-Bench")
        rows += add_rows(data.mtbench_board(g, names, "mtbench_gpt4_all"), "gpt4_all", "MT-Bench")
    elif which == "nba":
        for yr, bd in data.nba_seasons().items():
            if yr >= 1980:
                rows += add_rows(bd, "season", "NBA")
    elif which == "m30":
        df, names, ix, y, halves = q.arena_halves()
        for bd in q.arena_m30_boards(df, names, ix, y, halves["B"], "B", q.SPLIT_SEED + 1):
            rows += add_rows(bd, "M30", "ArenaM30")
    pd.DataFrame(rows).to_csv(f"results/tier2_add_{which}.csv", index=False)
