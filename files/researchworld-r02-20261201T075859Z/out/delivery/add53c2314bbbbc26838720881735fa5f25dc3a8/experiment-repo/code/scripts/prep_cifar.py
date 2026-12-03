"""Softmax outputs of pretrained CIFAR-10 ResNets on the CIFAR-10 test set (= the 10,000 CIFAR-10H images).
Models: chenyaofo/pytorch-cifar-models (BSD-3), trained on the CIFAR-10 training set only.
Outputs data/c10_probs_<model>.npy (10000x10 softmax), data/c10_labels.npy.   ~3 min on CPU."""
import sys, os, tarfile, pickle, numpy as np, torch
D = "/hutian/data"
sys.path.insert(0, f"{D}/models")
import resnet as R

tf = tarfile.open(f"{D}/c10/cifar-10-python.tar.gz")
d = pickle.load(tf.extractfile("cifar-10-batches-py/test_batch"), encoding="bytes")
X = d[b"data"].reshape(-1, 3, 32, 32).astype(np.float32) / 255.0
y = np.array(d[b"labels"])
mean = np.array([0.4914, 0.4822, 0.4465], dtype=np.float32)[None, :, None, None]
std = np.array([0.2470, 0.2435, 0.2616], dtype=np.float32)[None, :, None, None]
X = torch.tensor((X - mean) / std)
np.save(f"{D}/c10_labels.npy", y)
torch.set_num_threads(2)
for name, fn in [("resnet20", R.cifar10_resnet20), ("resnet32", R.cifar10_resnet32),
                 ("resnet44", R.cifar10_resnet44), ("resnet56", R.cifar10_resnet56)]:
    m = fn(pretrained=False)
    wf = [f for f in os.listdir(f"{D}/models") if f.startswith(f"cifar10_{name}-")][0]
    m.load_state_dict(torch.load(f"{D}/models/{wf}", map_location="cpu", weights_only=True))
    m.eval()
    out = []
    with torch.no_grad():
        for i in range(0, len(X), 500):
            out.append(m(X[i:i + 500]))
    lg = torch.cat(out).numpy()
    p = torch.softmax(torch.tensor(lg), 1).numpy().astype(np.float64)
    np.save(f"{D}/c10_logits_{name}.npy", lg)
    np.save(f"{D}/c10_probs_{name}.npy", p)
    print(name, "acc", (p.argmax(1) == y).mean(), flush=True)
