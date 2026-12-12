"""Measured step time per (p, d): ms per model-step of training (S seeds batched, 1 thread) and ms per model-evaluation of the full p^2 table.
Wall-clock and process-CPU time both (the host is shared and saturated). usage: python -m grok.steptime OUT.jsonl"""
import sys, time, json, torch
sys.path.insert(0, "/hutian/repo")
from grok.core import *
torch.set_num_threads(1)

def bench(p, d, f, S=4, steps=60, head_dim=16, mlp_mult=4, reps=3):
    dh = min(head_dim, d); H = d // dh; m = mlp_mult * d; n = int(round(f * p * p))
    P = {k: torch.stack([init_params(s, p + 1, d, H, dh, m, p)[k] for s in range(S)]).requires_grad_(True) for k in PARAM_NAMES}
    x = torch.cat([torch.randint(0, p, (S, n, 2)), torch.full((S, n, 1), p)], 2); y = torch.randint(0, p, (S, n))
    xa = torch.cat([torch.stack(torch.meshgrid(torch.arange(p), torch.arange(p), indexing="ij"), -1).reshape(-1, 2), torch.full((p * p, 1), p)], 1)[None].expand(S, -1, -1)
    M1 = {k: torch.zeros_like(v) for k, v in P.items()}
    def step():
        lg = forward(P, x, H, dh); loss = F.cross_entropy(lg.reshape(-1, p), y.reshape(-1))
        g = torch.autograd.grad(loss, [P[k] for k in PARAM_NAMES])
        with torch.no_grad():
            for k, gg in zip(PARAM_NAMES, g): P[k].mul_(1 - 1e-6); M1[k].mul_(.9).add_(gg, alpha=.1); P[k].addcdiv_(M1[k], (gg * gg).sqrt().add_(1e-8), value=-1e-9)
    out = []
    for _ in range(3): step()
    for r in range(reps):
        t = time.perf_counter(); c = time.process_time()
        for _ in range(steps): step()
        tw = (time.perf_counter() - t) / steps / S; tc = (time.process_time() - c) / steps / S
        with torch.no_grad():
            t = time.perf_counter(); c = time.process_time()
            for _ in range(3): forward(P, xa, H, dh)
            ew = (time.perf_counter() - t) / 3 / S; ec = (time.process_time() - c) / 3 / S
        out.append(dict(p=p, d=d, n=n, S=S, rep=r, train_wall_ms=1e3 * tw, train_cpu_ms=1e3 * tc, eval_wall_ms=1e3 * ew, eval_cpu_ms=1e3 * ec, load1=float(open("/proc/loadavg").read().split()[0]), params=sum(v[0].numel() for v in P.values())))
    return out

if __name__ == "__main__":
    with open(sys.argv[1], "w") as fo:
        for p in (31, 53, 97):
            for d in (8, 16, 32, 64, 128, 256):
                for f in (0.3,):
                    for r in bench(p, d, f, steps=30 if d >= 128 else 60):
                        fo.write(json.dumps(r) + "\n"); fo.flush()
                        print(r, flush=True)
