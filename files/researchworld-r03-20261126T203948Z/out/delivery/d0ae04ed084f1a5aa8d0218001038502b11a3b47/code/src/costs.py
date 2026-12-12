"""Column cost proxies (cost-aware selection). MTEB: eval-split num_samples from mteb 2.x descriptive statistics (data/mteb_task_cost.csv; corpus included for retrieval);
HELM MMLU: number of test questions of the subject in cais/mmlu (data/mmlu_test_counts.json). Proxies for run cost, stated as such; returned as a float array aligned with cols."""
import os, json
import numpy as np, pandas as pd
D = os.path.join(os.path.dirname(__file__), '..', 'data')


def column_cost(matrix, cols):
    base = matrix.split(':')[-1]
    if base.startswith('helm'):
        c = json.load(open(os.path.join(D, 'mmlu_test_counts.json')))
        return np.array([c[x.lower().replace(' ', '_')] for x in cols], float)
    t = pd.read_csv(os.path.join(D, 'mteb_task_cost.csv')).set_index('task').cost_samples
    return t.reindex(cols).values.astype(float)
