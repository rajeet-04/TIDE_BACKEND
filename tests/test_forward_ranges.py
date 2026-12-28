"""Check the chronological interval contract independently of the Haldia scores."""
import numpy as np
import pandas as pd
import pytest

from tide import ranges
from tide.forward_training import rolling_ranges


def rows(start, stop):
    year = np.repeat(np.arange(start, stop), 120)
    stamp = pd.to_datetime(year.astype(str), utc=True)
    errors = year - start + 1.0
    tags = dict(time_utc=stamp, horizon=1, origin=year, test_year=year, final=year >= 2018)
    events = pd.DataFrame(dict(**tags, state="High", kind="observed",
                               time_error_minutes=errors, height_error_m=errors / 10))
    hours = pd.DataFrame(dict(**tags, observed_m=errors, predicted_m=0))
    return events, hours


def test_calibration_never_sees_its_forecast_year():
    events, hours = rows(2014, 2020)
    prior, _ = rows(2009, 2014)
    before = rolling_ranges(events, hours, prior)
    events.loc[events.test_year == 2018, "time_error_minutes"] = 1000
    hours.loc[hours.test_year == 2018, "observed_m"] = 500
    after = rolling_ranges(events, hours, prior)
    pd.testing.assert_frame_equal(before[before.origin == 2018], after[after.origin == 2018])
    assert (after.calibration_through < after.origin).all()
    assert after.loc[after.origin == 2019, "upper"].max() > before.upper.max()


def test_early_history_changes_only_timing_and_rejects_overlap():
    events, hours = rows(2014, 2018)
    prior, _ = rows(2009, 2014)
    prior["time_error_minutes"] = 60
    prior["height_error_m"] = 900
    plain = ranges.calibrate(events, hours, year_blocks=True)
    table = ranges.calibrate(events, hours, year_blocks=True, timing_history=prior)
    assert (table[table.output == "high_time"].radius == 60).all()
    pd.testing.assert_frame_equal(plain[plain.output != "high_time"], table[table.output != "high_time"])
    with pytest.raises(ValueError, match="overlapping"):
        ranges.calibrate(events, hours, year_blocks=True, timing_history=events)


def test_absolute_ranks_and_year_deletion():
    errors = np.repeat([-1., 2., -4.], 120)
    years = np.repeat([2015, 2016, 2017], 120)
    radius, se = ranges._block_radius(errors, years, .1)
    assert radius == 4
    assert se == pytest.approx(np.std([4, 4, 2]) * np.sqrt(2))
    assert ranges._block_radius(np.arange(1, 101), np.ones(100), .1) == (91, 0)


def test_shorter_leads_only_backfill_missing_years():
    events, hours = rows(2014, 2018)
    second = hours[hours.test_year > 2014].copy()
    second["horizon"] = 2
    second["origin"] -= 1
    table = ranges.calibrate(events, pd.concat([hours, second]), year_blocks=True)
    level = table[(table.output == "level") & (table.season == "dry")].set_index("horizon")
    assert level.n.tolist() == [480, 480, 480]
    assert level.borrowed.tolist() == [0, 120, 480]


def test_year_bootstrap_matches_explicit_resampling(monkeypatch):
    # Unequal years require recomputing the rank for each resampled population.
    monkeypatch.setattr(ranges, "BOOTSTRAP_DRAWS", 50)
    years = np.repeat([2011, 2012, 2013], [7, 19, 33])
    errors = np.random.default_rng(6).random(len(years))
    observed = ranges._year_quantiles(errors, years, .1, np.random.default_rng(5))
    weights = np.random.default_rng(5).multinomial(3, [1/3] * 3, size=50)
    expected = []
    for counts in weights:
        sample = np.repeat(errors, counts[years - 2011])
        rank = min(len(sample), int(np.ceil(.9 * (len(sample) + 1))))
        expected.append(np.sort(sample)[rank - 1])
    np.testing.assert_array_equal(observed, expected)


def test_timing_pooling_preserves_state_season_and_separate_horizon_scores():
    prior, _ = rows(2009, 2014)
    events, hours = rows(2014, 2019)
    longer = events[events.test_year > 2014].copy()
    longer["origin"] -= 1
    longer["horizon"] = 2
    longer["time_error_minutes"] *= 2
    longer["height_error_m"] *= 2
    high = pd.concat([events, longer], ignore_index=True)
    both = pd.concat([high, high.assign(state="Low", time_error_minutes=high.time_error_minutes * 4)])
    prior = pd.concat([prior, prior.assign(state="Low", time_error_minutes=prior.time_error_minutes * 4)])
    table = ranges.calibrate(both, hours, year_blocks=True, timing_history=prior)
    dry = table[table.season == "dry"]
    widths = dry.pivot(index="output", columns="horizon", values="upper")
    assert widths.loc["high_time"].nunique() == 1
    assert widths.loc["high_height"].nunique() > 1
    np.testing.assert_allclose(widths.loc["low_time"], widths.loc["high_time"] * 4)
    scores = ranges.coverage(both, hours, table)
    assert set(scores.horizon) == {"all", 1, 2}
