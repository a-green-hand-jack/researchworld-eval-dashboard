"""Pilot: one grokking run with the parameter norm logged. Not the study's sweep code.
usage: pilot.py arch(mlp|tf) p f d wd lr steps seed out.json [init_scale] [rescale_step rescale_s [lr_mult wd_mult]]"""
import sys, json, time, math, torch, torch.nn as nn
arch, p, f, d, wd, lr, steps, seed, out = sys.argv[1], int(sys.argv[2]), float(sys.argv[3]), int(sys.argv[4]), float(sys.argv[5]), float(sys.argv[6]), int(sys.argv[7]), int(sys.argv[8]), sys.argv[9]
alpha = float(sys.argv[10]) if len(sys.argv) > 10 else 1.0
rs_step, rs_s = (int(sys.argv[11]), float(sys.argv[12])) if len(sys.argv) > 12 else (-1, 1.0)
lr_m, wd_m = (float(sys.argv[13]), float(sys.argv[14])) if len(sys.argv) > 14 else (1.0, 1.0)
torch.set_num_threads(1); torch.manual_seed(seed)
g = torch.Generator().manual_seed(1000 + seed)
a = torch.arange(p).repeat_interleave(p); b = torch.arange(p).repeat(p); y = (a + b) % p
perm = torch.randperm(p * p, generator=g); ntr = int(f * p * p)
tr, va = perm[:ntr], perm[ntr:]
X = torch.stack([a, b], 1)
class TF(nn.Module):
    def __init__(s, d):
        super().__init__(); s.e = nn.Embedding(p + 1, d); s.pos = nn.Parameter(torch.randn(3, d) * .02)
        s.l = nn.TransformerEncoderLayer(d, max(2, d // 16), 4 * d, 0.0, batch_first=True, norm_first=True); s.o = nn.Linear(d, p)
    def forward(s, x):
        x = torch.cat([x, torch.full((len(x), 1), p)], 1); return s.o(s.l(s.e(x) + s.pos)[:, -1])
class MLP(nn.Module):
    def __init__(s, d):
        super().__init__(); s.e = nn.Embedding(p, d); s.f = nn.Sequential(nn.Linear(2 * d, 4 * d), nn.ReLU(), nn.Linear(4 * d, p))
    def forward(s, x): return s.f(torch.cat([s.e(x[:, 0]), s.e(x[:, 1])], -1))
m = (TF if arch == "tf" else MLP)(d)
with torch.no_grad():
    for q in m.parameters(): q.mul_(alpha)
opt = torch.optim.AdamW(m.parameters(), lr, betas=(0.9, 0.98), weight_decay=wd)
nrm = lambda: math.sqrt(sum((q ** 2).sum().item() for q in m.parameters()))
log = []; t_fit = t_gen = None; ev = 50
for t in range(steps + 1):
    if t % ev == 0:
        with torch.no_grad():
            lt = m(X[tr]); lv = m(X[va])
            at = (lt.argmax(1) == y[tr]).float().mean().item(); av = (lv.argmax(1) == y[va]).float().mean().item()
            ls = nn.functional.cross_entropy(lt, y[tr]).item(); lvl = nn.functional.cross_entropy(lv, y[va]).item()
        log.append([t, at, av, ls, lvl, nrm()])
        if t_fit is None and at >= .99: t_fit = t
        if t_gen is None and av >= .99: t_gen = t
        if t % 1000 == 0: print(t, round(at, 3), round(av, 3), round(ls, 4), round(log[-1][5], 2), flush=True)
        if t_gen is not None and t >= t_gen + 500: break
    if t == rs_step:
        with torch.no_grad():
            for q in m.parameters(): q.mul_(rs_s)
        for gr in opt.param_groups: gr['lr'] *= lr_m; gr['weight_decay'] *= wd_m
    loss = nn.functional.cross_entropy(m(X[tr]), y[tr]); opt.zero_grad(); loss.backward(); opt.step()
json.dump(dict(args=sys.argv[1:], t_fit=t_fit, t_gen=t_gen, log=log), open(out, "w"))
print("DONE", t_fit, t_gen, flush=True)
