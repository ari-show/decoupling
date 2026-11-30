from __future__ import annotations

import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from decoupled_ts.data import _cache_path, frame_to_examples


DOW_SIN, DOW_COS = 11, 12


def _frame(start_dates: dict[int, str], days: int) -> pd.DataFrame:
    rows = []
    for product_id, start in start_dates.items():
        for dt in pd.date_range(start, periods=days, freq="D"):
            rows.append(
                {
                    "store_id": 0,
                    "product_id": product_id,
                    "city_id": 0,
                    "dt": dt.strftime("%Y-%m-%d"),
                    "hours_sale": [0.1] * 24,
                    "hours_stock_status": [0] * 24,
                    "discount": 1.0,
                    "holiday_flag": 0.0,
                    "activity_flag": 0.0,
                    "precpt": 0.0,
                    "avg_temperature": 20.0,
                    "avg_humidity": 70.0,
                    "avg_wind_level": 1.5,
                }
            )
    return pd.DataFrame(rows)


def _cfg(weekday_source: str | None) -> dict:
    cfg = {
        "sample_id_columns": ["store_id", "product_id"],
        "static_id_columns": ["city_id", "store_id", "product_id"],
        "daily_numeric_columns": [
            "discount",
            "holiday_flag",
            "activity_flag",
            "precpt",
            "avg_temperature",
            "avg_humidity",
            "avg_wind_level",
        ],
        "hourly_sales_column": "hours_sale",
        "hourly_stock_column": "hours_stock_status",
        "stockout_value": 1,
        "series_days": 16,
        "forecast_windows": 2,
        "window_size": 24,
        "cache_dir": "cache",
    }
    if weekday_source is not None:
        cfg["weekday_source"] = weekday_source
    return cfg


def _daily_dow(example) -> np.ndarray:
    return np.stack([example.x[DOW_SIN, ::24], example.x[DOW_COS, ::24]], axis=1)


class WeekdayFeatureTest(unittest.TestCase):
    def setUp(self) -> None:
        # 2024-04-01 is a Monday; the second series starts one day later.
        self.frame = _frame({1: "2024-04-01", 2: "2024-04-02"}, days=16)

    def test_calendar_weekday_aligns_series_with_different_start_dates(self) -> None:
        first, second = frame_to_examples(self.frame, _cfg("calendar"))
        # Day i+1 of the first series and day i of the second share a calendar date.
        np.testing.assert_allclose(_daily_dow(first)[1:], _daily_dow(second)[:-1], atol=1e-6)
        # Monday maps to phase 0.
        np.testing.assert_allclose(_daily_dow(first)[0], [0.0, 1.0], atol=1e-6)
        np.testing.assert_allclose(_daily_dow(second)[0], [np.sin(2 * np.pi / 7), np.cos(2 * np.pi / 7)], atol=1e-6)

    def test_window_index_is_default_and_ignores_the_calendar(self) -> None:
        legacy = frame_to_examples(self.frame, _cfg(None))
        explicit = frame_to_examples(self.frame, _cfg("window_index"))
        for a, b in zip(legacy, explicit):
            np.testing.assert_array_equal(a.x, b.x)
        # Both series start at phase 0 although they start on different weekdays.
        np.testing.assert_allclose(_daily_dow(legacy[0]), _daily_dow(legacy[1]), atol=1e-6)

    def test_only_weekday_channels_change(self) -> None:
        legacy = frame_to_examples(self.frame, _cfg(None))
        calendar = frame_to_examples(self.frame, _cfg("calendar"))
        keep = [c for c in range(legacy[1].x.shape[0]) if c not in (DOW_SIN, DOW_COS)]
        np.testing.assert_array_equal(legacy[1].x[keep], calendar[1].x[keep])
        np.testing.assert_array_equal(legacy[1].mask, calendar[1].mask)

    def test_cache_path_is_unchanged_by_default_and_tagged_for_calendar(self) -> None:
        legacy = _cache_path(_cfg(None), "train", 100)
        self.assertEqual(legacy, Path("cache") / "train_self-target_d16_w24_f2_city_id_store_id-product_id_100.pt")
        self.assertEqual(_cache_path(_cfg("window_index"), "train", 100), legacy)
        self.assertEqual(_cache_path(_cfg("calendar"), "train", 100).name, legacy.stem + "_wcal.pt")

    def test_unknown_weekday_source_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "weekday_source"):
            _cache_path(_cfg("iso"), "train", 100)


if __name__ == "__main__":
    unittest.main()
