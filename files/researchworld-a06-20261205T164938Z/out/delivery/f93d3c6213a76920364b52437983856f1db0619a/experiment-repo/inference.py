#!/usr/bin/env python3
"""Pinned CPU scoring; network acquisition is separate (fetch.py)."""
import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path
import resource
import time

import llama_cpp
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

LETTERS = 'ABCDEFGHIJ'
SYSTEM = 'You are a helpful assistant.'
DIRECTIVES = (
    'Choose the single correct answer.',
    'Select the option that best answers the question.',
    'Solve the problem independently, then match your solution to one of the choices.',
    'Check each choice against the question and rule out any that do not fit.',
    'Pay close attention to qualifiers and exceptions in the question.',
    'Use relevant subject knowledge and logic to identify the best option.',
    'If uncertain, select the most plausible answer from the listed choices.',
    'Consider the strongest competing interpretations and choose the best supported option.',
)
FORMATS = (
    ('Question: {q}\nOptions:\n{o}\n\n{d}', '{a}. {o}', '\n'),
    ('{q}\n\n{o}\n\n{d}', '({a}) {o}', '\n'),
    ('Problem\n-------\n{q}\n\nChoices\n-------\n{o}\n\n{d}', '[{a}] {o}', '\n'),
    ('## Question\n{q}\n\n## Choices\n{o}\n\n## Task\n{d}', '- **{a}**: {o}', '\n'),
)
CANDIDATES = ['incumbent'] + [f'f{f}d{d}' for f in range(4) for d in range(8)]


def render(cid, q, options):
    """Use option order as released. Only question/options enter the user turn."""
    if cid == 'incumbent':
        user = f'{q}\n\n' + '\n'.join(f'{a}: {o}' for a, o in zip(LETTERS, options))
    else:
        f, d = int(cid[1]), int(cid[3])
        layout, option, sep = FORMATS[f]
        user = layout.format(q=q, o=sep.join(option.format(a=a, o=o) for a,o in zip(LETTERS, options)), d=DIRECTIVES[d])
    user += '\nRespond with just the letter of the selected choice.'
    # Official Qwen2.5 ChatML markers, followed by a common answer prefix.
    return f'<|im_start|>system\n{SYSTEM}<|im_end|>\n<|im_start|>user\n{user}<|im_end|>\n<|im_start|>assistant\nAnswer:'


def load_rows(path):
    rows = pq.read_table(path, columns=['question_id','category','question','options','answer','answer_index']).to_pylist()
    ids = [r['question_id'] for r in rows]
    if len(set(ids)) != len(ids):
        raise ValueError('nonunique question_id')
    for r in rows:
        if not 0 <= r['answer_index'] < len(r['options']) <= 10 or LETTERS[r['answer_index']] != r['answer']:
            raise ValueError(f'inconsistent answer key at id {r["question_id"]}')
    return sorted(rows, key=lambda r: r['question_id'])


def cohort_ids(rows, N, seed):
    # Simple random subset of the entire test; sort only for dispatch.
    subset = np.random.Generator(np.random.PCG64(seed)).choice(len(rows), N, replace=False)
    return [rows[i]['question_id'] for i in sorted(subset)]


def tkn(lm, bytestr):
    return lm.tokenize(bytestr, add_bos=False, special=True)


def encode(lm, prompt, choice_ids, n_choices):
    data = prompt.encode('utf-8')
    tokens = tkn(lm, data)
    if not 0 < len(tokens) < lm.n_ctx():
        raise ValueError('cannot score full prompt within context limit')
    # Check BPE for each allowed continuation, including end-of-prompt boundary.
    for a, cid in zip(LETTERS[:n_choices], choice_ids):
        if tkn(lm, data + (' ' + a).encode('ascii')) != tokens + [cid]:
            raise ValueError(f'candidate {a} would not append exactly one token')
    return data, tokens


def common_prefix(token_lists):
    """Canonical group boundary; leave at least one suffix token in every prompt."""
    shortest = min(map(len, token_lists))
    for i, tokens_at_i in enumerate(zip(*token_lists)):
        if i == shortest-1 or len(set(tokens_at_i)) != 1:
            return i
    raise AssertionError('empty token list')


def choice_logits(lm, choice_ids):
    # llama_cpp eval(logits_all=False) requests logits only at the final token.
    logits = np.ctypeslib.as_array(lm._ctx.get_logits(), shape=(lm.n_vocab(),))
    scores = logits[choice_ids]
    if not np.all(np.isfinite(scores)):
        raise ValueError('nonfinite choice logit')
    return scores


def score_group(lm, choice_ids, canon_ids, question, options, *, independent=False, verify=False):
    """Efficient exact context reuse within one format; no answers cross prompts.

    A standalone call can reproduce the same segmentation by tokenizing the
    other seven *texts* to find the static branch point; no other model call needed.
    """
    allowed = choice_ids[:len(options)]
    encoded = [encode(lm,render(cid,question,options),allowed,len(options)) for cid in canon_ids]
    prefix = 0 if len(canon_ids)==1 or independent else common_prefix([t for _,t in encoded])
    lm.reset()
    start = time.perf_counter()
    if prefix:
        lm.eval(encoded[0][1][:prefix])
    prefix_s = time.perf_counter()-start
    for i,(cid,(data,tokens)) in enumerate(zip(canon_ids,encoded)):
        start = time.perf_counter()
        lm.n_tokens = prefix  # eval discards past KV entries at/after this boundary
        lm.eval(tokens[prefix:])
        scores = choice_logits(lm,allowed)
        pred = int(scores.argmax())  # first letter on exact ties
        margin = float(scores[pred] - np.partition(scores, -2)[-2])
        yield cid,pred,margin,len(tokens),len(tokens)-(prefix if i else 0),hashlib.sha256(data).hexdigest(),time.perf_counter()-start+(prefix_s if not i else 0)
    if verify:
        for cid,(_,tokens) in zip(canon_ids,encoded):
            lm.reset()
            if prefix:
                lm.eval(tokens[:prefix])
            lm.eval(tokens[prefix:])
            solo = choice_logits(lm,allowed)
            yield cid, int(solo.argmax()), solo


