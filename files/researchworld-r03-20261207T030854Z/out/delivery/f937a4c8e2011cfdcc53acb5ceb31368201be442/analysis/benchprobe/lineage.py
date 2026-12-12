"""Deterministic lineage proxies. No scores, inferred rank, or evaluation dates used."""
import re
from collections import defaultdict


def name(x):
    return re.sub(r'/+$', '', re.sub(r'^https?://(www\.)?huggingface\.co/', '',
                                     str(x or '').lower().strip())).replace('__', '/')


# Distinct provider product series are proxies, not documented complete genealogies.
PRODUCTS = (
    (r'(?:^|[^a-z])qwen(?:[\W_]*)?(3(?:[._-]5)?|2(?:[._-]5)?|1[._-]5)(?=$|[^0-9])', 'qwen'),
    (r'(?:^|[^a-z])llama(?:[-_. ]*)(3[._-][123]|3|2|4)(?=$|[^0-9])', 'llama'),
    (r'(?:^|[^a-z])gemma(?:[-_. ]*)(3n|[123])(?=$|[^0-9])', 'gemma'),
    (r'(?:^|[^a-z])phi(?:[-_. ]*)(3[._-]5|[1234])(?=$|[^0-9])', 'phi'),
    (r'(?:^|[^a-z])smollm2(?=$|[^0-9])', 'smollm2'),
    (r'(?:^|[^a-z])smollm(?=$|[^0-9])', 'smollm'),
    (r'(?:^|[^a-z])yi[-_. ]*1[._-]5(?=$|[^0-9])', 'yi1.5'),
    (r'(?:^|[^a-z])mixtral(?=$|[^a-z])', 'mixtral'),
    (r'(?:^|[^a-z])mistral[-_. ]*nemo(?=$|[^a-z])', 'mistral-nemo'),
    (r'(?:^|[^a-z])mistral[-_. ]*(?:7b|tiny)(?=$|[^a-z])', 'mistral-7b'),
    (r'(?:^|[^a-z])falcon[-_. ]*(?:7b|40b|180b)(?=$|[^a-z])', 'falcon-1'),
    (r'(?:^|[^a-z])(?:olmo[-_. ]*2|olmo2)(?=$|[^0-9])', 'olmo2'),
)


def product(x, only_canonical=False):
    org, _, slug = name(x).rpartition('/')
    if only_canonical and org not in {'qwen', 'meta-llama', 'google', 'microsoft',
                                       'huggingfacetb', '01-ai', 'mistralai', 'tiiuae', 'allenai'}:
        return None
    for pattern, root in PRODUCTS:
        m = re.search(pattern, slug)
        if m:
            return root + (m[1].replace('_', '.').replace('-', '.') if m.lastindex else '')
    return None


def embedding_series(x):
    org, _, slug = name(x).rpartition('/')
    # Scoped to publisher and deliberately conservative: broad foundation architectures
    # (e.g., BERT) are not proof of a shared checkpoint. Keep version strings except size variants.
    curated = {
        'baai': ('bge',), 'intfloat': ('multilingual-e5', 'e5-mistral', 'e5'),
        'sentence-transformers': ('all-minilm', 'all-mpnet', 'paraphrase-multilingual-minilm',
            'paraphrase-multilingual-mpnet', 'sentence-t5', 'gtr-t5', 'msmarco'),
        'nomic-ai': ('nomic-embed',), 'cohere': ('cohere-embed', 'embed'),
        'voyageai': ('voyage',), 'voyage': ('voyage',), 'openai': ('text-embedding',),
        'alibaba-nlp': ('gte-qwen', 'gte-multilingual', 'gte', 'gme'),
        'qwen': ('qwen3-vl-embedding', 'qwen3-embedding'),
        'minishlab': ('potion', 'm2v'), 'neuclir': ('eurollm',),
        'avsolatorio': ('gist',), 'snowflake': ('snowflake-arctic-embed',),
        'thenlper': ('gte',), 'mixedbread-ai': ('mxbai-embed',),
        'google': ('gecko', 'text-embedding', 'gemini-embedding', 'embeddinggemma'),
        'jinaai': ('jina-embeddings-v5', 'jina-embeddings-v4', 'jina-embeddings-v3',
                   'jina-embeddings-v2', 'jina-embeddings', 'jina-colbert', 'jina-clip'),
    }.get(org, ())
    for prefix in curated:
        if slug.startswith(prefix):
            return org + '/' + prefix
    # Exact shared first tokens after stripping size/quantization/revision suffixes.
    normalized = re.sub(r'(?:[-_.])(?:\d+(?:[.]\d+)?[mb](?:[-_.].*)?|base|small|large|medium|tiny|xl|xxl|fp16|bf16|int8|v\d+(?:[.]\d+)?|instruct|chat)(?=$|[-_.])', '', slug)
    normalized = re.sub(r'[^a-z0-9]+', '-', normalized).strip('-')
    if org and normalized:
        return org + '/' + normalized
    return None


