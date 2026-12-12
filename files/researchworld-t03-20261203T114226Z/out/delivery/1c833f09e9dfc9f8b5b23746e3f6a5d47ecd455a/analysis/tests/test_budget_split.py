"""kernel_split (explain.py) reproduces the enumeration of shap 0.51 KernelExplainer: number of complete subset sizes and
total coalitions evaluated, read from shap's own log messages and counters."""
import sys, os, logging, io, re, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import explain as E, shap

def shap_split(d, m):
    f = lambda X: X[:, 0] * 0.3 + X[:, 1] * X[:, 2]
    rng = np.random.default_rng(0); bg = rng.normal(size=(5, d)); x = rng.normal(size=d)
    buf = io.StringIO(); h = logging.StreamHandler(buf); lg = logging.getLogger("shap"); lg.setLevel(logging.INFO); lg.addHandler(h)
    ex = shap.KernelExplainer(f, bg); np.random.seed(0)
    ex.shap_values(x[None], nsamples=m, l1_reg=False, silent=True)
    lg.removeHandler(h)
    nfull = int(re.search(r"num_full_subsets = (\d+)", buf.getvalue()).group(1)) if "num_full_subsets" in buf.getvalue() else 0
    return int(ex.nsamples), nfull

def test_split():
    bad = []
    for d in (8, 10, 12, 16, 20, 21, 40, 60):
        for mult in (0.25, 0.5, 1, 2, 4):
            m = int(mult * E.kernel_default_nsamples(d))
            n_tot, nfull = shap_split(d, m)
            mine = E.kernel_split(d, m)
            if (n_tot, nfull) != (mine[0], mine[3]): bad.append((d, m, (n_tot, nfull), mine))
    assert not bad, bad

if __name__ == "__main__":
    test_split(); print("ok")
