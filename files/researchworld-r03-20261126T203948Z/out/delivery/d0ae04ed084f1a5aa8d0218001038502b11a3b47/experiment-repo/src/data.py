"""Loaders for the score matrices used in the study. All return (X, meta): X = DataFrame models x benchmarks
(NaN = missing), meta = DataFrame indexed by model with columns family, org, date (when known).
Paths are read from env HT_DATA (default /hutian/data); derived files come from extract_mteb.py."""
import os, re, json
import numpy as np, pandas as pd

DATA = os.environ.get('HT_DATA', '/hutian/data')
PROC = os.path.join(DATA, 'proc')
BENCH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'mteb_benchmarks.json')


def mteb_family(model):
    """Family stem used as the grouping unit for leave-family-out: organisation + first alphabetic token of the
    model basename (size/version suffixes dropped). 'org' is the coarser alternative."""
    org, _, base = model.partition('__')
    base = base.lower()
    base = re.sub(r'^(multilingual|bilingual|english|en|text|all)[-_]', '', base)
    tok = re.split(r'[-_.\d]', base)
    tok = [t for t in tok if t]
    return f'{org.lower()}/{tok[0] if tok else base}'


def load_mteb_long():
    L = pd.read_parquet(os.path.join(PROC, 'mteb_long.parquet'))
    mode = L.groupby('task').n_subsets.agg(lambda s: s.mode().iloc[0])
    return L[L.n_subsets == L.task.map(mode)]  # drop cells whose subset count differs from the task's modal count


def mteb_task_types():
    T = pd.concat([pd.read_parquet(os.path.join(PROC, 'mteb_tasks.parquet')),
                   pd.read_parquet(os.path.join(PROC, 'mteb_tasks_v2.parquet'))]).drop_duplicates('task').set_index('task')
    return T


def task_type(T, t):
    if t in T.index:
        return T.loc[t, 'type']
    return 'Retrieval' if t.endswith('Retrieval') else 'Other'


def mteb_meta(models):
    M = pd.read_parquet(os.path.join(PROC, 'mteb_models.parquet')).set_index('model')
    m = M.loc[models].copy()
    m['org'] = [x.partition('__')[0].lower() for x in m.index]
    m['family'] = [mteb_family(x) for x in m.index]
    m['date'] = pd.to_datetime(m['release_date'], errors='coerce')
    return m[['org', 'family', 'date', 'n_parameters']]


def complete_block(X, n_tasks, min_cov=50):
    """Greedy complete block: add tasks (among those with >= min_cov models) one at a time, each keeping the
    most models observed on every chosen task. Returns (tasks, models)."""
    obs = X.notna()
    tl = [t for t in X.columns if obs[t].sum() >= min_cov]
    alive = np.ones(len(X), bool); chosen = []
    for _ in range(n_tasks):
        cnt = [(alive & obs[t].values).sum() for t in tl]
        j = int(np.argmax(cnt)); chosen.append(tl[j]); alive &= obs[tl[j]].values; tl.pop(j)
    return chosen, list(X.index[alive])


def load_mteb(spec):
    """spec: 'block60' | 'block40' (greedy complete block over all tasks, history = all models with >=
    min_obs of the block's columns), 'eng_v2', 'eng_v1' (official benchmark task lists), 'type:<Type>:<N>'
    (greedy block inside one task type). Returns X restricted to the pool columns and models with >= 5 cells."""
    L = load_mteb_long()
    X = L.pivot_table(index='model', columns='task', values='score')
    T = mteb_task_types()
    if spec.startswith('block'):
        cols, _ = complete_block(X, int(spec[5:]))
    elif spec in ('eng_v1', 'eng_v2'):
        B = json.load(open(BENCH))
        cols = [t for t in B['MTEB(eng, v1)' if spec == 'eng_v1' else 'MTEB(eng, v2)'] if t in X.columns]
    elif spec.startswith('type:'):
        _, ty, n = spec.split(':')
        keep = [t for t in X.columns if task_type(T, t) == ty]
        cols, _ = complete_block(X[keep], int(n), min_cov=30)
    else:
        raise ValueError(spec)
    Xs = X[cols]
    Xs = Xs[Xs.notna().sum(axis=1) >= 5]
    return Xs, mteb_meta(list(Xs.index))


