from __future__ import annotations

import pytest
import torch

from decoupled_ts.residual_models import OutputDecompositionResidualModel

DAYS, VISIBLE, HOURS, CHANNELS = 6, 4, 24, 5


def _inputs() -> tuple[torch.Tensor, torch.Tensor]:
    torch.manual_seed(17)
    x = torch.randn(3, CHANNELS, DAYS * HOURS)
    mask = torch.ones_like(x)
    mask[:, 0, VISIBLE * HOURS :] = 0
    return x, mask


def _model(joint_profile: str | None) -> OutputDecompositionResidualModel:
    torch.manual_seed(3)
    return OutputDecompositionResidualModel(
        CHANNELS, DAYS, HOURS, 16, 4, 4, 4, 4, history_days=VISIBLE, joint_profile=joint_profile
    ).eval()


@pytest.mark.parametrize("joint_profile", ["global", "hour", "both"])
def test_joint_profile_starts_at_zero(joint_profile: str) -> None:
    x, mask = _inputs()
    assert torch.equal(_model(None)(x, mask)["residual_hat"], _model(joint_profile)(x, mask)["residual_hat"])


@pytest.mark.parametrize(
    ("joint_profile", "changed", "same"),
    [("global", "z_global", "z_hour"), ("hour", "z_hour", "z_global"), ("both", "z_global", None)],
)
def test_joint_profile_enters_the_latents_not_the_output(joint_profile: str, changed: str, same: str | None) -> None:
    x, mask = _inputs()
    base, model = _model(None), _model(joint_profile)
    for name in ("profile_to_global", "profile_to_hour"):
        if hasattr(model, name):
            torch.nn.init.normal_(getattr(model, name).weight)
    encoded, reference = model.encode(x, mask), base.encode(x, mask)
    assert "history" not in encoded
    assert not torch.allclose(encoded[changed], reference[changed])
    if same is not None:
        assert torch.equal(encoded[same], reference[same])
    # the decoder reads latents only, so the effect survives latent-only decoding
    assert not torch.allclose(model.decode_from_encoded(encoded)["residual_hat"], base.decode_from_encoded(reference)["residual_hat"])


def test_joint_profile_ignores_hidden_days() -> None:
    x, mask = _inputs()
    model = _model("both")
    for name in ("profile_to_global", "profile_to_hour"):
        torch.nn.init.normal_(getattr(model, name).weight)
    changed = x.clone()
    changed[:, 0, VISIBLE * HOURS :] += 100.0
    a, b = model.encode(x, mask), model.encode(changed, mask)
    assert torch.equal(a["z_global"], b["z_global"])
    assert torch.equal(a["z_hour"], b["z_hour"])


def test_unknown_mode_is_rejected() -> None:
    with pytest.raises(ValueError):
        _model("day")
