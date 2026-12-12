"""Create score-blind randomized query files; attach gold labels only after inference."""
import argparse
import csv
import json
import struct
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

K = 16
ORDER_SEED = 781003


def ordered(data):
    cols = ['question_id','question','options','answer_index','answer','category']
    values = sorted(pq.read_table(data, columns=cols).to_pylist(), key=lambda x: x['question_id'])
    assert len({r['question_id'] for r in values}) == len(values)
    return [values[j] for j in np.random.default_rng(ORDER_SEED).permutation(len(values))]


def prepare(data, n, dest):
    rows = ordered(data)[:n]
    assert len(rows) == n
    with open(dest,'wb') as out:
        out.write(struct.pack('<4sI',b'MPQ1',n))
        for r in rows:
            options = r['options']
            assert 2 <= len(options) <= 10 and 0 <= r['answer_index'] < len(options)
            assert chr(65+r['answer_index']) == r['answer']
            q = 'Question: '+r['question']+'\nOptions:\n'+'\n'.join(
                f'{chr(65+i)}. {s}' for i,s in enumerate(options))
            assert '<|im_start|>' not in q and '<|im_end|>' not in q
            q = q.encode()
            out.write(struct.pack('<III',r['question_id'],len(options),len(q)))
            out.write(q)


def score(data, n, predictions, out):
    gold = ordered(data)[:n]
    with open(predictions) as f:
        raw = list(csv.DictReader(f))
    assert len(raw) == len(gold) == n, 'incomplete inference'
    h = np.zeros((n,K),np.uint8)
    ids = []
    cats = []
    with open(out, 'w', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['id','category','gold','choices','trie_tokens','logical_tokens']+[f'p{i}' for i in range(K)])
        for j,(r,g) in enumerate(zip(raw,gold,strict=True)):
            assert int(r['id']) == g['question_id'] and int(r['choices']) == len(g['options'])
            p = np.array([int(r[f'p{i}']) for i in range(K)], dtype=int)
            assert np.all((0<=p)&(p<len(g['options'])))
            h[j] = p == g['answer_index']
            writer.writerow([r['id'],g['category'],g['answer_index'],r['choices'],r['trie_tokens'],r['logical_tokens'],*p])
            ids.append(g['question_id'])
            cats.append(g['category'])
    return h,np.array(ids),np.array(cats)


def load(panel):
    with open(panel) as f:
        rows = list(csv.DictReader(f))
    ids = np.array([int(r['id']) for r in rows]); assert len(np.unique(ids)) == len(ids)
    p = np.array([[int(r[f'p{i}']) for i in range(K)] for r in rows]); g = np.array([int(r['gold']) for r in rows])
    c = np.array([int(r['choices']) for r in rows]); assert ((p>=0)&(p<c[:,None])).all() and ((g>=0)&(g<c)).all()
    details = dict(N=len(rows),n_categories=len(set(r['category'] for r in rows)),evals=p.size,
                   options={int(j):int(sum(c==j)) for j in np.unique(c)},
                   trie_tokens=sum(int(r['trie_tokens']) for r in rows),
                   logical_tokens=sum(int(r['logical_tokens']) for r in rows))
    return (p==g[:,None]).astype(np.int64),details

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('stage', choices=['prepare','score']); p.add_argument('data', type=Path)
    p.add_argument('n',type=int); p.add_argument('out',type=Path); p.add_argument('--predictions',type=Path)
    a = p.parse_args()
    if a.stage == 'prepare': prepare(a.data,a.n,a.out)
    else:
        score(a.data,a.n,a.predictions,a.out)
        print(json.dumps(load(a.out)[1],sort_keys=True))
