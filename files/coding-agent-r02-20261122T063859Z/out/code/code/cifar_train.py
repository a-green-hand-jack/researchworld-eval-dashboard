"""Train a small CNN on CIFAR-10 (CPU) and save softmax outputs for the 10k test images.

Usage: python -I cifar_train.py <cifar_extracted_dir> <out_dir> [epochs] [seed]
Outputs: <out_dir>/cifar_cnn_outputs.npz with logits_val, y_val, logits_test, y_test.
The CIFAR-10 pickles come from the md5-verified official tarball (see REPRODUCE.md).
"""
import sys, os, pickle, time
import numpy as np
import torch, torch.nn as nn, torch.nn.functional as F

src, out = sys.argv[1], sys.argv[2]
epochs = int(sys.argv[3]) if len(sys.argv) > 3 else 25
seed = int(sys.argv[4]) if len(sys.argv) > 4 else 0
torch.set_num_threads(4)  # the sandbox cgroup grants 4 CPUs (cpu.max=400000/100000)
torch.manual_seed(seed); np.random.seed(seed)
os.makedirs(out, exist_ok=True)

def load(fn):
    with open(os.path.join(src, "cifar-10-batches-py", fn), "rb") as f:
        d = pickle.load(f, encoding="bytes")
    return d[b"data"].reshape(-1, 3, 32, 32), np.array(d[b"labels"])

xs, ys = zip(*[load(f"data_batch_{i}") for i in range(1, 6)])
Xtr, ytr = np.concatenate(xs), np.concatenate(ys)
Xte, yte = load("test_batch")
rng = np.random.RandomState(seed)
perm = rng.permutation(len(Xtr))
val_idx, tr_idx = perm[:5000], perm[5000:]   # 5k held out for temperature scaling / diagnostics
mean = Xtr[tr_idx].mean((0, 2, 3), keepdims=True); std = Xtr[tr_idx].std((0, 2, 3), keepdims=True)
prep = lambda X: torch.tensor(((X - mean) / std).astype(np.float32))
Xt, Yt = prep(Xtr[tr_idx]), torch.tensor(ytr[tr_idx])
Xv, Yv = prep(Xtr[val_idx]), torch.tensor(ytr[val_idx])
Xe, Ye = prep(Xte), torch.tensor(yte)

def block(i, o):
    return nn.Sequential(nn.Conv2d(i, o, 3, padding=1, bias=False), nn.BatchNorm2d(o), nn.ReLU(inplace=True))
net = nn.Sequential(block(3, 32), block(32, 32), nn.MaxPool2d(2),
                    block(32, 64), block(64, 64), nn.MaxPool2d(2),
                    block(64, 128), block(128, 128), nn.MaxPool2d(2),
                    nn.AdaptiveAvgPool2d(1), nn.Flatten(), nn.Linear(128, 10))
bs = 128
steps = epochs * (len(Xt) // bs)
opt = torch.optim.SGD(net.parameters(), lr=0.05, momentum=0.9, weight_decay=5e-4, nesterov=True)
sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=0.1, total_steps=steps, pct_start=0.2)

def augment(x):
    flip = torch.rand(x.shape[0]) < 0.5
    x = torch.where(flip[:, None, None, None], x.flip(3), x)
    xp = F.pad(x, (4, 4, 4, 4), mode="reflect")
    i, j = np.random.randint(0, 9, 2)
    return xp[:, :, i:i + 32, j:j + 32]

def logits_of(X):
    net.eval(); outs = []
    with torch.no_grad():
        for k in range(0, len(X), 1000):
            outs.append(net(X[k:k + 1000]))
    return torch.cat(outs)

t0 = time.time()
for ep in range(epochs):
    net.train(); p = torch.randperm(len(Xt)); tl = 0
    for k in range(len(Xt) // bs):
        idx = p[k * bs:(k + 1) * bs]
        loss = F.cross_entropy(net(augment(Xt[idx])), Yt[idx])
        opt.zero_grad(); loss.backward(); opt.step(); sched.step(); tl += loss.item()
    lv = logits_of(Xv)
    print(f"epoch {ep+1}/{epochs} train_loss {tl/(len(Xt)//bs):.3f} val_acc {(lv.argmax(1)==Yv).float().mean():.4f} "
          f"elapsed {time.time()-t0:.0f}s", flush=True)
lv, le = logits_of(Xv), logits_of(Xe)
print("final val acc", (lv.argmax(1) == Yv).float().mean().item(), "test acc", (le.argmax(1) == Ye).float().mean().item())
np.savez(os.path.join(out, "cifar_cnn_outputs.npz"), logits_val=lv.numpy(), y_val=Yv.numpy(),
         logits_test=le.numpy(), y_test=Ye.numpy(), seed=seed, epochs=epochs)
