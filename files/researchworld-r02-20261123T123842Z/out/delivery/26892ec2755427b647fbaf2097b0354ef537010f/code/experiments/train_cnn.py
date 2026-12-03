"""Predictor (i): small CNN trained on CIFAR-10 *train* hard labels; saves softmax outputs and 64-d penultimate features
for the 10,000 CIFAR-10 test images (= the CIFAR-10H images). Usage: train_cnn.py DATA_DIR OUT_NPZ [epochs] [seed]"""
import sys, os, time, pickle
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F
d, out = sys.argv[1], sys.argv[2]
epochs = int(sys.argv[3]) if len(sys.argv) > 3 else 12
seed = int(sys.argv[4]) if len(sys.argv) > 4 else 0
torch.manual_seed(seed); np.random.seed(seed); torch.set_num_threads(2)


def load(f):
    with open(os.path.join(d, "cifar-10-batches-py", f), "rb") as fh:
        b = pickle.load(fh, encoding="bytes")
    return b[b"data"].reshape(-1, 3, 32, 32), np.array(b[b"labels"])      # uint8


Xs, Ys = zip(*[load(f"data_batch_{i}") for i in range(1, 6)])
Xtr, Ytr = np.concatenate(Xs), np.concatenate(Ys)
Xte, Yte = load("test_batch")
mu = torch.tensor(Xtr.reshape(-1, 3, 1024).mean((0, 2)) / 255.).float().view(1, 3, 1, 1)
sd = torch.tensor((Xtr.reshape(-1, 3, 1024) / 255.).std((0, 2))).float().view(1, 3, 1, 1)
Xtr, Xte, Ytr_t = torch.tensor(Xtr), torch.tensor(Xte), torch.tensor(Ytr)
prep = lambda u: (u.float() / 255. - mu) / sd


class Net(nn.Module):
    def __init__(s):
        super().__init__()
        s.c1, s.b1 = nn.Conv2d(3, 16, 3, padding=1), nn.BatchNorm2d(16)
        s.c2, s.b2 = nn.Conv2d(16, 32, 3, padding=1), nn.BatchNorm2d(32)
        s.c3, s.b3 = nn.Conv2d(32, 64, 3, padding=1), nn.BatchNorm2d(64)
        s.c4, s.b4 = nn.Conv2d(64, 64, 3, padding=1), nn.BatchNorm2d(64)
        s.fc1, s.fc2 = nn.Linear(64 * 16, 64), nn.Linear(64, 10)

    def feat(s, x):
        x = F.relu(s.b1(s.c1(x))); x = F.max_pool2d(F.relu(s.b2(s.c2(x))), 2)
        x = F.max_pool2d(F.relu(s.b3(s.c3(x))), 2); x = F.max_pool2d(F.relu(s.b4(s.c4(x))), 2)
        return F.relu(s.fc1(x.flatten(1)))

    def forward(s, x):
        return s.fc2(F.dropout(s.feat(x), 0.3, s.training))


net = Net()
opt = torch.optim.SGD(net.parameters(), lr=0.05, momentum=0.9, weight_decay=5e-4, nesterov=True)
steps = epochs * (50000 // 128)
sched = torch.optim.lr_scheduler.OneCycleLR(opt, 0.1, total_steps=steps)
t0 = time.time()
for ep in range(epochs):
    net.train(); perm = torch.randperm(50000)
    for i in range(50000 // 128):
        idx = perm[i * 128:(i + 1) * 128]
        xb = prep(Xtr[idx])
        flip = torch.rand(len(xb)) < 0.5
        xb = torch.where(flip[:, None, None, None], xb.flip(3), xb)
        dx, dy = np.random.randint(-3, 4, 2)
        xb = torch.roll(xb, (int(dx), int(dy)), (2, 3))
        loss = F.cross_entropy(net(xb), Ytr_t[idx])
        opt.zero_grad(); loss.backward(); opt.step(); sched.step()
    net.eval()
    with torch.no_grad():
        acc = (torch.cat([net(prep(Xte[i:i + 1000])) for i in range(0, 10000, 1000)]).argmax(1).numpy() == Yte).mean()
    print(f"epoch {ep+1}/{epochs} loss {loss.item():.3f} test acc {acc:.4f} {time.time()-t0:.0f}s", flush=True)
net.eval()
with torch.no_grad():
    logits = torch.cat([net(prep(Xte[i:i + 1000])) for i in range(0, 10000, 1000)])
    feat = torch.cat([net.feat(prep(Xte[i:i + 1000])) for i in range(0, 10000, 1000)])
np.savez(out, logits=logits.numpy(), probs=F.softmax(logits, 1).numpy(), feat=feat.numpy(), y=Yte)
print("HUTIAN_WAKE: cnn done", flush=True)
