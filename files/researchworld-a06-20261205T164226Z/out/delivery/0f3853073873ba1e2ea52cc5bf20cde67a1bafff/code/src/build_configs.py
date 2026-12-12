import json, sys, numpy as np, pandas as pd
sys.path.insert(0, "/hutian/repo/src")
from make_pools import pool_a, pool_b, INSTR_A, CUE_A, END_USER
from llm_matrix import block, LET

def demo_prefixes(datadir="/hutian/work/mmlu_pro/data"):
    v = pd.read_parquet(f"{datadir}/validation-00000-of-00001.parquet")
    v["len"] = v.question.str.len() + v.options.apply(lambda o: sum(map(len, o)))
    v = v.sort_values(["len", "question_id"]).reset_index(drop=True)
    sets = {}
    # two disjoint 2-shot sets from the shortest validation questions of different subjects
    picks, seen = [], set()
    for r in v.itertuples():
        if r.category in seen: continue
        seen.add(r.category); picks.append(r)
        if len(picks) == 4: break
    for name, rs in [("p1", picks[:2]), ("p2", picks[2:4])]:
        txt = "Here are solved examples.\n\n"
        for r in rs: txt += block(r.question, r.options) + f"\nAnswer: {LET[r.answer_index]}\n\n"
        sets[name] = txt + "Now answer this question.\n\n"
    return sets

def build(include_b=None):
    prefixes = {"p0": ""}; prefixes.update(demo_prefixes())
    cfgs = pool_a()
    # demo-prefixed subset of pool A: 6 instructions (every other) x cues 0,3
    for p in ("p1", "p2"):
        for i in range(0, 12, 2):
            for j in (0, 3):
                cfgs.append(dict(pool="A", prefix=p, name=f"A_{p}_i{i}_c{j}", suffix=("\n" + INSTR_A[i] if INSTR_A[i] else "") + END_USER + CUE_A[j]))
    if include_b: cfgs += pool_b(include_b)
    return dict(prefixes=prefixes, configs=cfgs)

if __name__ == "__main__":
    b = None
    try: b = json.load(open("/hutian/repo/data/pool_b_instructions.json"))
    except Exception: pass
    c = build(b)
    json.dump(c, open(sys.argv[1], "w"), indent=1)
    from collections import Counter
    print(len(c["configs"]), Counter((x["pool"], x["prefix"]) for x in c["configs"]))
