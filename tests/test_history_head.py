from __future__ import annotations

import pytest
import torch

from decoupled_ts.residual_experiments import residual_loss
from decoupled_ts.residual_models import OutputDecompositionResidualModel

DAYS, VISIBLE, HOURS, CHANNELS = 6, 4, 24, 5


def _inputs() -> tuple[torch.Tensor, torch.Tensor]:
    torch.manual_seed(17)
    x = torch.randn(3, CHANNELS, DAYS * HOURS)
    mask = torch.ones_like(x)
    mask[:, 0, VISIBLE * HOURS :] = 0
    return x, mask


def _model(history_head: str | None) -> OutputDecompositionResidualModel:
    torch.manual_seed(3)
    return OutputDecompositionResidualModel(
        CHANNELS, DAYS, HOURS, 16, 4, 4, 4, 4, history_head=history_head, history_days=VISIBLE
    ).eval()


@pytest.mark.parametrize("history_head", ["full", "daymean"])
def test_history_path_starts_at_zero_and_keeps_centering(history_head: str) -> None:
    x, mask = _inputs()
    base, extended = _model(None), _model(history_head)
    assert torch.equal(base(x, mask)["residual_hat"], extended(x, mask)["residual_hat"])

    torch.nn.init.normal_(extended.history_out.weight)
    out = extended(x, mask)
    assert not torch.allclose(out["residual_hat"], base(x, mask)["residual_hat"])
    assert out["hour_component"].mean(dim=2).abs().max() < 1e-5


@pytest.mark.parametrize("history_head", ["full", "daymean"])
def test_history_path_ignores_hidden_days(history_head: str) -> None:
    x, mask = _inputs()
    model = _model(history_head)
    changed = x.clone()
    changed[:, 0, VISIBLE * HOURS :] += 100.0
    assert torch.equal(model.encode(x, mask)["history"], model.encode(changed, mask)["history"])


def test_daymean_history_has_no_day_order() -> None:
    x, mask = _inputs()
    model = _model("daymean")
    reordered = x.clone()
    reordered[:, 0, : VISIBLE * HOURS] = x[:, 0, : VISIBLE * HOURS].reshape(3, VISIBLE, HOURS).flip(1).reshape(3, -1)
    torch.testing.assert_close(model.encode(x, mask)["history"], model.encode(reordered, mask)["history"])


def test_future_only_loss_uses_hidden_cells() -> None:
    rb = {
        "observed": torch.ones(1, 2, 2),
        "residual": torch.zeros(1, 2, 2),
        "future_cells": torch.tensor([[[0.0, 0.0], [1.0, 1.0]]]),
    }
    out = {"residual_hat": torch.tensor([[[1.0, 1.0], [3.0, 3.0]]])}
    assert residual_loss(out, rb, {"loss": {}})["loss"].item() == pytest.approx(2.0)
    assert residual_loss(out, rb, {"loss": {"reconstruction_cells": "future"}})["loss"].item() == pytest.approx(3.0)
