"""Score configs on a slice of MMLU-Pro test items.  usage: run_shard.py MODEL CONFIGS.json START END OUT.npz THREADS
Items are taken in the fixed permuted order data/item_order.npy (seed 20260101) -> positions START:END."""
import sys, json, time, numpy as np, pandas as pd
sys.path.insert(0, "/hutian/repo/src")
from llm_matrix import Engine, block

SYS = "<|im_start|>system\nYou are a helpful assistant.<|im_end|>\n<|im_start|>user\n"

def main(model, cfgfile, a, b, out, threads, datadir):
    cfg = json.load(open(cfgfile))
    prefixes = cfg["prefixes"]; confs = cfg["configs"]
    d = pd.read_parquet(f"{datadir}/test-00000-of-00001.parquet").sort_values("question_id").reset_index(drop=True)
    order = np.load(f"{datadir}/item_order.npy")[a:b]
    e = Engine(model, threads)
    byp = {}
    for k, c in enumerate(confs): byp.setdefault(c["prefix"], []).append(k)
    K = len(confs)
    S = np.full((K, len(order), 10), -30.0, dtype=np.float32)
    t0 = time.time()
    for ii, qi in enumerate(order):
        r = d.iloc[qi]; no = len(r.options)
        for p, ks in byp.items():
            pre = SYS + prefixes[p] + block(r.question, r.options)
            s = e.score_item(pre, [confs[k]["suffix"] for k in ks], no)
            S[np.ix_(ks, [ii], range(no))] = s[:, None, :]
        if ii % 10 == 0: print(f"HEARTBEAT item {ii}/{len(order)} {time.time()-t0:.0f}s", flush=True)
    from safeio import safe_write
    safe_write(out, lambda f: np.savez_compressed(f, scores=S.astype(np.float16), qidx=order, qid=d.question_id.values[order],
                                                    answer=d.answer_index.values[order], time=time.time() - t0))
    print("done", time.time() - t0, flush=True)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5], int(sys.argv[6]), sys.argv[7] if len(sys.argv) > 7 else "/hutian/work/mmlu_pro/data")
