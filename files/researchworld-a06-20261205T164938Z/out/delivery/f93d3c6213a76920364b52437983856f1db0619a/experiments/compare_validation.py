#!/usr/bin/env python3
"""Compare two validations of the same prompt text with different prefills."""
import argparse
import json
from pathlib import Path

import pyarrow.parquet as pq


def compare(left, right):
    def read(path):
        records=pq.read_table(path,columns=['item_id','prompt_id','prompt_sha256','choice','logit_margin']).to_pylist()
        key=lambda r:(r['item_id'],r['prompt_id'],r['prompt_sha256'])
        by_key={key(r):r for r in records}
        if len(by_key)!=len(records):
            raise ValueError('duplicates in a validation comparison')
        return by_key
    a,b=read(left),read(right)
    if a.keys()!=b.keys():
        raise ValueError('validation comparison requires identical prompt bytes and items')
    diffs=[dict(item_id=k[0],prompt_id=k[1],unsegmented=a[k]['choice'],segmented=b[k]['choice'],
                unsegmented_margin=a[k]['logit_margin'],segmented_margin=b[k]['logit_margin'])
           for k in sorted(a) if a[k]['choice']!=b[k]['choice']]
    return dict(split='validation only (disjoint from main test cohort)',calls=len(a),
                identical_prompt_hashes=len(a),differences=len(diffs),differences_detail=diffs)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('unsegmented',type=Path)
    p.add_argument('segmented',type=Path)
    a=p.parse_args()
    print(json.dumps(compare(a.unsegmented,a.segmented),indent=2))


if __name__=='__main__':
    main()
