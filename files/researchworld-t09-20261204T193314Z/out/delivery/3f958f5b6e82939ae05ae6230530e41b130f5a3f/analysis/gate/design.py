"""Fixed topologies, partitions, and one-shot Bernoulli assignments."""
from dataclasses import dataclass
import hashlib
import io
import gzip
from pathlib import Path
from urllib.request import urlretrieve

import networkx as nx
import numpy as np
from scipy import sparse

SNAP_URL = 'https://snap.stanford.edu/data/facebook_combined.txt.gz'
SNAP_SHA = '125e84db872eeba443d270c70315c256b0af43a502fcfe51f50621166ad035d7'
GRAPH_SEEDS = (11011, 11027, 11047)
DESIGNS = ('node', 'aligned', 'shuffled')
PHASE_SEEDS = {'pilot': 241031, 'primary': 478813, 'bump': 761297, 'test': 1013}


@dataclass(frozen=True)
class Spec:
    id: int
    family: str
    n: int
    degree: int
    within: float
    graph_seed: int
    anchors: bool

    @property
    def name(self):
        if self.family == 'sbm':
            return f'sbm-{self.n}-{self.degree}-{int(self.within*100)}-{self.graph_seed}'
        if self.family == 'ba':
            return f'ba-{self.graph_seed}'
        return self.family


SPECS = [Spec(3*i+j, 'sbm', n, d, p, seed, n == 4096 and d == 64)
         for i, (n, d, p) in enumerate([(2048,16,.8),(2048,64,.8),(4096,16,.8),
                                         (4096,64,.8),(4096,64,.3)])
         for j, seed in enumerate(GRAPH_SEEDS)]
SPECS += [Spec(15+j, 'ba', 4096, 32, 0., seed, True) for j, seed in enumerate(GRAPH_SEEDS)]
SPECS += [Spec(18, 'snap', 4039, 0, 0., 0, True), Spec(19, 'linked', 4096, 127, 1., 0, False)]


