import json

import numpy as np
import pandas as pd
import pytest

from test_forecast import current_model  # noqa: F401  (fixture)
from tide import forecast, weather

ISSUE = pd.Timestamp("2026-10-01", tz="UTC")
N = len(weather.INPUTS)


def winds(value=0.0, end=ISSUE):
    days = pd.date_range(end - pd.Timedelta(days=100), end - pd.Timedelta(days=1), freq="1D")
    return pd.DataFrame(value, index=days, columns=weather.REMOTE)


def live(value, wind=0.0):
    return lambda now: (runs(value), winds(wind))


def runs(value=1.0, issue=ISSUE):
    return {issue - pd.Timedelta(days=3 * k): np.full((190, N), value) for k in range(5)}


@pytest.fixture
def saved(current_model):  # noqa: F811
    """A correction of 0.01 m x the 6-hour mean of the first input for a week, then 0.01, 0.02 and 0.03 m x the
    10-day mean of the first equatorial wind in weeks 2, 3 and 4."""
    width = N * len(weather.WINDOWS) + len(weather.REMOTE) * len(weather.REMOTE_WINDOWS)
    coef = np.zeros(width)
    coef[0] = 0.01
    remote = len(weather.REMOTE) * len(weather.REMOTE_WINDOWS)
    slow = [{"climatology": np.zeros((7, remote)).tolist(), "scale": np.ones(remote).tolist(),
             "coef": [0.01 * week] + [0.0] * (remote - 1)} for week in (1, 2, 3)]
    data = {"base_version": current_model, "climatology": np.zeros((7, width)).tolist(), "scale": np.ones(width).tolist(),
            "coef": coef.tolist(), "gefs_offset": [0.0] * N,
            "radius_m": {o: [0.1 * (d + 1) for d in range(7)] for o in weather.OUTPUTS},
            "radius_min": {o: [10.0 + d for d in range(7)] for o in ("high_time", "low_time")},
            "timing": {"typical_range_m": 3.0, "High": [-20.0, 0.0], "Low": [-30.0, 0.0]},
            "slow": {"lags_days": weather.SLOW_LAGS, "models": slow,
                     "radius_m": {o: [0.8, 0.9, 1.0] for o in weather.OUTPUTS}}}
    weather.path("haldia").write_text(json.dumps(data))
    return data


def test_the_fit_recovers_a_known_response():
    times = pd.date_range("2018-01-01", periods=24 * 900, freq="1h", tz="UTC")
    rng = np.random.default_rng(0)
    inputs = pd.DataFrame(rng.normal(size=(len(times), N))).rolling(48, min_periods=1).mean().to_numpy() * 7
    x = weather.features(inputs)
    truth = 0.05 * x[:, N]                                             # the 24-hour mean of the first input
    model = weather.WeatherModel.fit(times[:15000], x[:15000], truth[:15000])
    guess = model.predict(times, x)[15000:]
    assert np.corrcoef(guess, truth[15000:])[0, 1] > 0.95


def test_features_never_use_later_weather():
    rng = np.random.default_rng(1)
    a = rng.normal(size=(400, N))
    b = a.copy()
    b[300:] += 50
    np.testing.assert_allclose(weather.features(a)[:300], weather.features(b)[:300])


def test_equatorial_winds_are_a_week_old_and_never_forecast():
    times = pd.date_range(ISSUE, periods=weather.MAX_HOURS, freq="1h")
    known = winds()
    assert np.isfinite(weather.remote_features(known, times)).all()          # known before the issue time

    def moved(day):
        changed = known.copy()
        changed.loc[ISSUE - pd.Timedelta(days=day)] = 50.0
        return (weather.remote_features(changed, times) != weather.remote_features(known, times)).any(axis=1)

    assert not moved(1).any()                                                # may still be publishing
    assert not moved(2)[:144].any() and moved(2)[144:].all()                 # first used on the seventh day


