"""Data audit: shapes, filters, model-list alignment. Usage: python -I scripts/00_audit.py DATA_DIR OUT_CSV"""
import sys, os, joblib, numpy as np, pandas as pd
D = sys.argv[1]; OUT = sys.argv[2]
BENCH = ["arc_challenge","bbh","gpqa","ifeval","mmlu_pro","musr","openllm_math",
         "commonsense","gsm","legalbench","math","med_qa","mmlu"]
rows = []
for b in BENCH:
    X = np.asarray(joblib.load(f"{D}/scores/{b}.jbl")).astype(np.float32)
    acc = X.mean(1)
    keep = acc > 1e-8
    ml = None
    p = f"{D}/scores/{b}_models.jbl"
    if os.path.exists(p): ml = joblib.load(p)
    rows.append(dict(bench=b, raw_models=X.shape[0], N=X.shape[1], n_allzero=int((~keep).sum()),
        models_list_len=None if ml is None else len(ml), mean_acc=float(acc[keep].mean()),
        min_acc=float(acc[keep].min()), max_acc=float(acc[keep].max()),
        item_always_right=int((X[keep].mean(0)==1).sum()), item_always_wrong=int((X[keep].mean(0)==0).sum()),
        dup_models=None if ml is None else len(ml)-len(set(ml))))
df = pd.DataFrame(rows); pd.set_option("display.width",250); print(df.to_string())
df.to_csv(OUT, index=False)
