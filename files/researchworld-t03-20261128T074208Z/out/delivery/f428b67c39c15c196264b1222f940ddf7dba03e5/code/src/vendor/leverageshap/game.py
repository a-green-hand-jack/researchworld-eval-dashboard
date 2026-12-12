import numpy as np
class Game:
    """Interventional value function v(S) = mean_b f(x_S, B_{not S}); S is an (m,d) boolean matrix."""
    def __init__(self, f, B, x):
        self.f, self.B, self.x = f, np.asarray(B, float), np.asarray(x, float)
    def value(self, S):
        S = np.asarray(S, bool); nb = len(self.B)
        Z = np.where(S[:, None, :], self.x[None, None, :], self.B[None, :, :]).reshape(-1, self.B.shape[1])
        return self.f(Z).reshape(len(S), nb).mean(1)
    def edge_cases(self):
        return float(self.f(self.B).mean()), float(self.f(self.x[None])[0])
