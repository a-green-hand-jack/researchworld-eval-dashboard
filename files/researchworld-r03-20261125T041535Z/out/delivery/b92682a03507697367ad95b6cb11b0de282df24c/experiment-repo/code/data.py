"""Dataset loading and the fixed protocol objects (pool P, target folds, groups). Everything here depends on coverage / names / dates only, never on scores
(except the 'topq' split, which is defined on the outcome by design)."""
import re, json, numpy as np, pandas as pd
DER = '/hutian/data/derived'
TFOLDS = 5

def mteb_block(M, mmin=60, min_rows=10):
    """Deterministic greedy bi-clique: tasks covered by >= mmin models; repeatedly drop the model/task with the largest relative missingness until complete."""
    c0 = np.where(M.sum(0) >= mmin)[0]; r0 = np.where(M[:, c0].sum(1) >= min_rows)[0]
    rows, cols = r0, c0
    while True:
        sub = M[np.ix_(rows, cols)]
        if sub.all(): return rows, cols
        mr = (~sub).sum(1); mc = (~sub).sum(0)
        if len(rows) <= mmin: cols = np.delete(cols, np.argmax(mc))
        elif mr.max() / len(cols) > mc.max() / len(rows): rows = np.delete(rows, np.argmax(mr))
        else: cols = np.delete(cols, np.argmax(mc))

def mteb_category(t):
    for pat, c in [('Classification', 'cls'), ('Clustering', 'clu'), ('Retrieval|QA|CUR|Quora|MIRACL|TREC|Touche|NFCorpus|SCIDOCS|SciFact|FEVER|MSMARCO|HotpotQA|NQ|ArguAna|FiQA|DBPedia|Code|Legal|Reasoning|Instruction|AILA|Belebele|Wiki|TempReason|Statcan|BrightRetrieval|Dalaj', 'ret'),
                   ('STS|SICK|BIOSSES|Sts', 'sts'), ('Bitext|Tatoeba|Flores|BUCC|NTREX|Dialect|Lince|Summarization', 'bit'), ('Rerank|Reranking|DupQuestions', 'rer'), ('PairClass|PC$|Pc$|Duplicate|SemEval|URLCorpus|Opus|Sprint', 'pair')]:
        if re.search(pat, t): return c
    return 'other'

def load_mteb(rule='A', mmin=60, min_obs=40):
    A = pd.read_parquet(f'{DER}/mteb_{rule}.parquet'); meta = pd.read_parquet(f'{DER}/mteb_meta.parquet')
    A0 = pd.read_parquet(f'{DER}/mteb_A.parquet')
    rows, cols = mteb_block(A0.notna().values, mmin)            # block defined on coverage of rule A (identical coverage in B)
    tasks = list(A.columns[cols]); X = A[tasks]
    X = X[X.notna().sum(axis=1) >= min_obs]
    org = np.array([m.split('__')[0] for m in X.index])
    date = pd.to_datetime(meta.reindex(X.index)['release_date'], errors='coerce')
    cat = np.array([mteb_category(t) for t in tasks])
    train_ds = meta.reindex(X.index)['training_datasets']
    return dict(X=X.values.astype(float), names=list(X.index), cols=tasks, org=org, date=date.values, cat=cat, train_ds=train_ds.values, kind='mteb')

def load_ollb(min_obs=30):
    S = pd.read_parquet(f'{DER}/ollb1_score.parquet'); meta = pd.read_parquet(f'{DER}/ollb1_meta.parquet')
    E = pd.read_parquet(f'{DER}/ollb1_stderr.parquet'); nq = pd.read_parquet(f'{DER}/ollb1_nq.parquet').nq
    keep = S.notna().sum(axis=1) >= min_obs
    S = S[keep]; E = E[keep]
    comp = S.notna().all(axis=1)
    dup = S.round(8).duplicated(keep='first') & comp                    # exact duplicate complete rows (same scores): keep first
    S = S[~dup]; E = E[~dup]
    cols = list(S.columns)
    org = np.array([m.split('/')[0] for m in S.index])
    date = pd.to_datetime(meta.loc[S.index, 'ts'].str.replace(r'T(\d\d)-(\d\d)-(\d\d)', r'T\1:\2:\3', regex=True), errors='coerce').values
    def grp(c): return 'arc' if 'arc' in c else 'hellaswag' if 'hellaswag' in c else 'truthfulqa' if 'truthful' in c else 'winogrande' if 'winogrande' in c else 'gsm8k' if 'gsm8k' in c else 'mmlu'
    cat = np.array([grp(c) for c in cols])
    return dict(X=S.values.astype(float), SE=E.values.astype(float), names=list(S.index), cols=cols, org=org, date=date, cat=cat, nq=nq.reindex(cols).values, kind='ollb', n_dup=int(dup.sum()))

def target_folds(cat, seed=2024, n=TFOLDS):
    """Fixed, score-free partition of P into n target folds, stratified by category (round-robin over a shuffled order inside each category)."""
    rng = np.random.default_rng(seed); folds = [[] for _ in range(n)]; off = 0
    for c in sorted(set(cat)):
        idx = list(np.where(cat == c)[0]); rng.shuffle(idx)
        for i, j in enumerate(idx): folds[(off + i) % n].append(int(j))
        off += len(idx)
    return [sorted(f) for f in folds]

def group_folds(orgs_unique, n, seed):
    rng = np.random.default_rng(seed); perm = rng.permutation(len(orgs_unique))
    return [sorted(orgs_unique[perm[i::n]]) for i in range(n)]
