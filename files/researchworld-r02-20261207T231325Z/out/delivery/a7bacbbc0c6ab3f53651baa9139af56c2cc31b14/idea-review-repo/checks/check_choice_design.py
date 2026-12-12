"""Arithmetic for the v0.2 review, not data or a generator pilot."""

from scipy.stats import t


def separated_cdf_proxy(pi: float, n_fit: int, w: float) -> tuple[float, float, float]:
    """Population CDF plug-in with all boundary scores above all interior scores.

    Replace fitted group CDFs by continuous population CDFs and group counts by
    their expectations. The returned quantile lies in the range common to both
    transformed score distributions; the assertion guards that assumption.
    No finite-fit/calibration noise, cutoff discreteness, or empirical ties.
    """
    m_b, m_i = n_fit * pi, n_fit * (1 - pi)
    a_i = 1 - w * pi / (m_i + w)
    a_b = w * (1 - pi) / (m_b + w)
    q = (0.90 + pi * a_b / (1 - a_b)) / ((1 - pi) / a_i + pi / (1 - a_b))
    assert a_b < q < a_i
    c_i, c_b = q / a_i, (q - a_b) / (1 - a_b)
    assert abs((1 - pi) * c_i + pi * c_b - 0.90) < 1e-12
    return q, c_i, c_b


if __name__ == "__main__":
    n = 768
    error = 0.05 / 22
    critical = t.ppf(1 - error / 2, n - 1)
    print(f"C-CHOICE t critical: {critical:.9f}")
    print(f"SD caps for coverage/size goals: {0.010*n**0.5/critical:.6f}, {0.007*n**0.5/critical:.6f}")
    print(f"Zero-event upper confidence endpoint: {1-error**(1/n):.9f}")
    print("Separated-CDF population proxy (not FAR results)")
    print("weight       q       C_I       C_B")
    for w in (0, 2, 5, 20):
        q, c_i, c_b = separated_cdf_proxy(pi=0.03, n_fit=1000, w=w)
        print(f"{w:6d} {q:9.6f} {c_i:9.6f} {c_b:9.6f}")
