"""Batched full-batch AdamW training of S independent runs (same arch, p, d, #train pairs).

A run is a dict (see `defaults`).  Everything that differs between runs of a batch (seed, lr, wd,
init scale alpha, task/labels, split, one optional intervention event) is per-run state; finished
runs are written out immediately and removed from the batch.
"""
import json, math, os, time, sys
import torch
import torch.nn.functional as F
from . import models as M

BETAS = (0.9, 0.98); EPS = 1e-8
EVAL_EVERY = 50
DEFAULTS = dict(arch="mlp", p=97, d=128, f=0.3, op="add", seed=0, lr=1e-3, wd=1.0, alpha=1.0,
                cap=30000, post=500, stop="gen", crit=0.99, event=None, task="op", n_pairs=None, tag="",
                param="standard", arm="main")
MUP_D0 = 128        # reference width at which the mu-P-like parametrization coincides with the standard one
MUP_PARAMS = ("mup", "mup_lr")   # mup: Adam step of W1, W2 x D0/d, decay unchanged (eta*lambda fixed); mup_lr: the decay of W1, W2 is scaled too
MUP_KEYS = {"mlp": ("W1", "W2")}   # matrix-like weights whose Adam step size is scaled by MUP_D0/d


def make_labels(op, p):
    a = torch.arange(p).repeat_interleave(p); b = torch.arange(p).repeat(p)
    y = {"add": (a + b) % p, "sub": (a - b) % p, "mul": (a * b) % p, "sq": (a * a + b * b) % p}[op]
    return y.view(p, p)


def make_data(r):
    """Labels table Y[p,p], train pair indices (a*p+b), by the pilot's rule: randperm(p^2, seed 1000+seed), first int(f p^2)."""
    p = r["p"]; g = torch.Generator().manual_seed(1000 + r["seed"])
    perm = torch.randperm(p * p, generator=g)
    if r["task"] == "op":
        Y = make_labels(r["op"], p); ntr = int(r["f"] * p * p)
    elif r["task"] == "random_op":      # unstructured control: random table, same split rule
        Y = torch.randint(0, p, (p, p), generator=torch.Generator().manual_seed(5000 + r["seed"])); ntr = int(r["f"] * p * p)
    elif r["task"] == "random_labels":  # capacity probe: n_pairs random inputs with random labels
        Y = torch.randint(0, p, (p, p), generator=torch.Generator().manual_seed(7000 + r["seed"])); ntr = int(r["n_pairs"])
    else:
        raise ValueError(r["task"])
    return Y, perm[:ntr]


def adamw_step(P, st, t, lr, wd, lrm=None, dcm=None):
    """torch.optim.AdamW semantics (decoupled decay first), per-run lr and wd (tensors [S]).
    lrm: optional {param name: [S] multiplier} on the Adam step size only; the decay factor 1 - lr*wd
    always uses the base lr (so the weight-decay time unit eta*lambda is the same for every group),
    unless dcm (same keys) is given: then the decay factor of that key is 1 - lr*wd*dcm[k] (what AdamW with a per-group lr does)."""
    bc1 = 1 - BETAS[0] ** t; bc2 = 1 - BETAS[1] ** t
    with torch.no_grad():
        for k, v in P.items():
            sh = (-1,) + (1,) * (v.dim() - 1)
            g = v.grad
            m, s = st[k]
            v.mul_(1 - (lr * wd * (dcm[k] if dcm is not None and k in dcm else 1.0)).view(sh))
            m.mul_(BETAS[0]).add_(g, alpha=1 - BETAS[0]); s.mul_(BETAS[1]).addcmul_(g, g, value=1 - BETAS[1])
            den = (s.sqrt() / math.sqrt(bc2)).add_(EPS)
            step = lr if lrm is None or k not in lrm else lr * lrm[k]
            v.sub_((step.view(sh) / bc1) * (m / den))
            v.grad = None


def total_norm(P):
    return torch.sqrt(sum((v.detach() ** 2).flatten(1).sum(1) for v in P.values()))


def round5(x):
    return float(f"{x:.5g}")