def helm_family(name):
    n = re.sub(r'\s*\(.*?\)', '', name).strip()
    n = re.sub(r'(?i)\b(instruct|chat|turbo|vision|preview|mini|large|small|pro|flash|haiku|sonnet|opus|lite|micro|plus|unicorn|bison)\b', '', n)
    tok = re.split(r'[\s\-]+', n.strip())
    tok = [t for t in tok if t]
    f = tok[0].lower() if tok else name.lower()
    return re.sub(r'[\d.]+$', '', f) or f


def load_helm_mmlu():
    d = json.load(open(os.path.join(DATA, 'helm', 'mmlu', 'mmlu_subjects_v1.13.0.json')))
    t = d[0]
    cols = [h['value'] for h in t['header']]
    rows = [[(c['value'] if isinstance(c, dict) else c) for c in r] for r in t['rows']]
    X = pd.DataFrame(rows, columns=cols).set_index('Model').apply(pd.to_numeric, errors='coerce') * 100
    X = X.drop(columns=[c for c in X.columns if c.startswith('MMLU All')])
    X.columns = [c.replace(' - EM', '') for c in X.columns]
    meta = pd.DataFrame({'family': [helm_family(m) for m in X.index], 'org': [helm_family(m) for m in X.index]}, index=X.index)
    meta['date'] = pd.NaT
    return X, meta


# ---- language-model matrices (Open LLM Leaderboard result files, HELM Lite run level) -----------------------------------------------
_LINEAGES = [  # (family, regex on the lowercased string); the first match wins, so specific names come first
    ('smollm', r'smollm'), ('tinyllama', r'tinyllama'), ('deepseek', r'deepseek'), ('internlm', r'internlm'), ('qwen', r'qwen|qwq'),
    ('mistral', r'mistral|mixtral|nemo-|zephyr|openhermes|hermes-2'), ('gemma', r'gemma'), ('llama', r'llama|vicuna|alpaca'),
    ('phi', r'(^|[^a-z])phi([^a-z]|$)'), ('yi', r'(^|[^a-z])yi([^a-z]|$)|(^|[^a-z])yi\d'), ('falcon', r'falcon'), ('olmo', r'olmo'),
    ('granite', r'granite'), ('stablelm', r'stablelm|stable-lm'), ('pythia', r'pythia'), ('gptneo', r'gpt-neo|gpt-j|gptj'),
    ('opt', r'(^|[^a-z])opt([^a-z]|$)'), ('bloom', r'bloom'), ('mpt', r'(^|[^a-z])mpt([^a-z]|$)'), ('solar', r'solar'), ('glm', r'glm'),
    ('baichuan', r'baichuan'), ('minicpm', r'minicpm'), ('command', r'command'), ('exaone', r'exaone'), ('nemotron', r'nemotron'),
]


def llm_lineage(fullname, base=None):
    """Lineage family of a leaderboard model: the first lineage keyword found in its declared base model (when the leaderboard gives one),
    else in its own name; models matching nothing form a family of their own submitter (the part before '/')."""
    for s in ([base] if base and base not in ('Removed', '') else []) + [fullname]:
        s = s.lower().replace(' (merge)', '')
        for fam, rx in _LINEAGES:
            if re.search(rx, s):
                return fam
    return 'org:' + fullname.split('/')[0].lower()


