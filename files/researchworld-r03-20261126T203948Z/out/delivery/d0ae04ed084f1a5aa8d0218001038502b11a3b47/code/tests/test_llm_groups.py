import numpy as np
from src.data import llm_lineage
from src.protocol import pack_groups


def test_lineage_prefers_declared_base_then_name_then_submitter():
    assert llm_lineage('someone/my-finetune-7b', base='meta-llama/Llama-3.1-8B') == 'llama'
    assert llm_lineage('Qwen/Qwen2.5-7B-Instruct') == 'qwen'
    assert llm_lineage('bob/Mixtral-merge', base='Removed') == 'mistral'
    assert llm_lineage('Alice/custom-thing-1b') == 'org:alice'
    assert llm_lineage('x/phi-3-mini') == 'phi' and llm_lineage('x/dolphin-7b') == 'org:x'          # 'phi' is matched as a word, not inside 'dolphin'


def test_pack_groups_keeps_big_groups_and_every_pack_is_large_enough():
    g = ['big'] * 50 + [f's{i}' for i in range(30) for _ in range(i % 4 + 1)]
    p = pack_groups(g, 20)
    assert (p[:50] == 'big').all()
    sizes = {x: int((p == x).sum()) for x in set(p) if x != 'big'}
    assert all(v >= 20 for v in sizes.values()) and sum(sizes.values()) == len(g) - 50
    assert all(len(set(p[np.array(g, dtype=object) == s])) == 1 for s in set(g))                   # a small family is never split across packs