def run_batch(runs, sink, threads=None, verbose=True, tag="", ckpt=None, ckpt_every=1000):
    """runs: list of run dicts sharing arch,p,d,ntr,cap,stop.  sink(result_dict) called as each run finishes.
    ckpt: optional path; the full state of the active runs is saved there every ckpt_every steps and
    restored on start (runs finished after the last save are the caller's to skip, see run.py)."""
    if threads: torch.set_num_threads(threads)
    runs = [{**DEFAULTS, **r} for r in runs]
    r0 = runs[0]; arch, p, d, cap = r0["arch"], r0["p"], r0["d"], r0["cap"]
    S = len(runs)
    P = M.init_batch(arch, p, d, [r["seed"] for r in runs], [r["alpha"] for r in runs])
    st = {k: (torch.zeros_like(v), torch.zeros_like(v)) for k, v in P.items()}
    data = [make_data(r) for r in runs]
    Y = torch.stack([y for y, _ in data]); TR = torch.stack([t for _, t in data])    # [S,p,p], [S,N]
    ta, tb = TR // p, TR % p
    ty = torch.gather(Y.view(S, p * p), 1, TR)
    trmask = torch.zeros(S, p * p, dtype=torch.bool); trmask.scatter_(1, TR, True)
    vamask = ~trmask
    ntr = trmask.sum(1).float(); nva = vamask.sum(1).float().clamp(min=1)
    Yflat = Y.view(S, p * p)
    ga = torch.arange(p * p) // p; gb = torch.arange(p * p) % p
    gaS = ga[None].expand(S, -1); gbS = gb[None].expand(S, -1)
    lr = torch.tensor([r["lr"] for r in runs]); wd = torch.tensor([r["wd"] for r in runs])
    lrm = dcm = None
    if any(r["param"] in MUP_PARAMS for r in runs):
        lrm = {k: torch.tensor([MUP_D0 / d if r["param"] in MUP_PARAMS else 1.0 for r in runs]) for k in MUP_KEYS[arch]}
        if any(r["param"] == "mup_lr" for r in runs):      # the decay factor of the scaled matrices follows the scaled lr
            dcm = {k: torch.tensor([MUP_D0 / d if r["param"] == "mup_lr" else 1.0 for r in runs]) for k in MUP_KEYS[arch]}
    fwd = M.FWD[arch]
    gnames = list(M.GROUPS[arch])
    ids = list(range(S))                    # index into runs of the active slice
    t_fit = {i: None for i in ids}; t_gen = {i: None for i in ids}; norm_fit = {i: None for i in ids}
    norm_gen = {i: None for i in ids}; logs = {i: [] for i in ids}
    clampR = torch.full((S,), float("inf")); events = [r["event"] for r in runs]
    pending_event = [e is not None for e in events]
    t0 = time.time(); fit_crit = torch.tensor([r["crit"] for r in runs])
    t_start = 0

    def finish(j, status, t):
        i = ids[j]; r = runs[i]
        res = dict(id=run_id(r), spec={k: v for k, v in r.items()}, status=status, t_stop=t,
                   t_fit=t_fit[i], t_gen=t_gen[i], norm_fit=norm_fit[i], norm_gen=norm_gen[i],
                   n_params=M.n_params(arch, p, d), gnames=gnames, log=logs[i], wall=time.time() - t0, batch=S)
        sink(res)

    def compact(keep):
        """Keep only the active slices j in `keep` (positions in ids)."""
        nonlocal P, st, ta, tb, ty, trmask, vamask, ntr, nva, Yflat, gaS, gbS, lr, wd, clampR, fit_crit, ids, lrm, dcm
        kt = torch.tensor(keep)
        P = {k: v.detach()[kt].clone().requires_grad_(True) for k, v in P.items()}
        st = {k: (m[kt].clone(), s_[kt].clone()) for k, (m, s_) in st.items()}
        ta, tb, ty = ta[kt], tb[kt], ty[kt]; trmask, vamask = trmask[kt], vamask[kt]; ntr, nva = ntr[kt], nva[kt]
        Yflat = Yflat[kt]; gaS, gbS = gaS[kt], gbS[kt]; lr, wd, clampR = lr[kt], wd[kt], clampR[kt]; fit_crit = fit_crit[kt]
        if lrm is not None: lrm = {k: v[kt] for k, v in lrm.items()}
        if dcm is not None: dcm = {k: v[kt] for k, v in dcm.items()}
        ids = [ids[j] for j in keep]

    if ckpt and os.path.exists(ckpt):
        ck = torch.load(ckpt)
        keep = [j for j, i in enumerate(ids) if run_id(runs[i]) in ck["rids"]]
        compact(keep)                       # same order as at save time (ids ascending)
        for k in P:
            with torch.no_grad():
                P[k].copy_(ck["P"][k]); st[k][0].copy_(ck["m"][k]); st[k][1].copy_(ck["s"][k])
        lr.copy_(ck["lr"]); wd.copy_(ck["wd"]); clampR.copy_(ck["clampR"])
        t_fit, t_gen, norm_fit, norm_gen, logs = ck["t_fit"], ck["t_gen"], ck["norm_fit"], ck["norm_gen"], ck["logs"]
        pending_event = ck["pending"]; t_start = ck["t"]
        t0 = time.time() - ck["elapsed"]
        if verbose: print(f"{tag} resumed from {ckpt} at t={t_start} with {len(ids)} active runs", flush=True)

    for t in range(t_start, cap + 1):
        done = []
        if t % EVAL_EVERY == 0 or t == cap:
            with torch.no_grad():
                lg = fwd(P, gaS, gbS)                                           # [S,p^2,p]
                ce = torch.logsumexp(lg, -1) - torch.gather(lg, 2, Yflat[..., None])[..., 0]
                cor = (lg.argmax(-1) == Yflat)
                a_tr = (cor & trmask).sum(1) / ntr; a_va = (cor & vamask).sum(1) / nva
                l_tr = (ce * trmask).sum(1) / ntr; l_va = (ce * vamask).sum(1) / nva
                gn = torch.stack([M.sqnorms(P, M.GROUPS[arch][g]) for g in gnames], 1)
                nt = gn.sum(1).sqrt()
            for j, i in enumerate(ids):
                if t_start and t == t_start and logs[i] and logs[i][-1][0] == t: continue    # row already logged before the save
                logs[i].append([t, round5(a_tr[j]), round5(a_va[j]), round5(l_tr[j]), round5(l_va[j]), round5(nt[j])] + [round5(x) for x in gn[j].sqrt().tolist()])
                if t_gen[i] is None and a_va[j] >= runs[i]["crit"] and runs[i]["task"] != "random_labels":
                    t_gen[i] = t; norm_gen[i] = nt[j].item()
                if verbose and t % 1000 == 0 and j == 0:
                    print(f"{tag} t={t} S={len(ids)} tr={a_tr[j]:.3f} va={a_va[j]:.3f} norm={nt[j]:.1f} {time.time()-t0:.0f}s", flush=True)
            for j, i in enumerate(ids):
                r = runs[i]
                if t >= cap: done.append((j, "cap" if t_gen[i] is None else "gen"))
                elif r["stop"] == "gen" and t_gen[i] is not None and t >= t_gen[i] + r["post"]: done.append((j, "gen"))
                elif r["stop"] == "fit" and t_fit[i] is not None and t >= t_fit[i] + r["post"]: done.append((j, "fit"))
        if done:
            for j, status in done: finish(j, status, t)
            keep = [j for j in range(len(ids)) if j not in {x for x, _ in done}]
            if not keep:
                if ckpt and os.path.exists(ckpt): os.remove(ckpt)
                return
            compact(keep)
        if t >= cap: return
        if ckpt and t % ckpt_every == 0 and t > t_start:
            tmp = ckpt + ".tmp"
            torch.save(dict(rids=[run_id(runs[i]) for i in ids], t=t, P={k: v.detach() for k, v in P.items()},
                            m={k: a for k, (a, b_) in st.items()}, s={k: b_ for k, (a, b_) in st.items()},
                            lr=lr, wd=wd, clampR=clampR, t_fit=t_fit, t_gen=t_gen, norm_fit=norm_fit, norm_gen=norm_gen,
                            logs=logs, pending=pending_event, elapsed=time.time() - t0), tmp)
            os.replace(tmp, ckpt)
        lg = fwd(P, ta, tb)
        loss = F.cross_entropy(lg.reshape(-1, p), ty.reshape(-1), reduction="none").view(len(ids), -1).mean(1)
        with torch.no_grad():
            acc = (lg.argmax(-1) == ty).float().mean(1)
            newfit = [j for j, i in enumerate(ids) if t_fit[i] is None and acc[j] >= fit_crit[j]]
            if newfit:
                nrm = total_norm(P)
                for j in newfit: t_fit[ids[j]] = t; norm_fit[ids[j]] = nrm[j].item()
        loss.sum().backward()
        adamw_step(P, st, t + 1, lr, wd, lrm, dcm)
        with torch.no_grad():
            # interventions: applied right after the update of the trigger step, effective from the next step
            for j, i in enumerate(ids):
                e = events[i]
                if e is None or not pending_event[i]: continue
                trig = e.get("at", "fit")
                if (trig == "fit" and t_fit[i] is not None) or (trig != "fit" and t + 1 >= int(trig)):
                    pending_event[i] = False
                    s = e.get("s", 1.0)
                    if s != 1.0:
                        for v in P.values(): v[j] *= s
                    lr[j] *= e.get("lr_m", 1.0); wd[j] *= e.get("wd_m", 1.0)
                    if e.get("R") is not None: clampR[j] = e["R"]
            if torch.isfinite(clampR).any():
                nrm = total_norm(P); sc = torch.clamp(clampR / nrm, max=1.0)
                for v in P.values(): v.mul_(sc.view(-1, *([1] * (v.dim() - 1))))


def run_id(r):
    keys = ["arch", "p", "d", "f", "op", "task", "n_pairs", "seed", "lr", "wd", "alpha", "cap", "stop", "event", "tag"]
    extra = "" if r.get("param", "standard") == "standard" else f"|param={r['param']}"
    return "|".join(f"{k}={r.get(k)}" for k in keys) + extra
