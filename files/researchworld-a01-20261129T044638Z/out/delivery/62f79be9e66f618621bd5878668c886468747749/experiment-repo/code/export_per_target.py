"""Per-target prices at free caps, one row per board x mode x rule x target (official ranks 2..30; HELM common mode 11..30).  Usage: export_per_target.py E1DIR OUTCSV
Columns: K_free (fewest tasks), depth_free (least total points), Bstar (minimum feasible per-task cap, points), depth_uniform (uniform-boost depth), status (opt = proven within the MILP gap)."""
import sys, glob, pandas as pd
D = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{sys.argv[1]}/e1_*_*_*.csv"))], ignore_index=True)
D = D[(D.official_rank >= 2) & (D.official_rank <= 30)]
D = D[~((D.board == "helm") & (D["mode"] == "common") & (D.official_rank <= 10))]      # HELM common mode: the top 10 are the fixed incumbents
D[["board", "mode", "rule", "target", "official_rank", "official_score", "first_now", "K_free", "depth_free", "Bstar", "depth_uniform", "status"]].sort_values(["board", "mode", "rule", "official_rank"]).to_csv(sys.argv[2], index=False)
print(len(D), D.groupby(["board", "mode"]).target.nunique().to_dict())
