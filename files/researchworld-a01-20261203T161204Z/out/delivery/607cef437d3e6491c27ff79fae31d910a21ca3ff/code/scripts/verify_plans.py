"""Plan-level verification on the real boards: every returned plan must make the target first when applied to the board,
solver status must be optimal, and the two objectives must be mutually consistent
(breadth-optimal plan has no fewer volume than V*, volume-optimal plan no fewer tasks than K*).
python scripts/verify_plans.py --board helm --max-rank 10 --out results/verify_helm.csv
"""
import argparse, os, sys
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from lbinvest.common import get_board, target_order
from lbinvest.rules import RULE_NAMES, zweights, is_first
from lbinvest.solve import solve, ceilings, apply_plan

ap = argparse.ArgumentParser()
ap.add_argument("--board", required=True); ap.add_argument("--delta", type=float, default=1.0)
ap.add_argument("--topn", type=int, default=200); ap.add_argument("--max-rank", type=int, default=10)
ap.add_argument("--out", required=True)
a = ap.parse_args()
b = get_board(a.board, a.topn)
w = zweights(b.S)
rows = []
for r, m in enumerate(target_order(b.S)[1:a.max_rank]):
    U = ceilings(b.S, int(m), a.delta, b.scale_max)
    for rule in RULE_NAMES:
        pk = solve(b.S, int(m), rule, U, "breadth", w=w)
        pv = solve(b.S, int(m), rule, U, "volume", w=w)
        ok_k = is_first(rule, apply_plan(b.S, int(m), pk), int(m), w=w, tol=1e-7)
        ok_v = is_first(rule, apply_plan(b.S, int(m), pv), int(m), w=w, tol=1e-7)
        rows.append(dict(board=a.board, ref_rank=r + 2, rule=rule, breadth_plan_wins=ok_k, volume_plan_wins=ok_v,
                         status_ok=(pk.status == "ok" and pv.status == "ok"),
                         consistent=bool(pk.volume >= pv.volume - 1e-6 and pv.k >= pk.k)))
df = pd.DataFrame(rows)
df.to_csv(a.out, index=False)
print(a.board, len(df), "plans", "all wins:", bool(df.breadth_plan_wins.all() and df.volume_plan_wins.all()),
      "status ok:", bool(df.status_ok.all()), "consistent:", bool(df.consistent.all()), flush=True)
