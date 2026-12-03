"""Exact sensitivity kernel of the REG-L bias (PREREG.md addendum 2, B).

For the features Phi=(1,z,g) and an exposure response whose curvature is c(u) = (gamma H)''(u), the design-averaged
projection bias of tau_hat is  bias = - int_0^1 K(u) c(u) du,   K(u) = D' Mbar^{-1} E[Phi_i G(g_i,u)],
G(g,u) = min(g,u)(1-max(g,u)) (Green's function of -d^2/du^2 on [0,1] with zero boundary values),
Mbar = E[Phi'Phi]/n, D = corner contrast of Phi.  K uses graph and design only (no outcomes)."""
import numpy as np

from . import estimators as E

U = np.linspace(0.0, 1.0, 51)


def green(g, u):
    return np.minimum(g[:, None], u[None, :]) * (1 - np.maximum(g[:, None], u[None, :]))


def kernel(ctx, spec, design, rng, draws=20, feat="REG-L"):
    f = E.FEATURES[feat]
    k = len(f(ctx.corner(1), ctx, spec)[0])
    Msum, vsum = np.zeros((k, k)), np.zeros((k, len(U)))
    for _ in range(draws):
        st = ctx.state(design.draw(ctx.n, rng))
        Phi = f(st, ctx, spec)
        Msum += Phi.T @ Phi / ctx.n
        vsum += Phi.T @ green(st["g1"], U) / ctx.n
    Mb, v = Msum / draws, vsum / draws
    D = (f(ctx.corner(1), ctx, spec) - f(ctx.corner(0), ctx, spec)).mean(0)
    return np.linalg.solve(Mb, v).T @ D


def summary(K, p):
    I = float(np.trapezoid(np.abs(K), U))
    return dict(k_I=I, k_Ip=float(np.trapezoid(np.maximum(K, 0), U)), k_Im=float(np.trapezoid(np.maximum(-K, 0), U)),
                k_S=float(np.trapezoid(K, U)), k_taylor_ratio=I / (((1 - p) ** 2 + p ** 2) / 2))


def curvature(spec, ngrid=2001):
    """Second derivative of gamma*H on [0,1] (numerical) -> (sup|c|, c on U) for the cell's response family."""
    u = np.linspace(0, 1, ngrid)
    h = u[1] - u[0]
    H = spec.gamma * spec.H(u)
    c = np.zeros_like(u)
    c[1:-1] = (H[2:] - 2 * H[1:-1] + H[:-2]) / h ** 2
    c[0], c[-1] = c[1], c[-2]
    return float(np.abs(c).max()), np.interp(U, u, c)


def kernel_bias(K, spec):
    """Exact projection bias of REG-L implied by the kernel for a single-hop homogeneous-gamma response."""
    if spec.kind != "param" or spec.w2:
        return np.nan
    return float(-np.trapezoid(K * curvature(spec)[1], U))


