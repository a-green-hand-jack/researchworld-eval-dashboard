"""ResNet-18 (ImageNet, microsoft/resnet-18) penultimate features of the 10,000 CIFAR-10 test images.
usage: python3 -I extract_cifar.py TEST_BATCH_FILE MODEL_DIR OUT.npz [NTHREADS]
The test_batch file is a pickle of untrusted origin: it is read with an allow-list unpickler (numpy array reconstruction only)."""
import sys, io, pickle, numpy as np, torch
from transformers import ResNetModel

class _U(pickle.Unpickler):
    ok = {("numpy.core.multiarray", "_reconstruct"), ("numpy._core.multiarray", "_reconstruct"),
          ("numpy", "ndarray"), ("numpy", "dtype"), ("_codecs", "encode"),
          ("numpy.core.multiarray", "scalar"), ("numpy._core.multiarray", "scalar")}
    def find_class(self, mod, name):
        if (mod, name) in self.ok:
            return super().find_class(mod, name)
        raise pickle.UnpicklingError(f"blocked {mod}.{name}")

def load_batch(path):
    with open(path, "rb") as f:
        d = _U(f, encoding="bytes").load()
    return np.asarray(d[b"data"], dtype=np.uint8), np.asarray(d[b"labels"])

if __name__ == "__main__":
    path, mdir, out = sys.argv[1:4]
    torch.set_num_threads(int(sys.argv[4]) if len(sys.argv) > 4 else 2)
    X, y = load_batch(path)
    X = X.reshape(-1, 3, 32, 32)
    m = ResNetModel.from_pretrained(mdir).eval()
    mean = torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1); sd = torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1)
    F = []
    with torch.no_grad():
        for i in range(0, len(X), 100):
            x = torch.from_numpy(X[i:i + 100]).float() / 255
            x = torch.nn.functional.interpolate(x, size=112, mode="bilinear", align_corners=False)
            F.append(m(pixel_values=(x - mean) / sd).pooler_output.flatten(1).numpy())
            if i % 2000 == 0: print(i, flush=True)
    np.savez(out, feat=np.concatenate(F).astype(np.float32), label=y)