def test_history_uses_only_runs_issued_by_then():
    available = {**runs(1.0), ISSUE + pd.Timedelta(days=3): np.full((190, N), 99.0)}
    times, values = weather.stitch(available, ISSUE)
    assert times[weather.HISTORY] == ISSUE and np.isfinite(values).all()
    assert (values == 1.0).all()


def test_heights_times_and_ranges_move(saved):
    plain = forecast.predict("haldia", ISSUE, hours=48)
    result, problem = weather.apply(plain, fetch=live(10.0))
    assert problem is None
    np.testing.assert_allclose(result.levels["height_m"], plain.levels["height_m"] + 0.1)
    np.testing.assert_allclose(result.events["height_m"], plain.events["height_m"] + 0.1)
    minutes = (result.events["time_utc"] - plain.events["time_utc"]).dt.total_seconds() / 60
    np.testing.assert_allclose(minutes, np.where(plain.events["state"] == "High", -2.0, -3.0), atol=1e-6)   # 0.1 m higher
    np.testing.assert_allclose(minutes, result.events["weather_time_shift_minutes"], atol=1e-6)
    assert (result.events["time_ist"] == result.events["time_utc"]).all()
    spread = (result.events["time_upper_utc"] - result.events["time_lower_utc"]).dt.total_seconds() / 120
    assert set(spread.round(6)) == {10.0, 11.0}
    assert result.frequency["event_times_utc"][0] != plain.frequency["event_times_utc"][0]
    half = (result.levels["upper_90"] - result.levels["lower_90"]) / 2
    np.testing.assert_allclose(half, [0.1] * 24 + [0.2] * 24)
    assert (result.levels["flags"] == "").all()
    assert "weather_correction_m" not in plain.levels                 # the input is left alone


