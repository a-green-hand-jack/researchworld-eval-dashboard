"""Known-answer / invariance tests for the batched trainer.  Run: python3 tests/test_grok.py"""
import sys, os, copy
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import numpy as np, torch, torch.nn.functional as F
import grok
torch.set_num_threads(1)


def test_adamw_matches_torch():
    p, d, w, alpha, steps = 11, 8, 16, 0.5, 60
    sp = dict(seed=3, lr=3e-3, wd=0.7)
    ser, sv, _ = grok.run_batch(p, alpha, d, w, [sp], steps=steps, eval_every=steps)
    # reference: torch.optim.AdamW on the same init / split
    th = grok.init_model(p, d, w, 3)
    th = {k: v[None].clone().requires_grad_(True) for k, v in th.items()}
    idx = torch.from_numpy(grok.split_indices(p, alpha, 3))
    A, B = (idx // p)[None], (idx % p)[None]
    Y = grok.OPS['add'](idx // p, idx % p, p)
    opt = torch.optim.AdamW([th[k] for k in grok.PNAMES], lr=3e-3, betas=(0.9, 0.98), weight_decay=0.7, eps=1e-8)
    for _ in range(steps):
        opt.zero_grad()
        lg = grok.forward(th, A, B, torch.ones(1))
        F.cross_entropy(lg.reshape(-1, p), Y).backward()
        opt.step()
    ref = grok.norms(th)['n_tot'].item()
    assert abs(ref - ser['n_tot'][0, 1]) < 1e-3 * ref, (ref, ser['n_tot'][0, 1])
    print('adamw match ok', ref, ser['n_tot'][0, 1])


def test_batch_independence():
    p, d, w, alpha, steps = 13, 8, 16, 0.6, 400
    specs = [dict(seed=i, lr=2e-3, wd=1.0) for i in range(4)]
    a, sv, ia = grok.run_batch(p, alpha, d, w, specs, steps, eval_every=20)
    b, _, ib = grok.run_batch(p, alpha, d, w, specs[2:3], steps, eval_every=20)
    x, y = a['train_loss'][2], b['train_loss'][0]
    m = ~np.isnan(x) & ~np.isnan(y)
    assert np.allclose(x[m], y[m], rtol=1e-3, atol=1e-5), np.abs(x[m] - y[m]).max()
    print('batch independence ok', np.abs(x[m] - y[m]).max())


def test_compaction_independence():
    # model 0 finishes early (labels easy via huge lr?) -> use done_rule 'fit' so models drop at different times
    p, d, w, alpha, steps = 13, 16, 64, 0.8, 600
    specs = [dict(seed=0, lr=3e-3, wd=0.0), dict(seed=1, lr=1e-4, wd=0.0)]
    a, sv, ia = grok.run_batch(p, alpha, d, w, specs, steps, eval_every=20, done_rule='fit')
    b, _, ib = grok.run_batch(p, alpha, d, w, specs[1:], steps, eval_every=20, done_rule='fit')
    assert ia['done_at'][0] > 0 and ia['done_at'][1] == -1, ia['done_at']  # model 0 dropped, model 1 continues
    x, y = a['train_loss'][1], b['train_loss'][0]
    assert np.allclose(x, y, rtol=1e-3, atol=1e-5, equal_nan=True), np.nanmax(np.abs(x - y))
    print('compaction ok', ia['done_at'])


def test_norm_matched_and_scale():
    th = grok.init_model(59, 64, 128, 0, norm0=62.0)
    n = np.sqrt(sum((v ** 2).sum().item() for v in th.values()))
    assert abs(n - 62.0) < 1e-3
    th2 = grok.init_model(59, 64, 128, 0, s=4.0)
    th1 = grok.init_model(59, 64, 128, 0)
    assert all(torch.allclose(th2[k], 4 * th1[k]) for k in th1)
    # standard-init norm law: ||theta0||^2 ~ p d + w/3 + p/3 (+ small biases) for d=64 -> sqrt(59*64+...) ~ 61.6
    assert abs(np.sqrt(sum((v ** 2).sum().item() for v in th1.values())) - np.sqrt(59 * 64 + 128 / 3 + 59 / 3)) < 2.0
    print('init ok')


def test_null_random_labels_no_generalisation():
    # random labels: held-out accuracy must stay at chance (~1/p), memorisation must be reachable
    p, d, w, alpha = 13, 32, 128, 0.5
    ser, sv, info = grok.run_batch(p, alpha, d, w, [dict(seed=0, lr=3e-3, wd=0.0)], steps=3000, eval_every=50, labels='random', done_rule='fit')
    assert np.nanmax(ser['train_acc'][0]) >= 0.99
    assert np.nanmax(ser['test_acc'][0]) < 0.2, np.nanmax(ser['test_acc'][0])
    print('null ok', np.nanmax(ser['train_acc'][0]), np.nanmax(ser['test_acc'][0]))


def test_crossing():
    sv = np.arange(5) * 10
    a = np.array([[0, .5, .9, 1., np.nan], [0, 0, 0, 0, 0.]])
    assert list(grok.crossing(a, sv, 0.9)) == [20, -1]
    print('crossing ok')


def test_tobit_known_answer():
    import stats
    rng = np.random.default_rng(0)
    n = 400; x = rng.normal(size=n); y = 1 + 2 * x + rng.normal(size=n) * 0.5
    yy = np.minimum(y, 2.5); c = y > 2.5
    r = stats.tobit_fit(np.c_[np.ones(n), x], yy, c)
    assert abs(r['b'][0] - 1) < 0.1 and abs(r['b'][1] - 2) < 0.1 and abs(np.exp(r['g'][0]) - 0.5) < 0.06
    print('tobit ok', r['b'], np.exp(r['g']))


if __name__ == '__main__':
    for n, f in list(globals().items()):
        if n.startswith('test_'):
            f()
    print('ALL TESTS PASSED')
