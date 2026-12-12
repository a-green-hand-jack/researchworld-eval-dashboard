"""Conservatively link pinned HF contents to raw BBH leaf-score views."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from decimal import Decimal
from fractions import Fraction as F
import json
import math
from pathlib import Path
import re
import subprocess
from time import perf_counter

import pyarrow.parquet as pq

from .census import baseline, competition, jsonl_writer, read_jsonl
from .sources import Panel, digest, dump, hf, verify

REF = 'aa81ecc38fdc5708254b833923368970efdf5ef5'
REPO = 'https://huggingface.co/datasets/open-llm-leaderboard/results'
TREE_SHA256 = '1ee472c5f5ade340eb093e072a6490bcc508c982ffd1fa3d42451cd54295a394'
METRIC = 'acc_norm,none'
BBH = 'leaderboard_bbh'
FINGERPRINT_EPS = 1e-12  # matching across two score serializers, NOT winner arithmetic
FP_COLUMNS = ('BBH Raw','IFEval Raw','MMLU-PRO Raw')


def git(gitdir, *args):
    return subprocess.check_output(['git','-C',str(gitdir),*args])


def acquire(directory):
    directory.mkdir(parents=True, exist_ok=True)
    if not (directory/'.git').is_dir():
        git(directory,'init','-q')
    if subprocess.run(['git','-C',str(directory),'cat-file','-e',REF+'^{commit}'], capture_output=True).returncode:
        git(directory,'fetch','--depth','1',REPO,REF)
    return checked_tree(directory)


def checked_tree(directory):
    tree = git(directory,'ls-tree','-z','-r','-l',REF)
    if digest(tree) != TREE_SHA256:
        raise ValueError('HF results pinned tree manifest checksum mismatch')
    for line in tree.decode('utf-8').split('\0'):
        if not line:
            continue
        spec,path = line.split('\t',1)
        mode,kind,oid,siz = spec.split()
        if kind=='blob' and re.fullmatch(r'results_.*\.json',path.split('/')[-1]):
            yield path,oid,int(siz)


def batches(directory, records):
    """Stream only run result blobs in tree order; never check them out."""
    proc = subprocess.Popen(['git','-C',str(directory),'cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    try:
        for path,oid,n in records:
            proc.stdin.write((oid+'\n').encode('ascii'))
            proc.stdin.flush()
            assert proc.stdout.readline().decode('ascii').split() == [oid,'blob',str(n)]
            b = proc.stdout.read(n)
            assert len(b)==n and proc.stdout.read(1)==b'\n'
            yield path, oid, b
    finally:
        proc.stdin.close()
        proc.stdout.close()
        assert proc.wait()==0


def metadata(d):
    args = d.get('config',{}).get('model_args',{})
    if isinstance(args,str):
        args = dict(kv.split('=',1) for kv in args.split(',') if '=' in kv)
    if not isinstance(args,dict):
        return None,None,None
    return args.get('pretrained'),args.get('revision'),args.get('dtype')


def bbh_fingerprint(d):
    membership = tuple(sorted(d.get('group_subtasks',{}).get(BBH,())))
    if len(membership)!=24 or len(set(membership))!=24 or not all(s.startswith(BBH+'_') for s in membership):
        return None
    try:
        r = d['results']
        vals = tuple(r[j][METRIC] for j in membership)
        ife = r['leaderboard_ifeval']
        ip,ii = ife['prompt_level_strict_acc,none'],ife['inst_level_strict_acc,none']
        mmlu = r['leaderboard_mmlu_pro']['acc,none']
        if not all(isinstance(a,(Decimal,float,int)) and math.isfinite(a) and 0<=a<=1 for a in (*vals,ip,ii,mmlu)):
            return None
        fp = (math.fsum(map(float,vals))/len(vals),(float(ip)+float(ii))/2,float(mmlu))
        return membership, vals, fp
    except (KeyError,TypeError):
        return None


def link(cache, gitdir, out):
    then = perf_counter()
    verify(cache)
    panel = hf(cache)
    agg,leader,ids = baseline(panel)
    ranks = competition(agg['mean'])
    col = pq.read_table(cache/'hf.parquet',columns=['eval_name',*FP_COLUMNS]).to_pylist()
    fps = {r['eval_name']:tuple(r[k] for k in FP_COLUMNS) for r in col}
    by_id, by_model, candidates = defaultdict(list), defaultdict(list), defaultdict(list)
    for k,r in panel.metadata.items():
        if re.fullmatch('[a-f0-9]{40}',r['revision'] or ''):
            by_id[(r['model'],r['revision'],r['precision'])].append(k)
        by_model[r['model']].append(k)
    roster_blobs, id_blobs, valid_blobs, flow = Counter(), Counter(), Counter(), Counter()
    tree = list(checked_tree(gitdir))
    assert len(tree)==10509
    for path,oid,b in batches(gitdir,(r for r in tree if r[0].rsplit('/',1)[0] in by_model)):
        model = path.rsplit('/',1)[0]
        roster_blobs[model]+=1
        flow['roster_json_files_examined']+=1
        d = json.loads(b,parse_float=Decimal)
        m,sha,dtype = metadata(d)
        if model!=m or (m,sha,dtype) not in by_id:
            flow['metadata_unmatched_blobs']+=1
            continue
        keys = by_id[(m,sha,dtype)]
        for k in keys:
            id_blobs[k]+=1
        fp = bbh_fingerprint(d)
        if fp is None:
            flow['incomplete_metric_blobs']+=1
            continue
        membership, vals, fingerprint = fp
        for k in keys:
            valid_blobs[k] += 1
            errs = [abs(v-f) for v,f in zip(fingerprint, fps[k])]
            if max(errs) <= FINGERPRINT_EPS:
                candidates[k].append((membership,vals,dict(path=path,git_blob_oid=oid,sha256=digest(b),fingerprint_max_error=max(errs))))
    matched, cases, tasksets = {}, {}, Counter()
    for k,md in panel.metadata.items():
        cs = candidates[k]
        if not md['revision']:
            state = 'missing_source_revision'
        elif not roster_blobs[md['model']]:
            state = 'no_model_directory'
        elif not id_blobs[k]:
            state = 'no_exact_identity_match'
        elif not valid_blobs[k]:
            state = 'no_complete_score_view'
        elif not cs:
            state = 'fingerprint_mismatch'
        elif len({(ts,vs) for ts,vs,_ in cs})!=1:
            state = 'ambiguous_distinct_leaf_vectors'
        else:
            state = 'linked'
            ts,vals,_ = cs[0]
            matched[k] = (ts, vals)
            tasksets[ts]+=1
        cases[k] = dict(id=k,status=state,baseline_mean_rank=ranks[k],metadata_match_n=id_blobs[k],
                        metadata_complete_n=valid_blobs[k],matching_files=[v for _,_,v in cs])
    if len(tasksets)!=1:
        raise ValueError(f'unexpected incompatible BBH leaf memberships: {tasksets}')
    tasks, = tasksets
    outs = Counter(r['status'] for r in cases.values())
    strata = [('top_20',1,20),('rank_21_to_top_decile',21,(len(ranks)+9)//10),('other', (len(ranks)+9)//10+1, len(ranks))]
    counts = [dict(stratum=s,lo=lo,hi=hi,n=sum(lo<=v<=hi for v in ranks.values()),
                   linked_n=sum(lo<=ranks[k]<=hi for k in matched)) for s,lo,hi in strata]
    summary = dict(source_url=REPO,commit=REF,date='2025-03-15',tree_sha256=TREE_SHA256,tree_results_files=len(tree),
                   files=dict(flow),eligible_full_n=len(panel.rows),matched_n=len(matched),tasks=tasks,
                   exclusion_counts=dict(outs),rank_strata=counts,
                   full_leaders={r:[dict(id=k,linked=k in matched) for k in rr] for r,rr in ids.items()},
                   fingerprint_columns=FP_COLUMNS,fingerprint_match_tolerance=FINGERPRINT_EPS,
                   multi_path_identical_view_n=sum(len(cases[k]['matching_files'])>1 for k in matched))
    out.mkdir(exist_ok=True,parents=True)
    with jsonl_writer(out/'hf-bbh-linkage.jsonl.gz') as add:
        for r in cases.values():
            add(r)
    dump(out/'hf-bbh-linkage.json',summary)
    with jsonl_writer(cache/'hf-bbh-leaves.jsonl.gz') as add:
        for k,(ts,vals) in matched.items():
            add(dict(id=k,tasks=ts,scores=[str(a) for a in vals]))
    assert len(matched)==outs['linked'] and len(cases)==len(panel.rows)
    print(f'HF BBH link: inspected {flow["roster_json_files_examined"]}; {len(matched)} / {len(panel.rows)} linked in {perf_counter()-then:.2f} s',flush=True)


def panel(cache):
    adjusted = hf(cache)
    leaves = read_jsonl(cache/'hf-bbh-leaves.jsonl.gz')
    tasks, = {tuple(r['tasks']) for r in leaves.values()}
    assert len(tasks)==24 and leaves.keys() <= adjusted.rows.keys()
    rows = {k:tuple(F(v) for v in r['scores']) for k,r in leaves.items()}
    ids = {k:adjusted.metadata[k] for k in leaves}
    return Panel('hf', tasks, rows, ids, {}, {}, {})


if __name__=='__main__':
    ap = ArgumentParser(description=__doc__)
    ap.add_argument('--cache',type=Path,required=True)
    ap.add_argument('--out',type=Path)
    ap.add_argument('--fetch',action='store_true')
    a = ap.parse_args()
    gitdir = a.cache/'hf-results'
    if a.fetch:
        print(f'checked pinned tree with {len(list(acquire(gitdir)))} result JSONs')
    if a.out:
        link(a.cache,gitdir,a.out)