def intervals(row, K, p, st, y, bg):
    """Interval endpoints and breakdown curvature for one replicate. `bg` is the REG-L coefficient on g; `row` already holds REG-L, REG-L_se, REG-L_se_iid, d3_c2, d3_se2."""
    s = summary(K, p)
    I, Ip, Im = s["k_I"], s["k_Ip"], s["k_Im"]
    tau_hat = row["REG-L"]
    sd_y = float(y.std())
    M = {"A": 2 * max(abs(bg), 0.05 * sd_y), "B": 2 * abs(row["d3_c2"]) + 4 * row["d3_se2"]}
    sgn = 0
    if row["d3_se2"] > 0 and abs(row["d3_c2"]) / row["d3_se2"] > 2:
        sgn = 1 if row["d3_c2"] > 0 else -1
    pbar = float(st["z"].mean())
    out = dict(k_M_A=M["A"], k_M_B=M["B"], k_sgn=sgn, **s)
    for rule, Mv in M.items():
        for sename, se in (("sw", row["REG-L_se"]), ("iid", row["REG-L_se_iid"])):
            w = 1.96 * se
            out[f"h9_{rule}_{sename}_two_lo"], out[f"h9_{rule}_{sename}_two_hi"] = tau_hat - w - Mv * I, tau_hat + w + Mv * I
            if sgn == 1:        # c in [0, M] (convex): bias in [-M I+, +M I-]
                out[f"h9_{rule}_{sename}_sig_lo"], out[f"h9_{rule}_{sename}_sig_hi"] = tau_hat - Mv * Im - w, tau_hat + Mv * Ip + w
            elif sgn == -1:     # c in [-M, 0] (concave): bias in [-M I-, +M I+]
                out[f"h9_{rule}_{sename}_sig_lo"], out[f"h9_{rule}_{sename}_sig_hi"] = tau_hat - Mv * Ip - w, tau_hat + Mv * Im + w
            else:
                out[f"h9_{rule}_{sename}_sig_lo"], out[f"h9_{rule}_{sename}_sig_hi"] = out[f"h9_{rule}_{sename}_two_lo"], out[f"h9_{rule}_{sename}_two_hi"]
            B = Mv * ((1 - pbar) ** 2 + pbar ** 2) / 2
            out[f"h9_{rule}_{sename}_tay_lo"], out[f"h9_{rule}_{sename}_tay_hi"] = tau_hat - w - B, tau_hat + w + B
    for m in (0.5, 1, 2, 4, 8):
        Mv = m * max(abs(bg), 0.05 * sd_y)
        w = 1.96 * row["REG-L_se"]
        out[f"h9_m{m:g}_lo"], out[f"h9_m{m:g}_hi"] = tau_hat - w - Mv * I, tau_hat + w + Mv * I
    w = 1.96 * row["REG-L_se"]
    out["k_Mstar0"] = max(0.0, abs(tau_hat) - w) / I
    out["k_MstarDM"] = max(0.0, abs(tau_hat - row["DM"]) - w) / I
    return out


RHO = (0, 1, 2, 4, 8, 16)


def bulk_tail(row, K, st, spec, y, bg):
    """PREREG addendum 4: split the kernel integral at the realised exposure cloud. Bulk = [q01, q99] of the replicate's realised exposures g1;
    M_in is estimated (rules A, B of addendum 2, both from data in the bulk), M_out = rho * M_in is assumed for the tail. Interval
    tau_hat +- (1.96 se_sandwich + M_in (I_in + rho I_out)); rho* is the ratio M_out/M_in at which the interval first contains 0 (or DM)."""
    a, b = (float(v) for v in np.quantile(st["g1"], [0.01, 0.99]))
    inb = (U >= a - 1e-12) & (U <= b + 1e-12)
    absK = np.abs(K)
    Iin = float(np.trapezoid(np.where(inb, absK, 0.0), U)); I = float(np.trapezoid(absK, U)); Iout = max(I - Iin, 0.0)
    u, c = _fine_curvature(spec)
    fin = (u >= a) & (u <= b)
    out = dict(k_a=a, k_b=b, k_Iin=Iin, k_Iout=Iout, k_cin=float(np.abs(c[fin]).max()) if fin.any() else 0.0,
               k_cout=float(np.abs(c[~fin]).max()) if (~fin).any() else 0.0)
    w = 1.96 * row["REG-L_se"]; tau_hat = row["REG-L"]
    for rule, Mv in (("A", row["k_M_A"]), ("B", row["k_M_B"])):
        for r in RHO:
            half = w + Mv * (Iin + r * Iout)
            out[f"h9r_{rule}_rho{r}_lo"], out[f"h9r_{rule}_rho{r}_hi"] = tau_hat - half, tau_hat + half
        for nm, gap in (("0", abs(tau_hat)), ("DM", abs(tau_hat - row["DM"]))):
            num = gap - w - Mv * Iin
            out[f"k_rhostar{nm}_{rule}"] = float(num / (Mv * Iout)) if Mv * Iout > 1e-12 else (np.inf if num > 0 else -np.inf)
    out["k_cout_over_MB"] = out["k_cout"] / row["k_M_B"] if row["k_M_B"] > 0 else np.inf
    out["k_cout_over_MA"] = out["k_cout"] / row["k_M_A"] if row["k_M_A"] > 0 else np.inf
    for i, v in enumerate(K):
        out[f"k_K{i}"] = float(v)
    return out


def _fine_curvature(spec, ngrid=2001):
    u = np.linspace(0, 1, ngrid)
    h = u[1] - u[0]
    H = spec.gamma * spec.H(u)
    c = np.zeros_like(u)
    c[1:-1] = (H[2:] - 2 * H[1:-1] + H[:-2]) / h ** 2
    c[0], c[-1] = c[1], c[-2]
    return u, c
