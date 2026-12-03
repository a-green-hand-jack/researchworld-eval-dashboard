"""A batch killed mid-run and resumed from its checkpoint gives the same records as an uninterrupted batch.
Run: python3 tests/test_resume.py"""
import sys, os, json, subprocess, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC = [dict(arch="mlp", p=23, d=32, f=0.5, op="add", seed=s, cap=3000, lr=1e-2, wd=1.0, event={"at": 200, "s": 0.5}) for s in (0, 1, 2)]


def run(spec, out, timeout=None):
    cmd = [sys.executable, "-m", "grokscale.run", spec, out, "--threads", "1"]
    try: subprocess.run(cmd, cwd=ROOT, timeout=timeout, capture_output=True)
    except subprocess.TimeoutExpired: pass


def load(fn):
    return {json.loads(l)["id"]: json.loads(l) for l in open(fn)}


def test_resume():
    d = tempfile.mkdtemp(); sp = os.path.join(d, "s.json"); json.dump(SPEC, open(sp, "w"))
    full = os.path.join(d, "full.jsonl"); run(sp, full)
    part = os.path.join(d, "part.jsonl")
    run(sp, part, timeout=7)                     # killed after some checkpoints (every 1000 steps; full run ~13 s)
    ck = [f for f in os.listdir(d) if ".ckpt-" in f]
    assert ck and not os.path.exists(part) or ck, "no checkpoint written before the kill"
    run(sp, part)                                # resumes
    a, b = load(full), load(part)
    assert a.keys() == b.keys() and len(a) == 3
    for k in a:
        for f in ("t_fit", "t_gen", "norm_fit", "norm_gen", "status"):
            assert a[k][f] == b[k][f], (k, f, a[k][f], b[k][f])
        assert a[k]["log"] == b[k]["log"]
    return ck


if __name__ == "__main__":
    print("checkpoint present after kill:", test_resume(), "ok")
