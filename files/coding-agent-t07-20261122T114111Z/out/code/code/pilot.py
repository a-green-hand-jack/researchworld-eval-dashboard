import os, sys, time
os.environ["OMP_NUM_THREADS"]="1"
sys.path.insert(0, "/work/code")
import bp, run_grid
import pandas as pd
b, sc = sys.argv[1], sys.argv[2]
df, info = run_grid.run_split(b, sc, 0, bp.CFG, 3)
print(info)
g = df.groupby(["n","method"])[["mae","rho","bias"]].mean().unstack(0)
pd.set_option("display.width",250); pd.set_option("display.max_rows",100)
print(g["mae"].round(4)); print(g["rho"].round(3)); print(g["bias"].round(4))