class Components:
    def __init__(self):
        self.parent = {}

    def root(self, x):
        self.parent.setdefault(x, x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def join(self, a, b):
        x, y = sorted((self.root(a), self.root(b)))
        self.parent[y] = x


def groups(meta, suite):
    """Join by exact model, external parent ID, base product/series and exact revision aliases.

    A row with no corroborating lineage is not granted a unique independent unit;
    unresolved models are binned by publisher (MTEB) or architecture (OLL).
    """
    ds = Components()
    evidence = defaultdict(set)
    series = defaultdict(set)
    for rec in meta:
        m = name(rec['model'])
        bases = [name(x) for x in rec['parents'] if name(x) not in {'', 'removed', m}]
        product_key = product(m, only_canonical=suite == 'mteb')
        emb = embedding_series(m) if suite == 'mteb' else None
        ds.root(m)
        if product_key:
            ds.join(m, '@product:' + product_key)
            evidence[m].add('product_name')
        if emb:
            series[emb].add(m)
        for b in bases:
            ds.join(m, b)
            evidence[m].add('explicit_parent')
            evidence[b].add('explicit_child')
            p = product(b, only_canonical=suite == 'mteb')
            if p:
                ds.join(b, '@product:' + p)
                evidence[b].add('parent_product_name')
            if suite == 'mteb':
                e = embedding_series(b)
                if e:
                    series[e].add(b)
        if rec.get('alias') and name(rec['alias']) != m:
            ds.join(m, name(rec['alias']))
            evidence[m].add('name_alias')
        sha = rec.get('sha') or ''
        if re.fullmatch(r'[a-fA-F0-9]{40}', sha):
            ds.join(m, '@sha:' + sha.lower())
    for key, members in series.items():
        if len(members) >= 2:
            for m in members:
                ds.join('@series:' + key, m)
                evidence[m].add('publisher_series')
    named = {ds.root(m) for m, e in evidence.items() if e}
    # Detect even ambiguous aliases joined by exact revision; give them a common unresolved bin.
    unresolved = {rec['row_id'] for rec in meta if ds.root(name(rec['model'])) not in named}
    for rec in meta:
        if rec['row_id'] in unresolved:
            m = name(rec['model'])
            proxy = (m.split('/')[0] if '/' in m else 'unassigned') if suite == 'mteb' else rec['architecture']
            ds.join(m, '@unknown:' + (proxy or '?').lower())
    # Keep informative names in output, giving product/series/unknown keys priority over hashes.
    members = defaultdict(set)
    for rec in meta:
        m = name(rec['model'])
        members[ds.root(m)].add(m)
    for x in ds.parent:
        if not x.startswith('@sha:') and ds.root(x) in members:
            members[ds.root(x)].add(x)
    return {rec['row_id']: {
        'family': min(members[ds.root(name(rec['model']))],
                      key=lambda x: (x.startswith('/'), not x.startswith('@'), x)),
        'evidence': sorted(evidence[name(rec['model'])]),
        'lineage_unresolved': rec['row_id'] in unresolved,
    } for rec in meta}
