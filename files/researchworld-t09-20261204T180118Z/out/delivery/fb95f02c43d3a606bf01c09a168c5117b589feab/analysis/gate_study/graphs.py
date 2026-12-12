"""Frozen graph suite, acquisition, and graph-aligned/size-matched partitions."""
from dataclasses import dataclass
from pathlib import Path
import gzip
import hashlib
import shutil
import urllib.request
import zipfile

import networkx as nx
import numpy as np
import pymetis
from scipy import sparse
from scipy.io import mmread


SOURCES = {
    "snap": ("facebook_combined.txt.gz", "https://snap.stanford.edu/data/facebook_combined.txt.gz",
             "125e84db872eeba443d270c70315c256b0af43a502fcfe51f50621166ad035d7"),
    "stanford3": ("socfb-Stanford3.zip", "https://nrvis.com/download/data/socfb/socfb-Stanford3.zip",
                  "b1221e414dbaf3278468f60881bac932e935b8813020157bc6fb3823f5e8720d"),
}


@dataclass(frozen=True)
class Spec:
    id: int
    family: str
    n_nominal: int
    d_nominal: int | None
    graph_rep: int

    @property
    def name(self):
        return f"{self.family}-{self.n_nominal}-{self.d_nominal}-{self.graph_rep}"


def suite():
    cells = [("regular", n, d, r) for n in (1024, 4096, 16384)
             for d in (8, 32, 128) for r in range(3)]
    cells += [(family, 4096, 32, r) for family in ("ws", "sbm", "ba") for r in range(3)]
    cells += [("snap", 4039, None, 0), ("stanford3", 11586, None, 0)]
    return [Spec(i, *t) for i, t in enumerate(cells)]


def rng(*key):
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence([20261103, *key])))


def acquire(family, datadir, download=False):
    fn, url, digest = SOURCES[family]
    path = Path(datadir) / fn
    if not path.exists() and download:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_name(fn + ".incomplete")
        with urllib.request.urlopen(url, timeout=120) as src, temp.open("wb") as dst:
            shutil.copyfileobj(src, dst)
        if hashlib.sha256(temp.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Bad SHA-256 for {temp}")
        temp.replace(path)
    if not path.exists():
        raise FileNotFoundError(f"{path}; run python -m gate_study.download --data-dir {datadir}")
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Bad SHA-256 for {path}")
    return path


def graph(spec, datadir):
    n, d, f = spec.n_nominal, spec.d_nominal, spec.family
    seed = int(rng(1, spec.id).integers(2**31))
    if f == "snap":
        with gzip.open(acquire(f, datadir), "rt") as stream:
            edge = np.loadtxt(stream, dtype=np.int32)
        A = sparse.csr_matrix((np.ones(len(edge)), edge.T), shape=(n, n))
    elif f == "stanford3":
        with zipfile.ZipFile(acquire(f, datadir)) as archive:
            with archive.open("socfb-Stanford3.mtx") as stream:
                A = sparse.csr_matrix(mmread(stream), dtype=float)
        if A.shape != (n, n):
            raise ValueError(A.shape)
    else:
        if f == "regular":
            G = nx.random_regular_graph(d, n, seed=seed)
        elif f == "ws":
            G = nx.watts_strogatz_graph(n, d, 0.05, seed=seed)
        elif f == "sbm":
            B = 20
            sizes = [n // B + (j < n % B) for j in range(B)]
            p = np.full((B, B), 0.15 * d / (n - n / B))
            np.fill_diagonal(p, 0.85 * d / (n / B - 1))
            G = nx.stochastic_block_model(sizes, p, seed=seed)
        elif f == "ba":
            G = nx.barabasi_albert_graph(n, d // 2, seed=seed)
        else:
            raise ValueError(f)
        A = sparse.csr_matrix(nx.to_scipy_sparse_array(G, nodelist=range(n), dtype=float))
    # Unweighted, undirected, simple. Keep components and IDs; drop isolates explicitly.
    A = (A + A.T).tocsr()
    A.setdiag(0)
    A.eliminate_zeros()
    A.data[:] = 1
    A.sort_indices()
    keep = np.diff(A.indptr) > 0
    if not np.all(keep):
        A = A[keep][:, keep].tocsr()
    return A, seed


def partition(A, k, seed):
    result = pymetis.part_graph(k, adjacency=pymetis.CSRAdjacency(A.indptr, A.indices),
                                recursive=False,
                                options=pymetis.Options(seed=seed, ncuts=2, ufactor=30))
    labels = np.asarray(result.vertex_part, dtype=np.int32)
    if len(np.unique(labels)) != k:
        raise ValueError("METIS returned empty groups")
    return labels


def cut_fraction(A, labels):
    return np.mean(np.repeat(labels, np.diff(A.indptr)) != labels[A.indices])