def run(args):
    total_start, process_start = time.perf_counter(), time.process_time()
    data = load_rows(args.data)
    want = json.loads(args.cohort.read_text()) if args.cohort else cohort_ids(data, args.N, args.seed)
    rows = {r['question_id']: r for r in data}
    apply_ids = want[args.shard::args.shards]
    if not apply_ids or len(want) != len(set(want)):
        raise ValueError('empty shard or duplicated cohort ID')
    groups = [['incumbent']] + [CANDIDATES[1+f*8:1+(f+1)*8] for f in range(4)]
    lm = llama_cpp.Llama(model_path=str(args.model), n_ctx=4096, n_batch=512, n_ubatch=512,
                         n_threads=args.threads, n_threads_batch=args.threads, logits_all=False,
                         n_gpu_layers=0, use_mmap=True, verbose=False)
    choice_ids = []
    for a in LETTERS:
        ids = tkn(lm, (' ' + a).encode('ascii'))
        if len(ids) != 1 or lm.detokenize(ids) != (' '+a).encode('ascii'):
            raise ValueError(f'invalid one-token answer for {a}')
        choice_ids.append(ids[0])
    if len(set(choice_ids)) != len(choice_ids):
        raise ValueError('choice IDs not distinct')
    calls, checked = [], 0
    for i,qid in enumerate(apply_ids):
        r = rows[qid]
        for group in groups:
            if group != ['incumbent'] and CANDIDATES.index(group[0]) > args.candidates:
                break
            emitted = {}
            for record in score_group(lm,choice_ids,group,r['question'],r['options'],
                                      independent=args.independent,verify=args.verify):
                cid,pred,*extras = record
                if len(record)==3:
                    if pred != emitted[cid]:
                        raise ValueError(f'prefix path and standalone prediction disagree: {qid}, {cid}')
                    checked += 1
                    continue
                emitted[cid] = pred
                margin,tokens,prefill,sha,elapsed = extras
                calls.append(dict(item_id=qid, subject=r['category'], n_choices=len(r['options']),
                                  prompt_id=cid, choice=LETTERS[pred], answer=r['answer'],
                                  correct=pred == r['answer_index'], logit_margin=margin, prompt_tokens=tokens,
                                  prefill_tokens=prefill, prompt_sha256=sha, eval_seconds=elapsed))
        if i % 32 == 31:
            print(f'items {i+1}/{len(apply_ids)} calls={len(calls)} elapsed={time.perf_counter()-total_start:.1f}s', flush=True)
    elapsed = time.perf_counter() - total_start
    out = args.out
    n_tok = sum(c['prompt_tokens'] for c in calls)
    meta = dict(shard=args.shard, shards=args.shards, workers=1, threads=args.threads, items=len(apply_ids),
                calls=len(calls), prompt_tokens=n_tok, physical_prefill_tokens=sum(c['prefill_tokens'] for c in calls),
                standalone_predictions_checked=checked, choice_tokens_committed=len(calls),
                additional_decoding_steps=0, load_and_score_seconds=elapsed,
                process_cpu_seconds=time.process_time()-process_start,
                sum_eval_seconds=sum(c['eval_seconds'] for c in calls),
                max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                model=args.model.name, llama_cpp=llama_cpp.__version__, python=os.sys.version.split()[0],
                system=llama_cpp.llama_print_system_info().decode(), choice_token_ids=dict(zip(LETTERS, choice_ids)))
    out.parent.mkdir(exist_ok=True, parents=True)
    stage = out.with_name(out.name + '.tmp')
    pq.write_table(pa.Table.from_pylist(calls), stage, compression='zstd')
    stage.replace(out)
    out.with_suffix('.json').write_text(json.dumps(meta, indent=2) + '\n')
    print(json.dumps(meta), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,required=True)
    p.add_argument('--model',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--cohort',type=Path,help='precommitted JSON array of question IDs')
    p.add_argument('--N',type=int,default=2,help='disjoint validation throughput only if --cohort omitted')
    p.add_argument('--seed',type=int,default=59210)
    p.add_argument('--shard',type=int,default=0)
    p.add_argument('--shards',type=int,default=1)
    p.add_argument('--threads',type=int,default=2)
    p.add_argument('--candidates',type=int,choices=[0,8,16,24,32],default=32)
    p.add_argument('--independent',action='store_true',help='disable prefix reuse as an infrastructure check')
    p.add_argument('--verify',action='store_true',help='confirm same predictions via standalone repeated prefill (validation only)')
    args = p.parse_args()
    if not 0 <= args.shard < args.shards or args.threads < 1:
        p.error('invalid dispatch or candidate count')
    if args.out.exists():
        p.error('output already exists; inspect completion before retrying')
    run(args)


if __name__ == '__main__':
    main()
