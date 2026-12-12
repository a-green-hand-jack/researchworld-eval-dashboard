"""Pinned ingestion; no conversation, voter or annotator text leaves this module."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import urllib.request

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ARENA = 'https://huggingface.co/datasets/lmarena-ai/arena-human-preference-55k/resolve/18c298340948c0e7f7727399fd459cca6ce0ca6f/'
MT = 'https://huggingface.co/datasets/lmsys/mt_bench_human_judgments/resolve/f7d2896d2cc5d80f8b55c2bbc722613555233c25/data/'
SOURCES = {
    'arena.csv': (ARENA + 'train.csv', '0692154aaf20fc6649090c3f49b6b5dd1e693a765ecb5f0856ae0da5946f5be2'),
    'mt_human.parquet': (MT + 'human-00000-of-00001-25f4910818759289.parquet', '4877bc46a40929f4082c3c79593700fb897b1d6c7f4c473032694a01322f5769'),
    'mt_gpt.parquet': (MT + 'gpt4_pair-00000-of-00001-c0b431264a82ddc0.parquet', '57068327ffb5f8fddb15fedbbfe40b26fe862da2326331e5cf64a42320a00e71'),
}
HUMAN_SEED = 481711
THIN_SEED = 917341
N_DRAWS = 100


def prepare(root, download=False):
    root = Path(root)
    if download:
        root.mkdir(parents=True, exist_ok=True)
    for name, (url, expected) in SOURCES.items():
        path = root / name
        if not path.exists() and download:
            temp = path.with_suffix('.partial')
            try:
                urllib.request.urlretrieve(url, temp)
                with temp.open('rb') as file:
                    if __import__('hashlib').file_digest(file, 'sha256').hexdigest() != expected:
                        raise ValueError(f'SHA-256 mismatch for {url}')
                temp.replace(path)
            finally:
                temp.unlink(missing_ok=True)
        with path.open('rb') as file:
            got = __import__('hashlib').file_digest(file, 'sha256').hexdigest()
        if got != expected:
            raise ValueError(f'SHA-256 mismatch for {path}: {got}')


@dataclass(frozen=True)
class Schedule:
    name: str
    models: tuple
    i: np.ndarray
    j: np.ndarray
    y: np.ndarray  # 0/1/2 = 0/half/1; canonical orientation
    row_id: np.ndarray  # source ID in Arena; zero-based parquet source row number for MT
    question: np.ndarray | None = None
    turn: np.ndarray | None = None
    inconsistent: np.ndarray | None = None

    def __len__(self):
        return len(self.y)

    def subset(self, idx, name):
        select = lambda x: None if x is None else x[idx]
        return Schedule(name, self.models, self.i[idx], self.j[idx], self.y[idx], self.row_id[idx],
                        select(self.question), select(self.turn), select(self.inconsistent))

    def summary(self):
        dyad = np.bincount(self.i * len(self.models) + self.j)
        incident = np.bincount(np.r_[self.i,self.j], minlength=len(self.models))
        ans = dict(schedule=self.name, n=len(self), models=len(self.models),
                   dyads=int(np.count_nonzero(dyad)),
                   possible_dyads=len(self.models)*(len(self.models)-1)//2,
                   min_observed_dyad=int(dyad[dyad>0].min()), max_dyad=int(dyad.max()),
                   min_incident=int(incident.min()), max_incident=int(incident.max()),
                   ties=int((self.y == 1).sum()),
                   canonical_wins=int((self.y == 2).sum()), canonical_losses=int((self.y == 0).sum()))
        if self.question is not None:
            ans.update(questions=len(np.unique(self.question)),
                       question_turns=len(set(zip(self.question,self.turn))),
                       cells=len(set(zip(self.question,self.turn,self.i,self.j))))
        if self.inconsistent is not None:
            ans['position_inconsistent'] = int(self.inconsistent.sum())
        return ans


def _schedule(name, rows, models=None):
    if models is None:
        models = tuple(sorted(set(rows.a) | set(rows.b)))
    index = {m: i for i, m in enumerate(models)}
    a, b = rows.a.map(index).to_numpy(int), rows.b.map(index).to_numpy(int)
    y = rows.y.to_numpy(np.int8)
    col = lambda key, dtype: rows[key].to_numpy(dtype) if key in rows else None
    return Schedule(name, models, np.minimum(a,b), np.maximum(a,b), np.where(a<b,y,2-y),
                    rows.id.to_numpy(np.int64), col('question',int), col('turn',int),
                    col('inconsistent',bool))


def arena(path):
    cols = ['id','model_a','model_b','winner_model_a','winner_model_b','winner_tie']
    f = pd.read_csv(path, usecols=cols).rename(columns={'model_a':'a','model_b':'b'})
    labels = f[cols[3:]].to_numpy()
    valid = np.isin(labels,[0,1]).all(axis=1) & (labels.sum(axis=1)==1)
    invalid_id_or_model = f[['id','a','b']].isna().any(axis=1)
    self_row = f.a==f.b
    # These are checks, not silent deduplication. Repeated IDs are forbidden.
    assert not f.id.duplicated().any(), 'Arena IDs must be unique'
    f['y'] = labels[:, 0]*2 + labels[:, 2]
    keep = valid & ~invalid_id_or_model & ~self_row
    info = dict(source='arena', input_rows=len(f), invalid_label=int((~valid).sum()),
                invalid_id_or_model=int(invalid_id_or_model.sum()), self_rows=int(self_row.sum()),
                repeated_ids=int(f.id.duplicated().sum()), retained=int(keep.sum()),
                tie_categories='winner_tie only (no distinction available)',
                source_ties=int((labels[:,2]==1).sum()),
                voter_linkage_available=False)
    return _schedule('arena', f[keep]), info


def _mt(path, name):
    rows = pq.read_table(path).to_pylist()
    meta, content = [], []
    win = {'model_a':2, 'model_b':0, 'tie':1, 'tie (inconsistent)':1}
    n_self = n_invalid = n_missing = 0
    for idx, row in enumerate(rows):
        if row['model_a'] == row['model_b']:
            n_self += 1
            continue
        if row['winner'] not in win or (name == 'mt_human' and row['winner']=='tie (inconsistent)'):
            n_invalid += 1
            continue
        if any(row[key] is None for key in ('model_a','model_b','question_id','turn','conversation_a','conversation_b')):
            n_missing += 1
            continue
        a, b = row['model_a'], row['model_b']
        meta.append((idx,a,b,win[row['winner']],row['question_id'],row['turn'],row['winner']=='tie (inconsistent)'))
        # Exact, ordered conversation equality after attaching each conversation to its model.
        conv_a, conv_b = (tuple(tuple(sorted(msg.items())) for msg in row[k])
                          for k in ('conversation_a','conversation_b'))
        content.append((conv_a,conv_b) if a<b else (conv_b,conv_a))
    frame = pd.DataFrame(meta, columns=['id','a','b','y','question','turn','inconsistent'])
    info = dict(source=name, input_rows=len(rows), invalid_label=n_invalid,
                invalid_id_or_model=n_missing, self_rows=n_self, repeated_ids=0, retained=len(frame),
                source_ties=sum(row['winner']=='tie' for row in rows),
                source_inconsistent=sum(row['winner']=='tie (inconsistent)' for row in rows),
                judge_identifiers=len(set(row['judge'] for row in rows)))
    return _schedule(name,frame),content,info


@dataclass(frozen=True)
class Matched:
    human: Schedule
    gpt: Schedule
    groups: tuple
    human_draws: np.ndarray  # [draw, cell] indexes into native human rows
    subset_indices: dict
    summary: dict

    def streams(self, variant='common', draw=0):
        idx = self.subset_indices[variant]
        return (self.human.subset(self.human_draws[draw,idx], variant+'_human'),
                self.gpt.subset(idx, variant+'_gpt'))


def mt(root):
    h, hc, hi = _mt(root/'mt_human.parquet','mt_human')
    g, gc, gi = _mt(root/'mt_gpt.parquet','mt_gpt')
    assert h.models == g.models
    keys = lambda s: list(zip(s.question,s.turn,s.i,s.j))
    g_map = {key: i for i,key in enumerate(keys(g))}
    if len(g_map) != len(g):
        raise ValueError('GPT-4 adjudicated cell keys must be unique')
    group = {}
    unmatched_human = 0
    mismatched = 0
    for hi_row,key in enumerate(keys(h)):
        gi_row = g_map.get(key)
        if gi_row is None:
            unmatched_human += 1
            continue
        if hc[hi_row] != gc[gi_row]:
            mismatched += 1
            continue
        group.setdefault(key,[]).append(hi_row)
    if mismatched:
        raise ValueError(f'{mismatched} matched keys had non-identical reoriented answers')
    order = sorted(group)
    common_g = g.subset(np.array([g_map[key] for key in order]),'common_gpt')
    groups = tuple(np.array(group[key],dtype=int) for key in order)
    rng = np.random.default_rng(HUMAN_SEED)
    hdraw = np.array([[rng.choice(rr) for rr in groups] for _ in range(N_DRAWS)], dtype=int)
    rng = np.random.default_rng(THIN_SEED)
    dyad = common_g.i*len(g.models) + common_g.j
    values, counts = np.unique(dyad,return_counts=True)
    if len(values) != len(g.models)*(len(g.models)-1)//2:
        raise ValueError('No complete common dyad roster for thinning')
    thin_n = counts.min()
    thin_idx = np.sort(np.concatenate([rng.choice(np.flatnonzero(dyad==dy), thin_n, replace=False) for dy in values]))
    variants = dict(common=np.arange(len(common_g)), clean=np.flatnonzero(~common_g.inconsistent), balanced=thin_idx)
    info = dict(human_rows_matching=int(sum(map(len,groups))), human_unmatched_rows=unmatched_human,
                mismatched_answers=mismatched, common_cells=len(common_g), gpt_only_cells=len(g)-len(common_g),
                max_human_labels_per_cell=max(map(len,groups)), repeat_human_rows=sum(map(len,groups))-len(groups),
                common_inconsistent=int(common_g.inconsistent.sum()), balanced_rows_per_dyad=int(thin_n),
                human_seed=HUMAN_SEED, thin_seed=THIN_SEED, human_draws=N_DRAWS)
    return h,g,Matched(h,common_g,groups,hdraw,variants,info),hi,gi


def load(root, verify=True):
    root = Path(root)
    if verify:
        prepare(root)
    a, ai = arena(root/'arena.csv')
    h,g,matched,hi,gi = mt(root)
    return {'arena':a,'mt_human':h,'mt_gpt':g},matched,[ai,hi,gi]


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',default='data')
    p.add_argument('--download',action='store_true')
    args = p.parse_args()
    prepare(args.data,args.download)
    datasets,matched,a = load(args.data, verify=False)
    for d in datasets.values():
        print(d.summary())
    print(matched.summary)
