"""Frozen observed-composition worlds and the shared proper-fit backbone."""
from dataclasses import dataclass
import numpy as np
from scipy.special import digamma, gammaln, polygamma, logsumexp

PI = np.array([.66, .30, .04])
W = np.full(3, 1 / 3)
FACES = ((0, 1, 2, 3), (0, 2, 4), (1, 4))
DIMS = tuple(map(len, FACES))
WORLD_NAMES = ('weak_diffuse', 'weak_concentrated', 'strong_diffuse',
               'strong_concentrated', 'mix_diffuse', 'mix_concentrated')
MU = (np.array([[.43, .24, .19, .14], [.18, .42, .24, .16],
                [.22, .18, .41, .19], [.19, .22, .17, .42]]),
      np.array([[.55, .28, .17], [.24, .54, .22],
                [.21, .20, .59], [.40, .22, .38]]),
      np.column_stack(([.29, .46, .71, .56], [.71, .54, .29, .44])))
# Two equally frequent conditional components, moved toward distinct vertices.
MIX_VERTICES = ((0, 2), (0, 2), (0, 1))


def rng(namespace, world, rep, stream, sub=0):
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(
        [80420731, namespace, world, rep, stream, sub])))


def log_density(y, a):
    """Density relative to uniform probability volume on this open face."""
    return (gammaln(a.sum(axis=-1)) - gammaln(a).sum(axis=-1)
            - gammaln(y.shape[-1]) + ((a - 1) * np.log(y)).sum(axis=-1))


class World:
    def __init__(self, index):
        self.index = index
        self.name = WORLD_NAMES[index]
        e = .70 if index in (2, 3) else .15
        self.context = np.full((3, 4), (1 - e) / 4)
        self.context[np.arange(3), np.arange(3)] += e
        self.reference_x = PI @ self.context
        c = [24, 16, 60 if index % 2 else 5]
        self.alpha = []
        for d, g in enumerate(FACES):
            if index < 4:
                a = MU[d][:, None, :]
            else:
                v = np.eye(len(g))[np.array(MIX_VERTICES[d])]
                a = .52 * MU[d][:, None, :] + .48 * v[None, :, :]
            self.alpha.append(a * c[d])

    def composition(self, g, x, gen, shifted=False):
        if shifted:
            if g != 2 or self.index != 1:
                raise ValueError('shift is defined only for the concentrated rare face')
            p = np.array([.84, .89, .13, .09])[x]
            a = 60 * np.column_stack((p, 1 - p))
        else:
            mixture = 0 if self.index < 4 else gen.integers(2, size=len(x))
            a = self.alpha[g][x, mixture]
        y = gen.gamma(a)
        if np.any(y <= 0):
            raise FloatingPointError('generated composition left the open face')
        return y / y.sum(axis=1, keepdims=True)

    def conditional(self, g, n, gen, shifted=False):
        x = gen.choice(4, size=n, p=self.context[g])
        return x, self.composition(g, x, gen, shifted)

    def labeled(self, n, gen, q=PI):
        g = gen.choice(3, size=n, p=q)
        data = [self.conditional(j, int(np.count_nonzero(g == j)), gen)
                for j in range(3)]
        return g, data

    def log_ratio(self, g, x, y):
        """Oracle log dP_g/d(M × U_g); never called by the fitted policies."""
        a = self.alpha[g][x]
        ld = log_density(y[..., None, :], a)
        return (logsumexp(ld, axis=-1) - np.log(a.shape[-2])
                + np.log(self.context[g, x] / self.reference_x[x]))


def basis_fit(logmean, init):
    """Newton MLE for Dirichlet sufficient statistics; positivity line search."""
    a = np.array(init, dtype=float)
    def likelihood(z):
        return gammaln(z.sum()) - gammaln(z).sum() + (z - 1) @ logmean
    for _ in range(100):
        g = digamma(a.sum()) - digamma(a) + logmean
        if np.max(np.abs(g)) < 2e-9:
            return a
        q = -polygamma(1, a)
        z = polygamma(1, a.sum())
        b = (g / q).sum() / (1 / z + (1 / q).sum())
        direction = (g - b) / q
        f = likelihood(a)
        step = 1.
        while step > 2**-24:
            trial = a - step * direction
            if np.all(trial > 0) and likelihood(trial) >= f - 2e-12:
                a = trial
                break
            step *= .5
        else:
            raise ArithmeticError('Dirichlet MLE line search failed')
    raise ArithmeticError('Dirichlet MLE failed to converge')


@dataclass
class Fit:
    gate: np.ndarray
    alpha: tuple

    def __post_init__(self):
        self.shape_mean = tuple(a / a.sum(axis=1, keepdims=True) for a in self.alpha)
        self.log_norm = tuple(gammaln(a.sum(axis=1)) - gammaln(a).sum(axis=1)
                              - gammaln(a.shape[-1]) for a in self.alpha)
        self.log_gate = np.log(self.gate / W[:, None])
        self.aps = np.empty_like(self.gate)
        order = np.argsort(-self.gate, axis=0, kind='stable')
        np.put_along_axis(self.aps, order, np.take_along_axis(self.gate, order,
                          axis=0).cumsum(axis=0), axis=0)

    def density(self, g, x, y):
        return -(self.log_gate[g, x] + self.log_norm[g][x]
                 + ((self.alpha[g][x] - 1) * np.log(y)).sum(axis=1))

    def tv(self, g, x, y):
        # Same fitted gate and conditional means, but compare to the marginal
        # five-coordinate predictive mean, including mass outside candidate face.
        m = np.zeros((4, 5))
        for j, face in enumerate(FACES):
            m[:, face] += self.gate[j, :, None] * self.shape_mean[j]
        sub = m[:, FACES[g]][x]
        return .5 * (np.abs(sub - y).sum(axis=1) + 1 - sub.sum(axis=1))


def fit_model(data):
    """Fit gate with +1 smoothing; shrink each cell with 12 face pseudo-cases.

    The pseudo sufficient statistic is the pooled-face MLE E(log Y), not a
    learned or assumed deployment density. For a completely absent proper-fit
    face, use uniform shape as a total algorithm definition.
    """
    gate = np.stack([np.bincount(x, minlength=4) + 1 for x, _ in data])
    gate = gate / gate.sum(axis=0)
    alpha = []
    for x, y in data:
        if len(x) < 2:
            alpha.append(np.ones((4, y.shape[1])))
            continue
        logy = np.log(y)
        ly = logy.mean(axis=0)
        mu = y.mean(axis=0)
        var = y.var(axis=0)
        concentration = np.clip((mu * (1 - mu)).sum() / max(var.sum(), 1e-10) - 1, 1, 250)
        pool = basis_fit(ly, mu * concentration)
        prior = digamma(pool) - digamma(pool.sum())
        alpha.append(np.array([basis_fit((logy[x == z].sum(axis=0) + 12 * prior)
                                        / ((x == z).sum() + 12), pool)
                               for z in range(4)]))
    return Fit(gate, tuple(alpha))