def snap_download(path: Path):
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_name(path.name + '.part')
        urlretrieve(SNAP_URL, temp)
        if hashlib.sha256(temp.read_bytes()).hexdigest() != SNAP_SHA:
            temp.unlink()
            raise ValueError('SNAP download SHA-256 mismatch')
        temp.replace(path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != SNAP_SHA:
        raise ValueError('SNAP file SHA-256 mismatch')
    return path


def sbm(n, d, p, seed):
    # A shared independent uniform per candidate edge nests cells within size across density
    # and couples the locality manipulation. No conditioning on degree/connectivity.
    k = 32
    b = np.arange(n) // (n // k)
    pin, pout = d*p/(n//k-1), d*(1-p)/(n-n//k)
    assert 0 <= pin <= 1 and 0 <= pout <= 1
    rng = np.random.default_rng(seed)
    left, right = [], []
    for i in range(n-1):
        js = np.flatnonzero(rng.random(n-i-1) < np.where(b[i+1:]==b[i], pin, pout)) + i+1
        left.append(np.full(js.size,i,dtype=np.int32))
        right.append(js)
    return np.column_stack((np.concatenate(left), np.concatenate(right))), b


def linked(n):
    m = 128
    a, b = np.triu_indices(m,1)
    base = np.column_stack([a,b])
    cliques = [base+i for i in range(0,n,m)]
    bridges = [(i, (i+m)%n+1) for i in range(0,n,m)]
    return np.concatenate([*cliques, bridges]), np.arange(n)//m


def make_topology(spec, snap_path):
    if spec.family == 'sbm':
        pairs, labels = sbm(spec.n, spec.degree, spec.within, spec.graph_seed)
    elif spec.family == 'linked':
        pairs, labels = linked(spec.n)
    elif spec.family == 'ba':
        pairs = np.array(nx.barabasi_albert_graph(spec.n,16,seed=spec.graph_seed).edges())
        labels = None
    else:
        # Preserve all nodes appearing in the edge list, even if a simple-graph cleanup isolates one.
        raw = np.loadtxt(io.BytesIO(gzip.decompress(snap_download(snap_path).read_bytes())),dtype=np.int32)
        ids, inverse = np.unique(raw, return_inverse=True)
        if ids.size != spec.n:
            raise ValueError('Unexpected SNAP node count')
        pairs, labels = inverse.reshape(raw.shape), None
    pairs = np.sort(pairs,axis=1)
    pairs = np.unique(pairs[pairs[:,0]!=pairs[:,1]],axis=0)
    i,j = pairs.T
    adj = sparse.csr_matrix((np.ones(2*i.size,dtype=np.int32), (np.r_[i,j],np.r_[j,i])),
                            shape=(spec.n,spec.n))
    return adj, pairs, labels


def community_labels(spec, pairs, resolution):
    g = nx.Graph()
    g.add_nodes_from(range(spec.n))
    g.add_edges_from(pairs.tolist())
    labels = np.empty(spec.n,dtype=np.int32)
    for k, group in enumerate(sorted(nx.community.louvain_communities(
            g, resolution=resolution, seed=partition_seed(spec)), key=min)):
        labels[list(group)] = k
    return labels


def partition_seed(spec):
    return 18413 + spec.graph_seed


def partitions(spec, pairs, labels):
    if labels is None:
        labels = community_labels(spec, pairs, 1.)
    rng = np.random.default_rng(73849+spec.graph_seed)
    out = {'node': np.arange(spec.n,dtype=np.int32), 'aligned': labels,
           'shuffled': rng.permutation(labels)}
    if spec.family == 'snap':  # predeclared second cluster scale; stratified, not pooled
        out['aligned_r2'] = community_labels(spec,pairs,2.)
        out['shuffled_r2'] = rng.permutation(out['aligned_r2'])
    return out


def closed_units(adj, labels):
    # One exact unit per column present anywhere in the closed neighborhood, including ego.
    n = adj.shape[0]
    x = sparse.csr_matrix((np.ones(n,dtype=np.int32), (np.arange(n),labels)),
                          shape=(n,int(labels.max())+1))
    support = ((adj + sparse.eye(n, dtype=np.int32, format='csr')) @ x).tocsr()
    support.data.fill(1)
    support.sort_indices()
    return support


def exposures(adj, degree, z, twohop=False):
    count = adj @ z
    concord = np.where(z == 1, count, degree-count)
    q = np.divide(concord, degree, where=degree>0, out=np.ones(degree.size))
    if not twohop:
        return q, concord == degree, None
    e = np.divide(count,degree,where=degree>0,out=z.astype(float))
    e2 = np.divide(adj@e,degree,where=degree>0,out=z.astype(float))
    q2 = np.where(z == 1, e2, 1-e2)
    return q, concord == degree, (q+q2)/2


def random_streams(spec, phase, rep, n_cluster):
    parent = np.random.SeedSequence([PHASE_SEEDS[phase],spec.id,rep])
    obs, hold, noise = map(np.random.default_rng,parent.spawn(3))
    ni = spec.n
    def coins(r):
        return r.integers(0,2,size=n_cluster,dtype=np.int32), r.integers(0,2,size=ni,dtype=np.int32)
    return coins(obs), coins(hold), noise.standard_normal(ni)


def z_for(design, labels, coins):
    return coins[1] if design == 'node' else coins[0][labels]


def topology_records(spec, adj, pairs, maps):
    degree = np.diff(adj.indptr)
    rows=[]
    for name,labels in maps.items():
        sizes = np.bincount(labels)
        same = labels[pairs[:,0]]==labels[pairs[:,1]]
        inside = np.bincount(pairs[same].ravel(),minlength=spec.n)
        s = np.divide(inside, degree, where=degree>0, out=np.ones(spec.n))
        rows.append(dict(graph=spec.name, family=spec.family, n=spec.n, graph_seed=spec.graph_seed,
                         expected_degree=spec.degree if spec.family=='sbm' else None,
                         expected_within=spec.within if spec.family=='sbm' else None,
                         design=name, edges=len(pairs), isolates=int((degree==0).sum()),
                         components=sparse.csgraph.connected_components(adj,return_labels=False),
                         degree_mean=degree.mean(), degree_sd=degree.std(),
                         degree_min=degree.min(), degree_max=degree.max(),
                         clusters=len(sizes), cluster_min=sizes.min(), cluster_max=sizes.max(),
                         cluster_sizes=sizes.tolist(), within_edge_share=same.mean(),
                         average_unit_locality=s.mean(),
                         topology_sha256=hashlib.sha256(pairs.astype('<i4').tobytes()).hexdigest(),
                         labels_sha256=hashlib.sha256(labels.astype('<i4').tobytes()).hexdigest(),
                         partition_seed=partition_seed(spec) if spec.family in ('ba','snap') else None,
                         shuffle_seed=73849+spec.graph_seed if name.startswith('shuffled') else None))
    return rows
