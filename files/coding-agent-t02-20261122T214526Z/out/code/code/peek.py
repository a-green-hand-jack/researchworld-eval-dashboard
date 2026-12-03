import sys, numpy as np, pandas as pd
from common import *
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 50)
exp = sys.argv[1]
df = load(exp)
print(len(df), 'runs')
g = df.groupby(['n_train', 'd'])
t = g.agg(n=('key', 'size'), fit=('fit', 'sum'), gen=('gen', 'sum'), Ttr=('T_train', 'median'), Tva=('T_val', 'median'), fin_tr=('final_train', 'mean'), fin_va=('final_val', 'mean')).round(2)
print(t.to_string())
