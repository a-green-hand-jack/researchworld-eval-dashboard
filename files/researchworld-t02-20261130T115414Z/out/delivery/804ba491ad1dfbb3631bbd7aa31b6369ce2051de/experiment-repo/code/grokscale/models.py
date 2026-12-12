"""Batched models: S independent models trained side by side with the same shapes.

Every parameter carries a leading dimension S (one slice per run).  The two architectures
are exact re-implementations (checked in tests/test_equiv.py) of the reference modules
used by the reference pilot implementation:

  mlp: Embedding(p,d) for a and b -> concat -> Linear(2d,4d) -> ReLU -> Linear(4d,p)
  tf : 1-layer pre-LN transformer (nn.TransformerEncoderLayer, norm_first, heads=max(2,d//16),
       d_mlp=4d, no dropout, no final LN), tokens (a, b, '='), learned positions,
       readout Linear(d,p) on the '=' position.

Speed-ups that do not change the function: the first MLP layer is applied to the p embedding
rows once (A=E W1a, B=E W1b) and gathered; in the transformer only the '=' position is read
out, its query is input independent, and K/V of the a- and b-positions are per-token tables.
"""
import math
import torch
import torch.nn as nn
import torch.nn.functional as F


# ----------------------------------------------------------------------------- reference modules
class RefTF(nn.Module):
    """The pilot's transformer (reference pilot script), kept for equivalence tests."""
    def __init__(s, p, d):
        super().__init__(); s.p = p
        s.e = nn.Embedding(p + 1, d); s.pos = nn.Parameter(torch.randn(3, d) * .02)
        s.l = nn.TransformerEncoderLayer(d, max(2, d // 16), 4 * d, 0.0, batch_first=True, norm_first=True)
        s.o = nn.Linear(d, p)

    def forward(s, x):
        x = torch.cat([x, torch.full((len(x), 1), s.p, dtype=x.dtype)], 1)
        return s.o(s.l(s.e(x) + s.pos)[:, -1])


class RefMLP(nn.Module):
    def __init__(s, p, d):
        super().__init__(); s.e = nn.Embedding(p, d)
        s.f = nn.Sequential(nn.Linear(2 * d, 4 * d), nn.ReLU(), nn.Linear(4 * d, p))

    def forward(s, x):
        return s.f(torch.cat([s.e(x[:, 0]), s.e(x[:, 1])], -1))


def ref_model(arch, p, d, seed):
    torch.manual_seed(seed)
    return (RefTF if arch == "tf" else RefMLP)(p, d)


# ----------------------------------------------------------------------------- parameter packing
def pack(arch, ref):
    """Reference module -> dict of tensors (no batch dim).  Linear weights stored [in,out]."""
    if arch == "mlp":
        l1, l2 = ref.f[0], ref.f[2]
        return dict(E=ref.e.weight, W1=l1.weight.T, b1=l1.bias, W2=l2.weight.T, b2=l2.bias)
    a = ref.l.self_attn
    return dict(E=ref.e.weight, pos=ref.pos, Wqkv=a.in_proj_weight.T, bqkv=a.in_proj_bias,
                Wo=a.out_proj.weight.T, bo=a.out_proj.bias,
                g1=ref.l.norm1.weight, c1=ref.l.norm1.bias, g2=ref.l.norm2.weight, c2=ref.l.norm2.bias,
                Wf1=ref.l.linear1.weight.T, bf1=ref.l.linear1.bias, Wf2=ref.l.linear2.weight.T, bf2=ref.l.linear2.bias,
                Wout=ref.o.weight.T, bout=ref.o.bias)


def init_batch(arch, p, d, seeds, alpha=None):
    """Params for S runs, each initialised exactly as the pilot does for that seed
    (torch.manual_seed(seed); module construction), then every parameter multiplied by alpha[i]."""
    per = []
    for sd in seeds:
        with torch.no_grad():
            per.append({k: v.detach().clone() for k, v in pack(arch, ref_model(arch, p, d, sd)).items()})
    out = {k: torch.stack([q[k] for q in per]).contiguous() for k in per[0]}
    if alpha is not None:
        al = torch.as_tensor(alpha, dtype=torch.float32)
        for k in out:
            out[k] = out[k] * al.view(-1, *([1] * (out[k].dim() - 1)))
    for v in out.values():
        v.requires_grad_(True)
    return out


def n_params(arch, p, d):
    return sum(v.numel() for v in pack(arch, ref_model(arch, p, d, 0)).values())


# ----------------------------------------------------------------------------- forward
def _gather(T, idx):
    """T [S,P,...], idx [S,N] -> [S,N,...]"""
    S = T.shape[0]
    return T[torch.arange(S)[:, None], idx]


def fwd_mlp(P, a, b):
    d = P["E"].shape[2]
    A = torch.bmm(P["E"], P["W1"][:, :d]); B = torch.bmm(P["E"], P["W1"][:, d:])
    h = F.relu(_gather(A, a) + _gather(B, b) + P["b1"][:, None])
    return torch.bmm(h, P["W2"]) + P["b2"][:, None]


def _ln(x, g, c, eps=1e-5):
    mu = x.mean(-1, keepdim=True); var = ((x - mu) ** 2).mean(-1, keepdim=True)
    return (x - mu) / torch.sqrt(var + eps) * g + c


def fwd_tf(P, a, b):
    S, p1, d = P["E"].shape; p = p1 - 1; H = max(2, d // 16); dh = d // H
    E, pos = P["E"], P["pos"]
    g1, c1 = P["g1"][:, None], P["c1"][:, None]
    # per-token tables (position 0 holds a, 1 holds b) and the constant '=' token at position 2
    u0 = _ln(E[:, :p] + pos[:, 0:1], g1, c1); u1 = _ln(E[:, :p] + pos[:, 1:2], g1, c1)
    x2 = E[:, p] + pos[:, 2]                                   # [S,d]
    u2 = _ln(x2, P["g1"], P["c1"])[:, None]                    # [S,1,d]
    Wq, Wk, Wv = P["Wqkv"][:, :, :d], P["Wqkv"][:, :, d:2 * d], P["Wqkv"][:, :, 2 * d:]
    bq, bk, bv = P["bqkv"][:, None, :d], P["bqkv"][:, None, d:2 * d], P["bqkv"][:, None, 2 * d:]
    q = (torch.bmm(u2, Wq) + bq).view(S, 1, H, dh) / math.sqrt(dh)
    K0 = (torch.bmm(u0, Wk) + bk).view(S, p, H, dh); V0 = torch.bmm(u0, Wv) + bv
    K1 = (torch.bmm(u1, Wk) + bk).view(S, p, H, dh); V1 = torch.bmm(u1, Wv) + bv
    K2 = (torch.bmm(u2, Wk) + bk).view(S, 1, H, dh); V2 = (torch.bmm(u2, Wv) + bv)       # [S,1,d]
    s0 = (K0 * q).sum(-1); s1 = (K1 * q).sum(-1); s2 = (K2 * q).sum(-1)                  # [S,p,H],[S,p,H],[S,1,H]
    N = a.shape[1]
    sc = torch.stack([_gather(s0, a), _gather(s1, b), s2.expand(S, N, H)], -1)           # [S,N,H,3]
    w = torch.softmax(sc, -1)
    ctx = (w[..., 0:1] * _gather(V0, a).view(S, N, H, dh) + w[..., 1:2] * _gather(V1, b).view(S, N, H, dh)
           + w[..., 2:3] * V2.view(S, 1, H, dh)).reshape(S, N, d)
    h = x2[:, None] + torch.bmm(ctx, P["Wo"]) + P["bo"][:, None]
    z = _ln(h, P["g2"][:, None], P["c2"][:, None])
    h = h + torch.bmm(F.relu(torch.bmm(z, P["Wf1"]) + P["bf1"][:, None]), P["Wf2"]) + P["bf2"][:, None]
    return torch.bmm(h, P["Wout"]) + P["bout"][:, None]


FWD = {"mlp": fwd_mlp, "tf": fwd_tf}

# parameter groups for the norm decomposition logged every eval
GROUPS = {"mlp": {"emb": ["E"], "hid": ["W1", "b1"], "out": ["W2", "b2"]},
          "tf": {"emb": ["E", "pos"], "attn": ["Wqkv", "bqkv", "Wo", "bo", "g1", "c1"],
                 "mlp": ["g2", "c2", "Wf1", "bf1", "Wf2", "bf2"], "out": ["Wout", "bout"]}}


def sqnorms(P, names):
    return sum((P[k].detach() ** 2).flatten(1).sum(1) for k in names)
