"""Point-forecast pipeline of Jimenez-Varon, Sun & Shang (2024, JCGS 33(4)).

"Forecasting High-Dimensional Functional Time Series: Application to
Sub-National Age-Specific Mortality" decomposes a panel of functional time
series ``Y[t, s, g](u)`` with a two-way functional ANOVA

    Y_{t,s}^g(u) = mu(u) + alpha_s(u) + beta^g(u) + X_{t,s}^g(u)          (paper eq. 1)

and forecasts only the residual ``X`` (functional principal component analysis
plus a scalar time-series model on the scores), then adds the deterministic
part ``mu + alpha_s + beta^g`` back (paper Sections 3.1-3.3).

Everything here is a plain numpy implementation of that point-forecast path.
Arrays use the layout ``(S, G, T, U)``:

    S  populations that get their own FPCA   (paper: states;  here: store-product series)
    G  groups forecast jointly in one FPCA    (paper: gender;  here: 1)
    T  time index of the functional series    (paper: years;   here: days)
    U  argument of the function               (paper: age;     here: hour of day)

Differences from the paper that are deliberate and documented in README.md:
  * no penalized-spline / monotone smoothing of the curves (hourly sales are not
    smooth, and the paper smooths mortality only because mortality is monotone in age);
  * missing cells (stock-outs) are excluded from the ANOVA means/medians and
    imputed with the deterministic part (residual 0) before FPCA;
  * the scalar score model is a conditional-least-squares AR(p<=2) with
    constant chosen by AICc, instead of ``auto.arima`` (T=21 per series is too
    short for a richer search);
  * the sieve-bootstrap prediction intervals (Section 3.4) are not implemented.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass

import numpy as np


# --------------------------------------------------------------------------
# Section 3.1: two-way functional ANOVA (FM-ANOVA by means, FMP-ANOVA by median polish)
# --------------------------------------------------------------------------
def functional_anova(y: np.ndarray, method: str = "mean", n_iter: int = 20) -> dict[str, np.ndarray]:
    """Estimate ``mu(u)``, ``alpha_s(u)``, ``beta^g(u)`` from ``y`` of shape (S, G, T, U).

    Missing cells are NaN. ``method="mean"`` is FM-ANOVA (paper p.1163 formulas);
    ``method="median"`` is FMP-ANOVA (functional median polish of Sun & Genton 2012),
    which pointwise-in-u replaces the means by medians and enforces
    ``median_s alpha_s = median_g beta^g = 0``.
    """
    _, g, _, u = y.shape
    s = y.shape[0]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        if method == "mean":
            mu = np.nanmean(y, axis=(0, 1, 2))
            alpha = np.nanmean(y, axis=(1, 2)) - mu
            beta = np.nanmean(y, axis=(0, 2)) - mu
        elif method == "median":
            r = y.copy()
            mu = np.zeros(u)
            alpha = np.zeros((s, u))
            beta = np.zeros((g, u))
            for _ in range(n_iter):
                d = np.nan_to_num(np.nanmedian(r, axis=(1, 2)))
                alpha += d
                r -= d[:, None, None, :]
                d = np.nan_to_num(np.nanmedian(r, axis=(0, 2)))
                beta += d
                r -= d[None, :, None, :]
            shift = np.median(alpha, axis=0)
            alpha -= shift
            mu = mu + shift
            shift = np.median(beta, axis=0)
            beta -= shift
            mu = mu + shift
        else:
            raise ValueError(f"unknown ANOVA method: {method!r}")
    return {"mu": mu, "alpha": alpha, "beta": beta}


def deterministic_part(y: np.ndarray, method: str = "mean") -> np.ndarray:
    """``mu(u) + alpha_s(u) + beta^g(u)`` with shape (S, G, U).

    Cells with no observation anywhere for a given (series, hour) fall back to the
    series' own observed mean, so that every series gets a finite deterministic curve.
    """
    parts = functional_anova(y, method)
    det = parts["mu"][None, None, :] + parts["alpha"][:, None, :] + parts["beta"][None, :, :]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        series_mean = np.nanmean(y, axis=(1, 2, 3))
    series_mean = np.where(np.isfinite(series_mean), series_mean, np.nanmean(y))
    # an hour with no observed cell for a series has no usable alpha_s(u) (NaN): use the series mean
    det = np.where(~np.isfinite(det), series_mean[:, None, None], det)
    return det


# --------------------------------------------------------------------------
# Section 3.2: FPCA of the residual curves, eigenvalue-ratio choice of K
# --------------------------------------------------------------------------
def select_k_evr(eigenvalues: np.ndarray, tau: float = 1e-3, kmax: int = 10) -> int:
    """Eigenvalue-ratio criterion of Li, Robinson & Shang (2021), as printed on paper p.1164.

    ``K = argmin_{1<=k<=kmax} { lambda_{k+1}/lambda_k * 1{lambda_k > tau} + 1{lambda_k < tau} }``.
    """
    kmax = int(min(kmax, len(eigenvalues) - 1))
    if kmax < 1:
        return 1
    lam = np.asarray(eigenvalues[: kmax + 1], dtype=np.float64)
    crit = np.empty(kmax)
    for k in range(1, kmax + 1):
        lk = lam[k - 1]
        ratio = lam[k] / lk if lk > 0 else 1.0
        crit[k - 1] = ratio * float(lk > tau) + float(lk < tau)
    return int(np.argmin(crit)) + 1


# --------------------------------------------------------------------------
# Section 3.3: scalar time-series forecast of the principal-component scores
# --------------------------------------------------------------------------
def _is_stationary(phi: np.ndarray) -> bool:
    if len(phi) == 0:
        return True
    roots = np.roots(np.concatenate([[1.0], -phi]))
    return bool(np.all(np.abs(roots) < 0.999))


def ar_forecast(x: np.ndarray, horizon: int, max_p: int = 2) -> np.ndarray:
    """AR(p) with constant, p in 0..max_p picked by AICc on a common sample (CLS fit)."""
    x = np.asarray(x, dtype=np.float64)
    t = len(x)
    if t <= max_p + 3 or float(np.ptp(x)) < 1e-12:
        return np.full(horizon, float(np.mean(x)))
    n = t - max_p
    target = x[max_p:]
    best: tuple[float, int, np.ndarray] | None = None
    for p in range(max_p + 1):
        cols = [np.ones(n)] + [x[max_p - j : t - j] for j in range(1, p + 1)]
        design = np.stack(cols, axis=1)
        coef = np.linalg.lstsq(design, target, rcond=None)[0]
        k = p + 2
        if n - k - 1 <= 0:
            continue
        if p > 0 and not _is_stationary(coef[1:]):
            continue
        rss = float(np.sum((target - design @ coef) ** 2))
        aicc = n * np.log(max(rss / n, 1e-300)) + 2 * k + 2 * k * (k + 1) / (n - k - 1)
        if best is None or aicc < best[0]:
            best = (aicc, p, coef)
    if best is None:
        return np.full(horizon, float(np.mean(x)))
    _, p, coef = best
    history = list(x[t - p :]) if p > 0 else []
    out = np.empty(horizon)
    for h in range(horizon):
        value = coef[0] + sum(coef[1 + j] * history[-1 - j] for j in range(p))
        out[h] = value
        if p > 0:
            history.append(value)
    return out


@dataclass
class HdftsConfig:
    anova: str = "mean"            # "mean" -> FM-ANOVA, "median" -> FMP-ANOVA
    score_model: str = "ar"        # "ar" (AICc AR(p<=2)), "zero" (no FTS forecast: ANOVA only)
    k_fixed: int | None = None     # fixed K for all series; None -> EVR rule
    tau: float = 1e-3
    kmax: int = 10
    max_p: int = 2


def hdfts_forecast(y: np.ndarray, n_visible: int, cfg: HdftsConfig) -> dict[str, np.ndarray]:
    """Fit on the first ``n_visible`` days of ``y`` (S, G, T, U; NaN = missing) and
    return in-sample fits and out-of-sample forecasts for all T days.

    Returns ``yhat`` (S, G, T, U) and ``k`` (S,), the number of retained components.
    """
    s, g, t_total, u = y.shape
    horizon = t_total - n_visible
    visible = y[:, :, :n_visible, :]

    det = deterministic_part(visible, cfg.anova)                         # (S, G, U)
    resid = visible - det[:, :, None, :]
    resid = np.nan_to_num(resid, nan=0.0)                               # imputed cells -> deterministic part
    # stack groups into one vector per day: (S, T, G*U)   (paper p.1165, Phi_s(u) block layout)
    stacked = resid.transpose(0, 2, 1, 3).reshape(s, n_visible, g * u)
    xbar = stacked.mean(axis=1)                                         # \bar X_s(u)
    centered = stacked - xbar[:, None, :]

    left, sing, right_t = np.linalg.svd(centered.astype(np.float64), full_matrices=False)
    eigenvalues = sing**2 / n_visible
    scores = left * sing[:, None, :]                                    # (S, T, r) = centered @ phi

    k_per_series = np.empty(s, dtype=np.int64)
    fit_stacked = np.empty((s, t_total, g * u))
    for i in range(s):
        k = cfg.k_fixed if cfg.k_fixed is not None else select_k_evr(eigenvalues[i], cfg.tau, cfg.kmax)
        k = int(min(k, scores.shape[2]))
        k_per_series[i] = k
        phi = right_t[i, :k, :]                                         # (K, G*U)
        if cfg.score_model == "ar":
            future_scores = np.stack(
                [ar_forecast(scores[i, :, j], horizon, cfg.max_p) for j in range(k)], axis=1
            )
        elif cfg.score_model == "zero":
            future_scores = np.zeros((horizon, k))
        else:
            raise ValueError(f"unknown score model: {cfg.score_model!r}")
        all_scores = np.concatenate([scores[i, :, :k], future_scores], axis=0)   # (T_total, K)
        fit_stacked[i] = xbar[i][None, :] + all_scores @ phi

    fit = fit_stacked.reshape(s, t_total, g, u).transpose(0, 2, 1, 3)
    yhat = det[:, :, None, :] + fit
    return {"yhat": yhat.astype(np.float32), "k": k_per_series}