def _olb_meta(models, which):
    """family (lineage), org (submitter), date (leaderboard submission date; evaluation stamp when absent)."""
    C = pd.read_parquet(os.path.join(DATA, 'olb', 'train.parquet')).drop_duplicates('fullname').set_index('fullname')
    St = pd.read_parquet(os.path.join(PROC, f'olb{which}_models.parquet')).set_index('model').stamp
    base = [C['Base Model'].get(m) if m in C.index else None for m in models]
    sub = [pd.to_datetime(C['Submission Date'].get(m), errors='coerce') if m in C.index else pd.NaT for m in models]
    stamp = [pd.to_datetime(St[m][:10], errors='coerce') for m in models]
    meta = pd.DataFrame({'family': [llm_lineage(m, b) for m, b in zip(models, base)], 'org': [m.split('/')[0].lower() for m in models],
                         'date': [a if not pd.isnull(a) else b for a, b in zip(sub, stamp)]}, index=models)
    return meta


def load_olb(spec):
    """'olb2' (Open LLM Leaderboard v2 task-level, 4,508 x 40), 'olb1' (v1 task-level, 7,102 x 62), 'olb12' (models on both: 402 x 102)."""
    one = pd.read_parquet(os.path.join(PROC, 'olb1_long.parquet')).pivot(index='model', columns='task', values='score')
    two = pd.read_parquet(os.path.join(PROC, 'olb2_long.parquet')).pivot(index='model', columns='task', values='score')
    if spec == 'olb2':
        X, which = two, 2
    elif spec == 'olb1':
        X, which = one[one.notna().sum(1) >= 5], 1
    elif spec == 'olb12':
        ov = one.index.intersection(two.index)
        X = pd.concat([one.loc[ov].add_prefix('v1:'), two.loc[ov].add_prefix('v2:')], axis=1); which = 2
    else:
        raise ValueError(spec)
    return X, _olb_meta(list(X.index), which)


def load_helm_lite():
    """HELM Lite v1.13.0 run level: 91 models x 28 (sub-)scenario columns (extract_helm_lite.py)."""
    X = pd.read_csv(os.path.join(DATA, 'helm', 'lite', 'lite_fine.csv'), index_col=0)
    org = [m.split('/')[0] for m in X.index]   # vendor = family (HELM Lite names are vendor/model)
    return X, pd.DataFrame({'family': org, 'org': org, 'date': pd.NaT}, index=X.index)


def llm_column_types(spec, cols):
    """Benchmark each column belongs to (category-held-out target sets)."""
    if spec == 'lite28':
        return [c.split(':')[0] if ':' in c else c for c in cols]
    L = [pd.read_parquet(os.path.join(PROC, f'olb{w}_long.parquet')).drop_duplicates('task').set_index('task').bench for w in (1, 2)]
    out = []
    for c in cols:
        if c.startswith('v1:'): out.append('v1-' + L[0][c[3:]])
        elif c.startswith('v2:'): out.append('v2-' + L[1][c[3:]])
        else: out.append((L[0] if spec == 'olb1' else L[1])[c])
    return out


def load_synthetic(*a, **k):
    raise NotImplementedError


# the four MMLU super-categories of the original benchmark (hendrycks/test categories.py), used for category-held-out targets
_MMLU_CATS = {
    'STEM': 'abstract_algebra astronomy college_biology college_chemistry college_computer_science college_mathematics college_physics computer_security conceptual_physics electrical_engineering elementary_mathematics high_school_biology high_school_chemistry high_school_computer_science high_school_mathematics high_school_physics high_school_statistics machine_learning',
    'humanities': 'formal_logic high_school_european_history high_school_us_history high_school_world_history international_law jurisprudence logical_fallacies moral_disputes moral_scenarios philosophy prehistory professional_law world_religions',
    'social_sciences': 'econometrics high_school_geography high_school_government_and_politics high_school_macroeconomics high_school_microeconomics high_school_psychology human_sexuality professional_psychology public_relations security_studies sociology us_foreign_policy',
    'other': 'anatomy business_ethics clinical_knowledge college_medicine global_facts human_aging management marketing medical_genetics miscellaneous nutrition professional_accounting professional_medicine virology',
}


def helm_subject_types(cols):
    inv = {s: c for c, v in _MMLU_CATS.items() for s in v.split()}
    return [inv['_'.join(c.lower().split())] for c in cols]
