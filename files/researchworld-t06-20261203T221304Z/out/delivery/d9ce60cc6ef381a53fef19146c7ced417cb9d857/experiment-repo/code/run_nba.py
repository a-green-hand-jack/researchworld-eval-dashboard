"""NBA regular seasons: per-season leaderboard, all pairs among the top 12 teams. usage: run_nba.py OUTDIR first last"""
import sys, os
import pandas as pd
import run_claims as rc
out, a, b = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
os.makedirs(out, exist_ok=True)
for y in range(a, b + 1):
    f = f"{out}/nba_{y}.csv"
    if os.path.exists(f):
        continue
    df = rc.run_dataset(f"nba_{y}", "all12", "remove,flip_pooled,flip_swap", "vote", 0, 200, 1)
    df.to_csv(f, index=False)
    print("season", y, len(df), flush=True)
