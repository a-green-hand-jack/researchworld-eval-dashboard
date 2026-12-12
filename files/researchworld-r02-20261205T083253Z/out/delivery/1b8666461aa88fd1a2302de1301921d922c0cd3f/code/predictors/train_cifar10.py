"""Train a small ResNet on CIFAR-10 *train* (50k) only; save logits of the CIFAR-10 test set
(= the 10,000 CIFAR-10H items, same order) at several epochs.  The test images are never used
for training or model selection (no leakage into the CIFAR-10H predictor).

usage: python code/predictors/train_cifar10.py OUTDIR [--epochs 20] [--seed 0] [--threads 16]
"""
import argparse, pickle, time, json, os
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F

ap = argparse.ArgumentParser()
ap.add_argument("out"); ap.add_argument("--epochs", type=int, default=20)
ap.add_argument("--seed", type=int, default=0); ap.add_argument("--threads", type=int, default=16)
ap.add_argument("--data", default=os.environ.get("CPC_DATA", "/hutian/data") + "/cifar10/cifar-10-batches-py")
ap.add_argument("--save_epochs", default="3,6,10,20")
ap.add_argument("--max_batches", type=int, default=0)  # for timing only
a = ap.parse_args()
torch.set_num_threads(a.threads); torch.manual_seed(a.seed); np.random.seed(a.seed)
os.makedirs(a.out, exist_ok=True)

def load(f):
    d = pickle.load(open(f"{a.data}/{f}", "rb"), encoding="bytes")
    return d[b"data"].reshape(-1, 3, 32, 32).astype(np.float32) / 255, np.array(d[b"labels"])
tr = [load(f"data_batch_{i}") for i in range(1, 6)]
Xtr = np.concatenate([t[0] for t in tr]); ytr = np.concatenate([t[1] for t in tr])
Xte, yte = load("test_batch")
mean = Xtr.mean((0, 2, 3), keepdims=True); std = Xtr.std((0, 2, 3), keepdims=True)
Xtr = torch.tensor(((Xtr - mean) / std).astype(np.float16)); Xte = torch.tensor((Xte - mean) / std)  # float16 storage of the train set (memory)
ytr_t = torch.tensor(ytr); 

def cb(i, o, pool=False):
    L = [nn.Conv2d(i, o, 3, padding=1, bias=False), nn.BatchNorm2d(o), nn.ReLU()]
    if pool: L.append(nn.MaxPool2d(2))
    return nn.Sequential(*L)
class Res(nn.Module):
    def __init__(s, c): super().__init__(); s.a = cb(c, c); s.b = cb(c, c)
    def forward(s, x): return x + s.b(s.a(x))
net = nn.Sequential(cb(3, 32), cb(32, 64, True), Res(64), cb(64, 128, True), cb(128, 256, True), Res(256),
                    nn.AdaptiveMaxPool2d(1), nn.Flatten(), nn.Linear(256, 10))
bs = 128; steps = a.epochs * (50000 // bs)
opt = torch.optim.SGD(net.parameters(), lr=0.1, momentum=0.9, weight_decay=5e-4, nesterov=True)
sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=0.1, total_steps=steps, pct_start=0.25)
save = {int(e) for e in a.save_epochs.split(",")}
def evaluate():
    net.eval(); out = []
    with torch.no_grad():
        for i in range(0, 10000, 1000): out.append(net(Xte[i:i+1000]))
    net.train(); return torch.cat(out).numpy()
log = []
for ep in range(1, a.epochs + 1):
    t0 = time.time(); perm = torch.randperm(50000); tl = 0
    for k in range(50000 // bs):
        if a.max_batches and k >= a.max_batches: break
        idx = perm[k*bs:(k+1)*bs]; x = Xtr[idx].float(); y = ytr_t[idx]
        if True:  # augmentation: random crop (pad 4) + flip
            flip = torch.rand(len(x)) < 0.5; x = torch.where(flip[:, None, None, None], x.flip(3), x)
            xp = F.pad(x, (4, 4, 4, 4), mode="reflect"); dx, dy = np.random.randint(0, 9, 2)
            x = xp[:, :, dy:dy+32, dx:dx+32]
        loss = F.cross_entropy(net(x), y); opt.zero_grad(); loss.backward(); opt.step(); sched.step(); tl += loss.item()
    lg = evaluate(); acc = float((lg.argmax(1) == yte).mean())
    log.append(dict(epoch=ep, train_loss=tl / (50000 // bs), test_acc=acc, sec=time.time() - t0)); print(log[-1], flush=True)
    if ep in save or ep == a.epochs: np.save(f"{a.out}/logits_ep{ep}.npy", lg)
    if a.max_batches: break
np.save(f"{a.out}/y_test.npy", yte); json.dump(log, open(f"{a.out}/log.json", "w"))