def test_weeks_two_to_four_use_equatorial_winds_alone(saved):
    plain = forecast.predict("haldia", ISSUE, hours=24 * 28)
    result, problem = weather.apply(plain, fetch=live(10.0, wind=5.0))
    assert problem is None
    np.testing.assert_allclose(result.levels["weather_correction_m"], np.repeat([0.1, 0.05, 0.1, 0.15], 168))
    np.testing.assert_allclose((result.levels["upper_90"] - result.levels["lower_90"]) / 2,
                               np.repeat([0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7] + [0.8] * 7 + [0.9] * 7 + [1.0] * 7, 24))
    assert (result.levels["flags"] == np.repeat(["", weather.SLOW_ONLY], [168, 504])).all()
    late = (plain.events["time_utc"] >= ISSUE + pd.Timedelta(days=7)).to_numpy()
    assert late.any() and not late.all()
    np.testing.assert_allclose(result.events.loc[late, "height_upper_m"] - result.events.loc[late, "height_m"],
                               0.8 + 0.1 * ((plain.events.loc[late, "time_utc"] - ISSUE).dt.days // 7 - 1))
    for column in ("time_utc", "time_lower_utc", "time_upper_utc"):       # times are corrected for a week only
        assert (result.events.loc[late, column] == plain.events.loc[late, column]).all()
    assert (result.events["weather_time_shift_minutes"].to_numpy() != 0).tolist() == (~late).tolist()


def test_later_weeks_need_no_wind_after_the_issue_time():
    known = winds()
    for week, lag in enumerate(weather.SLOW_LAGS, 1):
        times = pd.date_range(ISSUE + pd.Timedelta(days=7 * week), periods=168, freq="1h")
        assert np.isfinite(weather.remote_features(known, times, lag)).all()


def test_only_28_days_are_corrected(saved):
    plain = forecast.predict("haldia", ISSUE - pd.Timedelta(hours=5), hours=24 * 30)
    result, _ = weather.apply(plain, fetch=live(10.0))
    lead = (result.levels["time_utc"] - ISSUE) / pd.Timedelta(hours=1)
    inside = ((lead >= 0) & (lead < 672)).to_numpy()
    assert (result.levels["flags"].str.contains(weather.NO_WEATHER).to_numpy() == ~inside).all()
    for column in ("height_m", "lower_90", "upper_90"):
        np.testing.assert_allclose(result.levels.loc[~inside, column], plain.levels.loc[~inside, column])
    late = result.events["flags"].str.contains(weather.NO_WEATHER)
    assert late.any() and not late.all()
    for column in ("time_utc", "time_lower_utc", "time_upper_utc", "height_m"):
        assert (result.events.loc[late, column] == plain.events.loc[late, column]).all()


def offline(now):
    raise OSError("network down")


@pytest.mark.parametrize("fetch", [
    offline,
    lambda now: ({ISSUE: np.ones((190, N))}, winds()),                       # no weather history
    lambda now: (runs(), winds(end=ISSUE - pd.Timedelta(days=2))),           # stale equatorial winds
])
def test_missing_weather_falls_back_to_the_standard_forecast(saved, fetch):
    plain = forecast.predict("haldia", ISSUE, hours=24)
    result, problem = weather.apply(plain, fetch=fetch)
    assert problem
    pd.testing.assert_series_equal(result.levels["height_m"], plain.levels["height_m"])
    assert (result.levels["flags"] == weather.NO_WEATHER).all() and (result.events["flags"] == weather.NO_WEATHER).all()


def test_a_correction_built_for_another_model_is_refused(saved):
    weather.path("haldia").write_text(json.dumps({**saved, "base_version": "other"}))
    _, problem = weather.apply(forecast.predict("haldia", ISSUE, hours=24), fetch=live(1.0))
    assert "other" in problem


def test_files_gain_a_column_only_with_weather(saved, tmp_path):
    plain = forecast.predict("haldia", ISSUE, hours=24)
    forecast.write_outputs(plain, tmp_path / "a")
    forecast.write_outputs(weather.apply(plain, fetch=live(1.0))[0], tmp_path / "b")
    before, after = (list(pd.read_csv(tmp_path / d / "hourly_water_levels.csv").columns) for d in "ab")
    assert after == before + ["weather_correction_m"]


def test_replay_never_learns_from_the_year_a_run_was_issued_in():
    rng = np.random.default_rng(2)
    hours = pd.date_range("2018-07-01", "2021-01-20 23:00", freq="1h", tz="UTC")
    era5 = pd.DataFrame(rng.normal(size=(len(hours), N)), index=hours, columns=weather.INPUTS)
    days = pd.date_range("2018-01-01", "2021-01-20", freq="1D", tz="UTC")
    daily = pd.DataFrame(rng.normal(size=(len(days), len(weather.REMOTE))), index=days, columns=weather.REMOTE)
    last = pd.Timestamp("2020-12-30", tz="UTC")
    archive = {t: era5.loc[t:t + pd.Timedelta(hours=189)].to_numpy() for t in pd.date_range(end=last, periods=45, freq="3D")}
    when = pd.date_range(hours[0], hours[-1], freq="6h", tz="UTC")
    tides = pd.DataFrame({"time_utc": when, "state": np.resize(["High", "Low"], len(when)), "range": rng.uniform(2, 5, len(when)),
                          "height_error": 0.0, "time_error": rng.normal(size=len(when))})
    residual = pd.Series(rng.normal(size=len(hours)), index=hours)
    later = residual.copy()
    later.loc["2020-06-01":"2020-12-31 18:00"] += 5 * era5.loc["2020-06-01":"2020-12-31 18:00", weather.INPUTS[0]]

    moved = tides.assign(time_error=tides["time_error"].where(tides["time_utc"] < "2020-01-01", 40.0))

    def january(values, events):
        table = weather.replay(values, events, era5, archive, daily)
        return table[(table["issued"] == last) & (table["year"] == 2021)][["correction", "time_shift"]].to_numpy()

    before = january(residual, tides)
    assert len(before) > 100
    np.testing.assert_array_equal(before, january(later, moved))


def test_timing_recovers_a_known_shift():
    rng = np.random.default_rng(3)
    states, rise, ranges = np.resize(["High", "Low"], 4000), rng.normal(0, 0.15, 4000), rng.uniform(2, 5, 4000)
    late = np.where(states == "High", -20 * rise, -30 * rise + 5 * rise * (ranges - 3.5)) + rng.normal(0, 1, 4000)
    timing = weather.TideTiming.fit(states, rise, ranges, late)
    np.testing.assert_allclose(timing.predict(["High", "Low"], np.array([0.1, 0.1]), np.array([3.5, 3.5])), [-2, -3], atol=0.2)
    assert timing.predict(["Low"], np.array([9.0]), np.array([np.nan]))[0] == -weather.MAX_TIME_SHIFT


def test_tide_range_skips_missing_tides():
    times = pd.to_datetime(["2026-01-01 00:00", "2026-01-01 06:00", "2026-01-02 06:00", "2026-01-02 12:00"], utc=True)
    np.testing.assert_allclose(weather.tide_ranges(times, [5.0, 1.0, 4.0, 2.0]), [4, 4, 2, 2])
    assert np.isnan(weather.tide_ranges(times[:1], [5.0])).all()


def test_the_window_applies_to_the_shifted_times(saved):
    plain = forecast.predict("haldia", ISSUE, hours=96)
    tide = plain.events["time_utc"].iloc[5]
    minute = pd.Timedelta(minutes=1)
    # The tide moves 2 or 3 minutes earlier: out of a window that starts 1 minute before it ...
    starts, _ = weather.predict("haldia", tide - minute, hours=24, fetch=live(10.0))
    assert (starts.events["time_utc"] >= tide - minute).all()
    assert starts.events["time_utc"].iloc[0] > tide + pd.Timedelta(hours=3)
    # ... and into a window that ends 1 minute before it.
    ends, _ = weather.predict("haldia", tide - pd.Timedelta(hours=24), end=tide - minute, fetch=live(10.0))
    assert tide - pd.Timedelta(minutes=4) < ends.events["time_utc"].iloc[-1] < tide - minute
    assert ends.frequency["count"].sum() == len(ends.events)


def test_without_weather_the_window_matches_the_standard_forecast(saved):
    plain = forecast.predict("haldia", ISSUE, hours=48)
    result, problem = weather.predict("haldia", ISSUE, hours=48, fetch=offline)
    assert problem
    columns = [c for c in plain.events.columns if c != "flags"]
    pd.testing.assert_frame_equal(result.events[columns], plain.events[columns])
    pd.testing.assert_frame_equal(result.frequency, plain.frequency)


def test_slow_replay_never_learns_from_the_year_a_run_was_issued_in():
    rng = np.random.default_rng(4)
    hours = pd.date_range("2009-07-01", "2014-01-25 23:00", freq="1h", tz="UTC")
    days = pd.date_range("2009-01-01", "2014-01-25", freq="1D", tz="UTC")
    daily = pd.DataFrame(rng.normal(size=(len(days), len(weather.REMOTE))), index=days, columns=weather.REMOTE)
    when = pd.date_range(hours[0], hours[-1], freq="6h", tz="UTC")
    tides = pd.DataFrame({"time_utc": when, "state": np.resize(["High", "Low"], len(when)), "range": rng.uniform(2, 5, len(when)),
                          "height_error": 0.0, "time_error": 0.0})
    residual = pd.Series(rng.normal(size=len(hours)), index=hours)
    in_2013 = (hours >= "2013-01-01") & (hours < "2013-12-31 18:00")
    signal = 20 * weather.remote_features(daily, hours, 14)[:, 0]
    later = residual + np.where(in_2013, signal, 0.0)

    def early_january(values):
        table = weather.replay_slow(values, tides, hours, daily)
        # Even the week-2 runs for these hours were issued in 2013.
        return table[(table["year"] == 2014) & (table["time"] < "2014-01-07")]["correction"].to_numpy()

    before = early_january(residual)
    assert len(before) > 300
    np.testing.assert_array_equal(before, early_january(later))
