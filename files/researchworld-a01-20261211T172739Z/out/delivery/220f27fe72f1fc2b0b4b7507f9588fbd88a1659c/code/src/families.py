"""Cluster labels for the target bootstrap: Open LLM = base-model lineage root (+ `org` as a sensitivity), HELM = developer of the model series."""
import re, numpy as np

def _clean(x):
    if not isinstance(x, str): return None
    x = re.sub(r'\s*\((Merge|merge)\)\s*$', '', x.strip())
    return None if x in ('', 'Removed', 'Unknown', 'unknown', 'nan', 'None') else x

def oll_family(B):
    """Root of the `Base Model` chain (names cleaned of ' (Merge)'; a base that is not on the board still names the family).  A model with no usable base is its own family."""
    df = B.meta; base = {fn: _clean(b) for fn, b in zip(df.fullname, df['Base Model'])}
    def root(x):
        seen = set()
        while base.get(x) and base[x] != x and x not in seen: seen.add(x); x = base[x]
        return x
    return np.array([root(f) for f in df.fullname])

def oll_org(B): return np.array([f.split('/')[0] for f in B.models])

HELM_DEV = [('Claude', 'Anthropic'), ('DeepSeek', 'DeepSeek'), ('Gemini', 'Google'), ('PaLM', 'Google'), ('Gemma', 'Google'), ('GPT', 'OpenAI'), ('Llama', 'Meta'),
            ('Qwen', 'Alibaba'), ('Amazon', 'Amazon'), ('Palmyra', 'Writer'), ('Mistral', 'Mistral'), ('Mixtral', 'Mistral'), ('Yi ', '01.AI'), ('Jamba', 'AI21'), ('Solar', 'Upstage'),
            ('Phi', 'Microsoft'), ('DBRX', 'Databricks'), ('Command', 'Cohere'), ('Arctic', 'Snowflake'), ('OLMo', 'AI2')]
def helm_org(B):
    out = []
    for n in B.models:
        out.append(next((d for k, d in HELM_DEV if n.startswith(k)), 'UNMAPPED:' + n))
    assert not any(o.startswith('UNMAPPED') for o in out), [o for o in out if o.startswith('UNMAPPED')]
    return np.array(out)

_DROP = {'Instruct', 'Turbo', 'Chat', 'Vision', 'Preview', 'mini', 'Large', 'Small', 'Pro', 'Flash', 'Sonnet', 'Opus', 'Haiku', 'Lite', 'Micro', 'Instant', 'Experimental', 'NeMo', 'Unicorn', 'Bison', 'Plus', 'LLM', 'Mini'}
def helm_family(B):
    """Model series: the name before the parenthesis (size/date) without tier words, e.g. 'Claude 3.5', 'Llama 3.1', 'GPT-4o' (42 series on HELM-MMLU v1.13.0); the developer (17) is `org`."""
    return np.array([' '.join(t for t in n.split('(')[0].split() if t not in _DROP) for n in B.models])
