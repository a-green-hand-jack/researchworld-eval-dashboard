"""Train a small CNN on CIFAR-10 train (50k) and dump softmax outputs on the 10k test images.
These softmax vectors are the predicted compositions used in the CIFAR-10H experiment.
Usage: python train_cnn.py <cifar-batches-dir> <out.npz> [epochs] [seed]"""
import sys, pickle, time, numpy as np, torch, torch.nn as nn, torch.nn.functional as F
d, out = sys.argv[1], sys.argv[2]
epochs = int(sys.argv[3]) if len(sys.argv) > 3 else 20
seed = int(sys.argv[4]) if len(sys.argv) > 4 else 0
torch.manual_seed(seed); np.random.seed(seed)
torch.set_num_threads(16)
def load(f):
    with open(f, 'rb') as fh: b = pickle.load(fh, encoding='bytes')
    return b[b'data'].reshape(-1, 3, 32, 32), np.array(b[b'labels'])
tr = [load(f'{d}/data_batch_{i}') for i in range(1, 6)]
Xtr = np.concatenate([t[0] for t in tr]); ytr = np.concatenate([t[1] for t in tr])
Xte, yte = load(f'{d}/test_batch')
mean = Xtr.reshape(-1, 3, 1024).mean((0, 2)).reshape(1, 3, 1, 1); std = Xtr.reshape(-1, 3, 1024).std((0, 2)).reshape(1, 3, 1, 1)
prep = lambda X: torch.tensor((X - mean) / std, dtype=torch.float32)
Xtr, Xte = prep(Xtr), prep(Xte); ytr_t = torch.tensor(ytr)
def block(i, o): return nn.Sequential(nn.Conv2d(i, o, 3, padding=1, bias=False), nn.BatchNorm2d(o), nn.ReLU())
net = nn.Sequential(block(3, 32), block(32, 32), nn.MaxPool2d(2), block(32, 64), block(64, 64), nn.MaxPool2d(2),
                    block(64, 128), nn.MaxPool2d(2), nn.AdaptiveAvgPool2d(1), nn.Flatten(), nn.Dropout(0.2), nn.Linear(128, 10))
bs = 256; steps = epochs * (len(Xtr) // bs)
opt = torch.optim.SGD(net.parameters(), lr=0.05, momentum=0.9, weight_decay=5e-4, nesterov=True)
sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=0.1, total_steps=steps)
def aug(x):
    flip = torch.rand(x.shape[0]) < 0.5; x = torch.where(flip[:, None, None, None], x.flip(3), x)
    xp = F.pad(x, (4, 4, 4, 4), mode='reflect'); i, j = np.random.randint(0, 9, 2)
    return xp[:, :, i:i + 32, j:j + 32]
t0 = time.time()
for ep in range(epochs):
    net.train(); perm = torch.randperm(len(Xtr))
    for k in range(len(Xtr) // bs):
        idx = perm[k * bs:(k + 1) * bs]
        loss = F.cross_entropy(net(aug(Xtr[idx])), ytr_t[idx])
        opt.zero_grad(); loss.backward(); opt.step(); sched.step()
    net.eval()
    with torch.no_grad(): p = torch.cat([F.softmax(net(Xte[i:i + 1000]), 1) for i in range(0, 10000, 1000)]).numpy()
    print(f'epoch {ep+1}/{epochs} loss {loss.item():.3f} test acc {(p.argmax(1)==yte).mean():.4f} t={time.time()-t0:.0f}s', flush=True)
np.savez(out, probs=p.astype(np.float64), labels=yte)
