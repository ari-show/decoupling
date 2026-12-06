from __future__ import annotations

import unittest
from pathlib import Path

import numpy as np

from decoupled_ts.data import _cache_path, _time_features, frame_to_examples
from test_weekday_features import _cfg, _frame


TIME_CHANNELS = (9, 10, 11, 12)


def _legacy_time_features(day_index: int, weekday: int | None = None) -> np.ndarray:
    """Verbatim copy of the pre-2-Exp-59 implementation, the bit-for-bit reference."""
    hours = np.arange(24, dtype=np.float32)
    hour_sin = np.sin(2 * np.pi * hours / 24.0)
    hour_cos = np.cos(2 * np.pi * hours / 24.0)
    dow = day_index % 7 if weekday is None else int(weekday) % 7
    dow_sin = np.full(24, np.sin(2 * np.pi * dow / 7.0), dtype=np.float32)
    dow_cos = np.full(24, np.cos(2 * np.pi * dow / 7.0), dtype=np.float32)
    return np.stack([hour_sin, hour_cos, dow_sin, dow_cos], axis=0)


def _cfg_enc(encoding: str | None, weekday_source: str = "calendar") -> dict:
    cfg = _cfg(weekday_source)
    if encoding is not None:
        cfg["time_encoding"] = encoding
    return cfg


class TimeFeatureTest(unittest.TestCase):
    def test_default_is_bit_identical_to_legacy(self) -> None:
        for day in range(30):
            for weekday in (None, day % 7, 3):
                legacy = _legacy_time_features(day, weekday)
                np.testing.assert_array_equal(_time_features(day, weekday), legacy)
                np.testing.assert_array_equal(_time_features(day, weekday, "sincos"), legacy)
                self.assertEqual(_time_features(day, weekday).dtype, legacy.dtype)

    def test_integer_is_scaled_position(self) -> None:
        feat = _time_features(0, weekday=6, encoding="integer")
        self.assertEqual(feat.shape, (4, 24))
        self.assertEqual(feat.dtype, np.float32)
        np.testing.assert_allclose(feat[0], np.arange(24) / 23.0, rtol=0, atol=1e-7)
        self.assertEqual(feat[0, 0], 0.0)
        self.assertEqual(feat[0, -1], 1.0)
        np.testing.assert_array_equal(feat[2], np.ones(24, dtype=np.float32))
        np.testing.assert_array_equal(feat[1], 0.0)
        np.testing.assert_array_equal(feat[3], 0.0)
        np.testing.assert_array_equal(_time_features(0, weekday=0, encoding="integer")[2], 0.0)

    def test_none_is_all_zero(self) -> None:
        feat = _time_features(5, weekday=2, encoding="none")
        self.assertEqual(feat.shape, (4, 24))
        self.assertEqual(feat.dtype, np.float32)
        np.testing.assert_array_equal(feat, 0.0)

    def test_unknown_encoding_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "time_encoding"):
            _time_features(0, encoding="onehot")
        with self.assertRaisesRegex(ValueError, "time_encoding"):
            _cache_path(_cfg_enc("onehot"), "train", 100)


