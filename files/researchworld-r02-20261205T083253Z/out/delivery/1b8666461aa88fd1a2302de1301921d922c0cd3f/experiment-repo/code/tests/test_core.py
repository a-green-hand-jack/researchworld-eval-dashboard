import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np
from scipy.integrate import quad
from cpc.simplex import dirichlet_logpdf, sample_dirichlet, softmax
from cpc.methods import conformal_quantile, SplitScore, MondrianL2
from cpc.volume import region_sizes, grid_volume_D3, proposal, _ln_logpdf, _ilr_basis
from scipy.special import gammaln
from cpc.gen import SynthConfig, Population, draw_replicate

def test_dirichlet_density_integrates_to_one_D3():
    a = np.array([1.3, 0.8, 2.1]); n = 1500; h = 1 / n; g = (np.arange(n) + .5) * h
    Y1, Y2 = np.meshgrid(g, g, indexing="ij"); k = Y1 + Y2 < 1
    Y = np.stack([Y1[k], Y2[k], 1 - Y1[k] - Y2[k]], -1)
    assert abs(np.exp(dirichlet_logpdf(Y, a)).sum() * h * h - 1) < 2e-3

def test_conformal_quantile_rank():
    s = np.arange(1, 10.0); assert conformal_quantile(s, 0.1) == 9.0 and conformal_quantile(s, 0.05) == np.inf   # k=ceil(10*.9)=9 ; k=ceil(9.5)=10>9

def test_marginal_coverage_beta_mean():
    cfg = SynthConfig(D=4, p=3, n_cal=99, n_fit=50, n_train=500, n_test=4000, alpha=0.1, kappa=15.0)
    pop = Population(cfg); cov = []
    for r in range(60):
        d, f = draw_replicate(pop, r); m = SplitScore("L2"); m.calibrate(d["cal"][2], d["cal"][1], cfg.alpha)
        cov.append((m.score(d["test"][1], d["test"][2]) <= m.thr(d["test"][2])).mean())
    assert abs(np.mean(cov) - 0.9) < 0.012           # E[V] = k/(n+1) = 0.9 here

def test_is_volume_matches_grid():
    cfg = SynthConfig(D=3, p=3, n_cal=300, n_fit=200, n_train=800, n_test=50); pop = Population(cfg); d, f = draw_replicate(pop, 0)
    m = SplitScore("Hel"); m.calibrate(d["cal"][2], d["cal"][1], 0.1); yh = d["test"][2][0]
    out = region_sizes([m], yh, np.random.default_rng(0), N=60000, measures=("leb", "fr"))[m.name]
    for me in ("leb", "fr"):
        g = grid_volume_D3(m._f, yh, m.thr(yh[None])[0], me, n=1500); assert abs(out["vol_" + me] / g - 1) < 0.05

def test_is_volume_aitchison_matches_grid():
    cfg = SynthConfig(D=3, p=3, n_cal=300, n_fit=200, n_train=800, n_test=50); pop = Population(cfg); d, f = draw_replicate(pop, 0)
    m = SplitScore("Ait"); m.calibrate(d["cal"][2], d["cal"][1], 0.1); yh = d["test"][2][1]
    out = region_sizes([m], yh, np.random.default_rng(1), N=80000, measures=("ait",))[m.name]
    g = grid_volume_D3(lambda Y, Yh: m.score(Y, Yh), yh, m.thr(yh[None])[0], "ait", n=1500); assert abs(out["vol_ait"] / g - 1) < 0.06

def test_logistic_normal_density_integrates_to_one_D3():
    V = _ilr_basis(3); n = 1500; h = 1 / n; g = (np.arange(n) + .5) * h
    Y1, Y2 = np.meshgrid(g, g, indexing="ij"); k = Y1 + Y2 < 1
    Y = np.stack([Y1[k], Y2[k], 1 - Y1[k] - Y2[k]], -1)
    for sg in (0.3, 1.0): assert abs(np.exp(_ln_logpdf(Y, np.array([0.2, 0.5, 0.3]), sg, V)).sum() * h * h - 1) < 0.02   # sigma = 3 puts mass at the vertices, where a lattice is too coarse; it is covered by the mixture test below

def test_proposal_mixture_density_is_normalised():
    for D in (3, 6):
        rng = np.random.default_rng(0); Y, lq, valid = proposal(rng, [np.full(D, 1.0 / D)], 400000)
        assert valid.all() and abs(np.exp(gammaln(D) - lq).mean() - 1) < 0.02          # E_q[1/q] = Lebesgue volume of the simplex = 1/Gamma(D)

def test_proposal_v2_mixture_density_is_normalised():
    for D in (3, 6, 10):       # the Gaussian components are proper densities on R^{D-1}: draws outside the simplex are invalid and count 0
        rng = np.random.default_rng(1); c = np.random.default_rng(5).dirichlet(np.full(D, 2.0)) * 0.9 + 0.1 / D
        Y, lq, valid = proposal(rng, [c, np.full(D, 1.0 / D)], 600000, version=2)
        assert (~valid).any() and abs((np.exp(gammaln(D) - lq) * valid).mean() - 1) < 0.03

def test_v2_volume_matches_v1_on_a_D3_region():
    cfg = SynthConfig(D=3, p=3, n_cal=300, n_fit=200, n_train=800, n_test=50); pop = Population(cfg); d, f = draw_replicate(pop, 0)
    m = SplitScore("L2"); m.calibrate(d["cal"][2], d["cal"][1], 0.1); yh = d["test"][2][0]
    o1 = region_sizes([m], yh, np.random.default_rng(0), N=80000, version=1)[m.name]; o2 = region_sizes([m], yh, np.random.default_rng(0), N=80000, version=2)[m.name]
    for me in ("leb", "fr", "ait"): assert abs(o2["vol_" + me] / o1["vol_" + me] - 1) < 0.05

def test_mondrian_exact_on_its_groups():
    cfg = SynthConfig(D=4, p=3, n_cal=600, n_fit=300, n_train=800, n_test=20000, kappa=10.0); pop = Population(cfg); cov = np.zeros(3)
    for r in range(10):
        d, f = draw_replicate(pop, r)
        m = MondrianL2("entropy"); m.fit(d["fit"][2], d["fit"][1]); m.calibrate(d["cal"][2], d["cal"][1], 0.1)
        Yt, Yht = d["test"][1], d["test"][2]; c = m.score(Yt, Yht) <= m.thr(Yht); g = m.group(Yht)
        cov += np.array([c[g == k].mean() for k in range(3)]) / 10
    assert np.abs(cov - 0.9).max() < 0.02       # group-conditional coverage averaged over calibration draws
