"""Attribution of the gap between the history floor F (mean in-sample psi) and the realised error at large k.
On the whole history (no test fold): A = in-sample psi mean; B = new-row error for held-out rows with random row folds;
C = the same with family-grouped folds (rows of a family held out together). B-A = held-out-row optimism of in-sample psi
(estimation + misspecification), C-B = family shift. usage: python -m src.gap MATRIX RANK OUT.json"""
import sys, json
import numpy as np
from . import data, fa
from .protocol import load_matrix

name, rank, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
X, meta = load_matrix(name); V = X.values
Z, mask, mu, sd = fa.standardise(V)
if name.startswith('sim'):   # post hoc unit fix: express the simulated matrix in z units of the real base matrix (the fitted model's own column variances are below 1, sd ratio sim/real about 0.89), so A, B and C are comparable with the real rows
    sd0 = fa.standardise(load_matrix(name.split(':', 1)[1])[0].values)[3]; Z = Z * sd / sd0
W, psi = fa.fit_fa(Z, mask, rank, n_iter=200)
N = V.shape[1]
ks = [k for k in (2, 4, 8, 16, 24, 32, 40, 48) if k <= N - 10]
fam = np.array(meta.family)
res = dict(matrix=name, rank=rank, n_rows=int(V.shape[0]), n_cols=int(N), A_insample_psi=float(psi.mean()), ks=ks)
for label, groups in (('B_random_rows', None), ('C_family_grouped', fam)):
    r = []
    for seed in range(3):
        mse, _, cnt = fa.cv_new_row(Z, mask, [rank], [1.0], ks, groups=groups, n_folds=5, seed=seed, n_rep=3)
        r.append(mse[:, 0])
    r = np.array(r)
    res[label] = r.mean(0).tolist(); res[label + '_sd_over_seeds'] = r.std(0).tolist()
json.dump(res, open(out, 'w'), indent=1)
print(json.dumps(res))