class FrameTimeEncodingTest(unittest.TestCase):
    def setUp(self) -> None:
        self.frame = _frame({1: "2024-04-01", 2: "2024-04-02"}, days=16)

    def test_default_matches_explicit_sincos(self) -> None:
        for source in ("window_index", "calendar"):
            default = frame_to_examples(self.frame, _cfg_enc(None, source))
            explicit = frame_to_examples(self.frame, _cfg_enc("sincos", source))
            for a, b in zip(default, explicit, strict=True):
                np.testing.assert_array_equal(a.x, b.x)
                np.testing.assert_array_equal(a.mask, b.mask)

    def test_only_time_channels_change(self) -> None:
        base = frame_to_examples(self.frame, _cfg_enc(None))
        keep = [c for c in range(base[0].x.shape[0]) if c not in TIME_CHANNELS]
        for encoding in ("integer", "none"):
            other = frame_to_examples(self.frame, _cfg_enc(encoding))
            for a, b in zip(base, other, strict=True):
                self.assertEqual(a.x.shape, b.x.shape)
                np.testing.assert_array_equal(a.x[keep], b.x[keep])
                np.testing.assert_array_equal(a.mask, b.mask)

    def test_integer_uses_calendar_weekday(self) -> None:
        # Series 1 starts on Monday (dow 0), series 2 on Tuesday (dow 1).
        first, second = frame_to_examples(self.frame, _cfg_enc("integer"))
        np.testing.assert_allclose(first.x[11, ::24][:7], np.arange(7) / 6.0, atol=1e-7)
        np.testing.assert_allclose(second.x[11, 0], 1.0 / 6.0, atol=1e-7)
        np.testing.assert_allclose(first.x[9, :24], np.arange(24) / 23.0, atol=1e-7)

    def test_none_zeroes_time_channels(self) -> None:
        for example in frame_to_examples(self.frame, _cfg_enc("none")):
            np.testing.assert_array_equal(example.x[list(TIME_CHANNELS)], 0.0)

    def test_cache_path_is_tagged_only_for_non_default(self) -> None:
        legacy = _cache_path(_cfg(None), "train", 100)
        self.assertEqual(_cache_path(_cfg_enc("sincos", "window_index"), "train", 100), legacy)
        cal = _cache_path(_cfg("calendar"), "train", 100)
        self.assertEqual(_cache_path(_cfg_enc("sincos"), "train", 100), cal)
        self.assertEqual(_cache_path(_cfg_enc("integer"), "train", 100).name, cal.stem + "_tint.pt")
        self.assertEqual(_cache_path(_cfg_enc("none"), "train", 100).name, cal.stem + "_tnone.pt")
        self.assertEqual(_cache_path(_cfg_enc("none", "window_index"), "train", 100).name, legacy.stem + "_tnone.pt")
        self.assertIsInstance(legacy, Path)


if __name__ == "__main__":
    unittest.main()


class CrossAxisTimeFeatureTest(unittest.TestCase):
    """Axis encoders see only marginal stats, so the other axis' time channels carry no information.

    Over a 28-day window (4 whole weeks) the day-of-week channels average to a value that is the
    same for every hour, and the hour channels average to a value that is the same for every day.
    """

    def _grid(self, encoding: str):
        import torch

        feats = [_time_features(i, weekday=(3 + i) % 7, encoding=encoding) for i in range(28)]
        grid = torch.from_numpy(np.stack(feats, axis=0).transpose(0, 2, 1).copy())  # days x hours x 4
        return grid[None], torch.ones_like(grid[None])

    def test_cross_axis_channels_are_constant(self) -> None:
        from decoupled_ts.retail_models import axis_marginal_stats

        for encoding in ("sincos", "integer", "none"):
            grid, mask = self._grid(encoding)
            hour_stats = axis_marginal_stats(grid, mask, reduce_dim=1)[0]  # hours x 8 (mean4, std4)
            day_stats = axis_marginal_stats(grid, mask, reduce_dim=2)[0]  # days x 8
            # HourEncoder: dow channels (2, 3) and their stds (6, 7) do not vary over hours.
            for c in (2, 3, 6, 7):
                self.assertLess(float(hour_stats[:, c].max() - hour_stats[:, c].min()), 1e-6, (encoding, c))
            # DayEncoder: hour channels (0, 1) and their stds (4, 5) do not vary over days.
            for c in (0, 1, 4, 5):
                self.assertLess(float(day_stats[:, c].max() - day_stats[:, c].min()), 1e-6, (encoding, c))
            if encoding == "sincos":
                # sin/cos average to 0 over whole periods.
                self.assertLess(float(hour_stats[:, 2:4].abs().max()), 1e-6)
                self.assertLess(float(day_stats[:, 0:2].abs().max()), 1e-6)
