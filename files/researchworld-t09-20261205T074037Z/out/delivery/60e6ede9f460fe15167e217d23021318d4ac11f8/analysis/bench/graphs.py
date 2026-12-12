"""Frozen graphs, topology-only partitioning, and exact design metadata."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import urllib.request
import zipfile
from dataclasses import dataclass

import networkx as nx
import numpy as np
import pymetis
from scipy import sparse
from scipy.io import mmread
from scipy.special import logsumexp

URL = 'https://nrvis.com/download/data/socfb/socfb-Stanford3.zip'
SHA = 'b1221e414dbaf3278468f60881bac932e935b8813020157bc6fb3823f5e8720d'
N_BLOCKS, BLOCK_SIZE = 24, 128
SEEDS = (113, 231, 547)
T_GRID = (.125, .25, .35)
P_LEVELS = (.0, .01, .05, .25, .5, .75, .95, .99, 1.)
ROOT_SEED = 26603921


@dataclass(frozen=True)
class Spec:
    name: str
    cell: str
    index: int
    seed: int
    degree: int | None = None
    mix: float | None = None
    core: bool = False
    stress: bool = False


SPECS = [Spec('stanford3', 'stanford3', 0, 0, core=True, stress=True)]
for i, (d, r) in enumerate(((16, .15), (80, .50), (16, .50), (80, .15))):
    for j, seed in enumerate(SEEDS):
        cell = f'sbm{d}r{round(100*r):02}'
        SPECS.append(Spec(f'{cell}_{seed}', cell, 1 + 3*i + j, seed, d, r, i < 2, i < 2))
for j, seed in enumerate(SEEDS):
    SPECS.append(Spec(f'ba8_{seed}', 'ba8', 13+j, seed, stress=True))


def rng(spec: Spec, phase: int, draw: int, stream: int) -> np.random.Generator:
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence([ROOT_SEED, spec.index, phase, draw, stream])))


def fetch(path: Path) -> None:
    if path.exists():
        if hashlib.sha256(path.read_bytes()).hexdigest() != SHA:
            raise ValueError(f'Wrong Stanford3 checksum: {path}')
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(URL, timeout=45) as response:
        content = response.read()
    if hashlib.sha256(content).hexdigest() != SHA:
        raise ValueError(f'Wrong downloaded Stanford3 checksum from {URL}')
    path.write_bytes(content)


def hash_arrays(*arrays: np.ndarray) -> str:
    h = hashlib.sha256()
    for a in arrays:
        h.update(np.asarray(a, dtype='<i8').tobytes())
    return h.hexdigest()


def readonly_stats(x: np.ndarray) -> dict:
    return dict(min=float(x.min()), mean=float(x.mean()), sd=float(x.std()),
                p01=float(np.quantile(x, .01)), p05=float(np.quantile(x, .05)),
                median=float(np.median(x)), p95=float(np.quantile(x, .95)),
                p99=float(np.quantile(x, .99)), max=float(x.max()))


@dataclass
class Partition:
    labels: np.ndarray
    k: np.ndarray
    info: dict
    ht_weights: np.ndarray


def describe_partition(adj: sparse.csr_matrix, degree: np.ndarray, labels: np.ndarray, name: str) -> Partition:
    n = len(degree)
    if name == 'node':
        rho, concentration, k = np.ones(n), 1 / degree, degree + 1
    else:
        nc = int(labels.max()) + 1
        # Integer counts in row i for all labels c among its neighbors.
        label_indicator = sparse.csr_matrix((np.ones(n, dtype=np.int32), (np.arange(n), labels)), shape=(n, nc))
        neighbor_label_counts = (adj @ label_indicator).toarray()
        own = neighbor_label_counts[np.arange(n), labels].copy()
        neighbor_label_counts[np.arange(n), labels] = 0
        k = 1 + np.count_nonzero(neighbor_label_counts, axis=1)
        rho = (degree - own) / degree
        concentration = np.einsum('ij,ij->i', neighbor_label_counts, neighbor_label_counts) / degree**2
    with np.errstate(divide='ignore', over='ignore'):
        ht_weights = np.exp2(k - np.log2(n))  # includes 1/n; not clipped if overflow
    sizes = np.bincount(labels)
    info = dict(name=name, part_sha=hash_arrays(labels), labels=len(sizes), size=readonly_stats(sizes),
                sizes=(sizes.tolist() if name != 'node' else None),
                no_arm_probability=float(np.exp2(1. - len(sizes))),
                cut_fraction=float(np.dot(degree, rho) / degree.sum()), cross_mass=readonly_stats(rho),
                cross_concentration=readonly_stats(concentration), k=readonly_stats(k),
                expected_exact_each_arm=float(np.exp2(-k.astype(float)).sum()),
                log10_ht_residual_mse_lower=float((np.log(.5) - 2*np.log(n) + logsumexp(k*np.log(2))) / np.log(10)))
    if name != 'node':
        info['k_histogram'] = np.bincount(k).tolist()
    protected = rho == 0
    info.update(protected_rows=int(protected.sum()),
                protected_by_label=(np.bincount(labels[protected], minlength=len(sizes)).tolist() if name != 'node' else None))
    for t in T_GRID:
        near = rho < t
        tag = str(t).replace('.', 'p')
        info[f'guaranteed_u_lt_{tag}_rows'] = int(near.sum())
        info[f'guaranteed_u_lt_{tag}_by_label'] = np.bincount(labels[near], minlength=len(sizes)).tolist() if name != 'node' else None
        # Conservative weighted-Hoeffding certificate from the original analysis protocol.
        use = (rho / 2 > t) & (concentration > 0)
        ub = np.ones(n)
        ub[use] = np.exp(-2 * (rho[use] / 2 - t)**2 / concentration[use])
        info[f'hoeffding_invisible_lb_{tag}'] = float(max(0., 1. - ub.sum()))
    return Partition(labels, k, info, ht_weights)


@dataclass
class Graph:
    spec: Spec
    ids: np.ndarray
    adj: sparse.csr_matrix
    d: np.ndarray
    x: np.ndarray
    walk: sparse.csr_matrix
    fold: np.ndarray
    partitions: list[Partition]
    info: dict


def load_graph(spec: Spec, archive: Path) -> Graph:
    if spec.name == 'stanford3':
        fetch(archive)
        with zipfile.ZipFile(archive) as z:
            with z.open('socfb-Stanford3.mtx') as f:
                a = mmread(f).tocsr()
    else:
        n = N_BLOCKS * BLOCK_SIZE
        if spec.degree:
            p_in = spec.degree * (1 - spec.mix) / (BLOCK_SIZE - 1)
            p_out = spec.degree * spec.mix / (n - BLOCK_SIZE)
            p = np.full((N_BLOCKS, N_BLOCKS), p_out)
            np.fill_diagonal(p, p_in)
            g = nx.stochastic_block_model([BLOCK_SIZE]*N_BLOCKS, p.tolist(), seed=spec.seed, sparse=True)
        else:
            g = nx.barabasi_albert_graph(n, 8, seed=spec.seed)
        a = nx.to_scipy_sparse_array(g, nodelist=range(n), dtype=np.int32, format='csr')
    # Sorted CSR defines canonical vertex order after cleaning.
    a = sparse.csr_matrix(a, dtype=np.int32)
    raw_shape, raw_nnz, raw_diag = a.shape[0], a.nnz, int(np.count_nonzero(a.diagonal()))
    a.setdiag(0)
    a.eliminate_zeros()
    a = a.maximum(a.T)
    a.sum_duplicates()
    a.data.fill(1)
    ids = np.flatnonzero(np.diff(a.indptr)).astype(np.int32)
    a = a[ids, :][:, ids].tocsr()
    a.sort_indices()
    degree = np.diff(a.indptr).astype(np.int32)
    if spec.degree:
        labels = ids // BLOCK_SIZE
        partition_method = 'planted_sbm'
    else:
        cadj = pymetis.CSRAdjacency(a.indptr, a.indices)
        _, labels = pymetis.part_graph(N_BLOCKS, adjacency=cadj, recursive=False, options=pymetis.Options(seed=795))
        partition_method = 'pymetis_direct_kway_seed795'
    labels = np.asarray(labels, dtype=np.int32)
    if len(np.unique(labels)) != N_BLOCKS:
        raise ValueError(f'Expected {N_BLOCKS} nonempty labels for {spec.name}')
    partitions = [describe_partition(a, degree, np.arange(len(degree)), 'node'),
                  describe_partition(a, degree, labels, 'aligned')]
    for sh in range(8):
        perm = rng(spec, 0, sh, 1).permutation(labels)
        partitions.append(describe_partition(a, degree, perm, f'shuffle{sh}'))
    folds = np.empty(len(degree), dtype=np.uint8)
    folds[rng(spec, 0, 0, 2).permutation(len(degree))] = np.arange(len(degree)) % 5
    walk = a.multiply((1./degree)[:, None]).tocsr()
    arith_return = (a @ (1./degree)) / degree  # diag(P^2), for a symmetric graph
    x = np.log1p(degree)
    x = (x-x.mean())/x.std() if x.std() else np.zeros_like(x)
    info = dict(graph=spec.name, cell=spec.cell, graph_seed=spec.seed, core=spec.core, stress=spec.stress,
                graph_sha=hash_arrays(ids, a.indptr, a.indices), fold_sha=hash_arrays(folds),
                n_raw=raw_shape, raw_nnz_before_cleaning=raw_nnz, self_loops_dropped=raw_diag,
                isolates_dropped=raw_shape-len(ids), n=len(ids), edges=a.nnz//2,
                degree=readonly_stats(degree), walk2_return=readonly_stats(arith_return),
                partition_method=partition_method, partitions=[p.info for p in partitions])
    return Graph(spec, ids, a, degree, x, walk, folds, partitions, info)


def write_json(path: Path, data: dict) -> None:
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + '\n')
    tmp.replace(path)
