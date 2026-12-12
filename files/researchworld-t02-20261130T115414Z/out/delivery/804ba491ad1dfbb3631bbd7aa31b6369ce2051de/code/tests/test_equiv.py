"""Equivalence of the batched engine with the pilot's reference modules and torch.optim.AdamW.
Run: python3 -I -m pytest tests -q   (from the repo root) or python3 tests/test_equiv.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import torch
from grokscale import models as M
from grokscale.train import adamw_step


def _check_fwd(arch, p, d, seeds):
    P = M.init_batch(arch, p, d, seeds)
    g = torch.Generator().manual_seed(0)
    a = torch.randint(0, p, (len(seeds), 50), generator=g); b = torch.randint(0, p, (len(seeds), 50), generator=g)
    out = M.FWD[arch](P, a, b)
    for i, sd in enumerate(seeds):
        ref = M.ref_model(arch, p, d, sd)
        r = ref(torch.stack([a[i], b[i]], 1))
        err = (r - out[i]).abs().max().item()
        assert err < 2e-4 * max(1, r.abs().max().item()), (arch, d, sd, err)


def test_forward_mlp():
    _check_fwd("mlp", 23, 16, [0, 1, 7])


def test_forward_tf():
    _check_fwd("tf", 23, 32, [0, 5]); _check_fwd("tf", 23, 64, [3])


def test_adamw_trajectory():
    """100 AdamW steps of the batched engine == torch.optim.AdamW on the reference module (same data)."""
    for arch, d in (("mlp", 16), ("tf", 32)):
        p = 23; seed = 4
        g = torch.Generator().manual_seed(1)
        a = torch.randint(0, p, (200,), generator=g); b = torch.randint(0, p, (200,), generator=g); y = (a + b) % p
        ref = M.ref_model(arch, p, d, seed)
        opt = torch.optim.AdamW(ref.parameters(), 1e-3, betas=(0.9, 0.98), weight_decay=1.0)
        P = M.init_batch(arch, p, d, [seed])
        st = {k: (torch.zeros_like(v), torch.zeros_like(v)) for k, v in P.items()}
        lr = torch.tensor([1e-3]); wd = torch.tensor([1.0])
        for t in range(1, 101):
            loss = torch.nn.functional.cross_entropy(ref(torch.stack([a, b], 1)), y); opt.zero_grad(); loss.backward(); opt.step()
            out = M.FWD[arch](P, a[None], b[None])
            l2 = torch.nn.functional.cross_entropy(out[0], y)
            for v in P.values(): v.grad = None
            l2.backward(); adamw_step(P, st, t, lr, wd)
        out = M.FWD[arch](P, a[None], b[None])[0]; r = ref(torch.stack([a, b], 1))
        assert (out - r).abs().max().item() < 5e-3, (arch, (out - r).abs().max().item())
        n1 = sum((q ** 2).sum() for q in ref.parameters()).sqrt().item()
        n2 = sum((v.detach() ** 2).sum() for v in P.values()).sqrt().item()
        assert abs(n1 - n2) / n1 < 1e-4, (arch, n1, n2)


if __name__ == "__main__":
    test_forward_mlp(); test_forward_tf(); test_adamw_trajectory(); print("ok")
