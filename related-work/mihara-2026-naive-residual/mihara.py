"""Mihara (JSAI 2026, 4Yin-A-33): residual-style combination of a naive forecast and a neural one.

Everything here maps ``(batch, visible_days, 24)`` sales history to a
``(batch, future_days, 24)`` forecast.
"""

from __future__ import annotations

import torch
from torch import nn

HOURS = 24


def masked_mean(values: torch.Tensor, weight: torch.Tensor, dim, fallback: torch.Tensor) -> torch.Tensor:
    count = weight.sum(dim=dim)
    mean = (values * weight).sum(dim=dim) / count.clamp_min(1.0)
    return torch.where(count > 0, mean, fallback)


def series_mean(sales: torch.Tensor, observed: torch.Tensor) -> torch.Tensor:
    return (sales * observed).sum(dim=(1, 2)) / observed.sum(dim=(1, 2)).clamp_min(1.0)


def naive_forecast(sales: torch.Tensor, observed: torch.Tensor, period_days: int, n_cycles: int, horizon: int) -> torch.Tensor:
    """Mean of the same phase over the last ``n_cycles`` visible cycles, repeated over the horizon.

    Stock-out cells are excluded; a phase with no observed cell falls back to the series mean.
    """
    length = period_days * n_cycles
    s = sales[:, -length:].reshape(len(sales), n_cycles, period_days, HOURS)
    o = observed[:, -length:].reshape(s.shape)
    fallback = series_mean(sales, observed)[:, None, None]
    cycle = masked_mean(s, o, 1, fallback)
    repeats = -(-horizon // period_days)
    return cycle.repeat(1, repeats, 1)[:, :horizon]


def fill_stockouts(sales: torch.Tensor, observed: torch.Tensor) -> torch.Tensor:
    """Replace stock-out cells by the series' same-hour mean (not part of the paper)."""
    fallback = series_mean(sales, observed)[:, None]
    hour_mean = masked_mean(sales, observed, 1, fallback)
    return torch.where(observed > 0, sales, hour_mean[:, None, :])


class DLinear(nn.Module):
    """Zeng et al. (2023), weights shared across series."""

    def __init__(self, length: int, horizon: int, kernel: int, init: str = "default"):
        super().__init__()
        self.kernel = kernel
        self.trend = nn.Linear(length, horizon)
        self.season = nn.Linear(length, horizon)
        # "mean" starts the output at the input mean, which doubles the level under Naive + Neural (a)
        if init == "mean":
            for layer in (self.trend, self.season):
                nn.init.constant_(layer.weight, 1.0 / length)
                nn.init.zeros_(layer.bias)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        pad = (self.kernel - 1) // 2
        padded = torch.cat([x[:, :1].expand(-1, pad), x, x[:, -1:].expand(-1, pad)], dim=1)
        trend = nn.functional.avg_pool1d(padded[:, None], self.kernel, stride=1)[:, 0]
        return self.trend(trend) + self.season(x - trend)


class PatchTST(nn.Module):
    """Nie et al. (2023), channel-independent, with instance normalisation."""

    def __init__(self, length: int, horizon: int, patch_len: int, stride: int, d_model: int,
                 n_heads: int, n_layers: int, d_ff: int, dropout: float):
        super().__init__()
        self.patch_len, self.stride = patch_len, stride
        n_patches = (length - patch_len) // stride + 2
        self.embed = nn.Linear(patch_len, d_model)
        self.position = nn.Parameter(torch.randn(1, n_patches, d_model) * 0.02)
        layer = nn.TransformerEncoderLayer(d_model, n_heads, d_ff, dropout, activation="gelu",
                                           batch_first=True, norm_first=True)
        self.encoder = nn.TransformerEncoder(layer, n_layers, enable_nested_tensor=False)
        self.head = nn.Linear(n_patches * d_model, horizon)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        mean = x.mean(dim=1, keepdim=True)
        std = x.std(dim=1, keepdim=True).clamp_min(1e-2)
        z = (x - mean) / std
        z = torch.cat([z, z[:, -1:].expand(-1, self.stride)], dim=1)
        patches = z.unfold(1, self.patch_len, self.stride)
        h = self.encoder(self.embed(patches) + self.position)
        return self.head(h.flatten(1)) * std + mean


class Combined(nn.Module):
    """``plain``: Neural. ``add``: Naive + Neural (a). ``weighted``: w Naive + (1 - w) Neural (b)."""

    def __init__(self, backbone: nn.Module, mode: str, cov_dim: int = 0, cov_hidden: int = 32):
        super().__init__()
        self.backbone, self.mode = backbone, mode
        self.w_logit = nn.Parameter(torch.zeros(())) if mode == "weighted" else None
        # extension, not in the paper: known-in-advance covariates of each future cell
        self.cov = nn.Sequential(nn.Linear(cov_dim, cov_hidden), nn.GELU(), nn.Linear(cov_hidden, 1)) if cov_dim else None

    def forward(self, history: torch.Tensor, naive: torch.Tensor, covariates: torch.Tensor) -> torch.Tensor:
        neural = self.backbone(history.flatten(1)).reshape(naive.shape)
        if self.cov is not None:
            neural = neural + self.cov(covariates).squeeze(-1)
        if self.mode == "plain":
            return neural
        if self.mode == "add":
            return naive + neural
        w = torch.sigmoid(self.w_logit)
        return w * naive + (1.0 - w) * neural


def series_mae(pred: torch.Tensor, target: torch.Tensor, observed: torch.Tensor) -> torch.Tensor:
    return ((pred - target).abs() * observed).sum(dim=(1, 2)) / observed.sum(dim=(1, 2)).clamp_min(1.0)


def training_loss(pred, naive, target, observed, alpha: float) -> torch.Tensor:
    """Per-series MAE, plus ``alpha * max(0, e_model - e_naive)`` when ``alpha > 0``."""
    error = series_mae(pred, target, observed)
    if alpha > 0:
        error = error + alpha * torch.relu(error - series_mae(naive, target, observed))
    return error[observed.sum(dim=(1, 2)) > 0].mean()
