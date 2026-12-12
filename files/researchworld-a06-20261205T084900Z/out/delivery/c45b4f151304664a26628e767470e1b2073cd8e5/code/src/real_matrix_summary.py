"""Real-arm correctness matrix summary (Tab 1): per generator the number of configs completed (K_g, the generator's K_max), the accuracy of the
configs on the whole 1000-question pool (mean, sd, min, max across configs), and the share of questions all configs of the generator get right / wrong
(questions that cannot discriminate between configs). Also the reference config Z0.  Usage: real_matrix_summary.py MATRIX_DIR OUT.csv"""
import sys, numpy as np, pandas as pd
d, out = sys.argv[1:3]
z = np.load(d + "/pool_matrix.npz", allow_pickle=True); X = z["X"]; gen = z["gen"]; rows = []
for g in ["Ti", "Tf", "P", "D"]:
    c = gen == g; A = X[:, c].mean(0)
    rows.append(dict(gen=g, K_completed=int(c.sum()), n_questions=X.shape[0], acc_mean=A.mean(), acc_sd_across_configs=A.std(ddof=1), acc_min=A.min(), acc_max=A.max(),
                     share_questions_all_right=float((X[:, c].min(1) == 1).mean()), share_questions_all_wrong=float((X[:, c].max(1) == 0).mean()),
                     share_questions_discriminating=float(((X[:, c].min(1) == 0) & (X[:, c].max(1) == 1)).mean())))
ref = int(z["ref"])
rows.append(dict(gen="Z0(reference)", K_completed=1, n_questions=X.shape[0], acc_mean=X[:, ref].mean()))
pd.DataFrame(rows).to_csv(out, index=False); print(pd.DataFrame(rows).round(3).to_string())
