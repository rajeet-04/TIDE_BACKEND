"""Optional weather correction (spec 4.4, layer S) for forecasts up to 28 days ahead.

Wind and pressure over the northern Bay of Bengal move Haldia's water level within days. Winds along
the equator raise or lower the whole bay over weeks to months, so their past values are known in time.
A ridge regression learns both links from past weather and the residuals of one-year-ahead forecasts.
Days 1-7 use both. Days 8-28 use the equatorial winds alone, with one model for each week, and
correct heights only.
At forecast time it runs on NOAA GEFS data. Tides also arrive a few minutes earlier when the water
is raised, and later when it is lowered, so days 1-7 shift tide times in proportion to the correction.

- fit and scored by `build`, which writes models/<port>/weather.json
- applied by `apply`, on request (`tide predict --weather`)
- if anything it needs is missing, the forecast is returned unchanged with a flag
"""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd

from tide import registry
from tide.events import HEIGHT_GATE_M, TIME_GATE_MINUTES
from tide.ports import DATA_DIR, IST, ROOT, ist_years

SITES = {"mouth": (21.5, 88.25), "bay": (20.0, 88.5), "odisha": (19.5, 87.0)}
INPUTS = [f"{site}_{kind}" for site in SITES for kind in ("tx", "ty", "p")]  # wind stress (m2/s2), pressure (hPa)
WINDOWS = (6, 24, 72, 240)       # trailing means, hours
EQUATOR = {"west": (0, 70), "central": (0, 80), "east": (0, 90), "andaman": (15, 94)}
REMOTE = [f"{site}_{kind}" for site in EQUATOR for kind in ("tx", "ty")]  # daily mean wind stress (m2/s2)
REMOTE_WINDOWS = (10, 30, 90)    # trailing means, days
REMOTE_LAG = 7                   # days between the last wind used and the hour corrected: no wind forecast needed
RIDGE = 0.3                      # chosen on 2013-2019
HISTORY = 260                    # hours of weather needed before the forecast is issued
STEP = 72                        # history is stitched from the first 72 h of runs issued 3 days apart
MAX_HOURS = 168                  # local weather and equatorial winds
SLOW_LAGS = (14, 21, 28)         # equatorial winds alone in weeks 2, 3 and 4: days between the last wind and the hour
SLOW_RIDGE = 3.0                 # chosen on 2013-2019
SLOW_FIRST_YEAR = 2013           # first year scored; earlier years only train
SLOW_REPORT_YEAR = 2020          # accuracy is reported from this year on
TOTAL_HOURS = 24 * SLOW_LAGS[-1]
OUTPUTS = ("level", "high_height", "low_height")
TIME_OUTPUTS = {"high_height": "high_time", "low_height": "low_time"}
TIMING_RIDGE = 0.03              # chosen on 2013-2019
TIMING_FIRST_YEAR = 2010         # the first year with two earlier years to learn the height correction from
MAX_TIME_SHIFT = 30.0            # minutes
PAD = pd.Timedelta(hours=12)     # covers the largest shift, and the tide before the first one
NO_WEATHER = "no_weather_correction"
SLOW_ONLY = "equatorial_winds_only"
GEFS_URL = "https://data.dynamical.org/noaa/gefs/forecast-35-day/latest.zarr"
ANALYSIS_URL = "https://data.dynamical.org/noaa/gefs/analysis/latest.zarr"
DATA = DATA_DIR / "weather"
CACHE = ROOT / ".cache" / "weather"


def features(inputs: np.ndarray) -> np.ndarray:
    """Trailing means of hourly inputs: one block of len(INPUTS) columns per window."""
    table = pd.DataFrame(inputs)
    return np.column_stack([table.rolling(w, min_periods=w // 2).mean().to_numpy() for w in WINDOWS])


def remote_features(daily: pd.DataFrame, times: pd.DatetimeIndex, lag: int = REMOTE_LAG) -> np.ndarray:
    """Trailing means of the daily equatorial winds, ending `lag` days before each hour's UTC day.
    NaN where that day is missing, so stale winds are never carried forward."""
    days = daily[REMOTE].asfreq("1D")
    wanted = times.floor("1D") - pd.Timedelta(days=lag + 1)
    return np.column_stack([days.rolling(w, min_periods=w // 2).mean().reindex(wanted).to_numpy() for w in REMOTE_WINDOWS])


def design(times: pd.DatetimeIndex, inputs: np.ndarray, daily: pd.DataFrame) -> np.ndarray:
    return np.column_stack([features(inputs), remote_features(daily, times)])


def _season(times: pd.DatetimeIndex) -> np.ndarray:
    angle = 2 * np.pi * times.dayofyear.to_numpy() / 365.25
    return np.column_stack([np.ones(len(times))] + [f(k * angle) for k in (1, 2, 3) for f in (np.cos, np.sin)])


@dataclass
class WeatherModel:
    climatology: np.ndarray      # seasonal cycle of each feature
    scale: np.ndarray
    coef: np.ndarray

    @classmethod
    def fit(cls, times: pd.DatetimeIndex, x: np.ndarray, residual: np.ndarray, ridge: float = RIDGE) -> "WeatherModel":
        """x comes from `design` or `remote_features`; residual is observed minus forecast. Hours missing either are skipped."""
        season = _season(times)
        known = np.isfinite(x).all(axis=1)
        if not known.any():
            raise ValueError("no complete weather to fit on")
        climatology = np.linalg.lstsq(season[known], x[known], rcond=None)[0]
        anomaly = x - season @ climatology
        scale = anomaly[known].std(axis=0)
        used = known & np.isfinite(residual)
        a, y = anomaly[used] / scale, residual[used]
        coef = np.linalg.solve(a.T @ a + ridge * len(a) * np.eye(a.shape[1]), a.T @ (y - y.mean()))
        return cls(climatology, scale, coef)

    def predict(self, times: pd.DatetimeIndex, x: np.ndarray) -> np.ndarray:
        """Height correction in metres; NaN where the weather is unknown."""
        return ((x - _season(times) @ self.climatology) / self.scale) @ self.coef


def tide_ranges(times, heights) -> np.ndarray:
    """Metres between each tide and the one before it, or the one after when the one before is missing."""
    hours = (pd.DatetimeIndex(times) - pd.Timestamp("2000-01-01", tz="UTC")) / pd.Timedelta(hours=1)
    gaps, steps = np.diff(np.asarray(hours, dtype=float)), np.abs(np.diff(np.asarray(heights, dtype=float)))
    steps = np.where((gaps > 0) & (gaps < 9), steps, np.nan)
    before, after = np.r_[np.nan, steps], np.r_[steps, np.nan]
    return np.where(np.isfinite(before), before, after)[:len(gaps) + 1]


@dataclass
class TideTiming:
    """Minutes to add to predicted tide times, from the height correction (m) and the tide's range (m)."""
    typical_range: float
    coef: dict[str, np.ndarray]

    def _inputs(self, correction, ranges) -> np.ndarray:
        ranges = np.where(np.isfinite(ranges), ranges, self.typical_range)
        return np.column_stack([correction, correction * (ranges - self.typical_range)])

    @classmethod
    def fit(cls, states, correction, ranges, late) -> "TideTiming":
        """late is observed minus predicted time in minutes."""
        model = cls(float(np.nanmean(ranges)), {})
        x = model._inputs(correction, ranges)
        for state in ("High", "Low"):
            used = (np.asarray(states) == state) & np.isfinite(x).all(axis=1) & np.isfinite(late)
            scale = x[used].std(axis=0)
            a, y = x[used] / scale, late[used]
            model.coef[state] = np.linalg.solve(a.T @ a + TIMING_RIDGE * len(a) * np.eye(2), a.T @ (y - y.mean())) / scale
        return model

    def predict(self, states, correction, ranges) -> np.ndarray:
        x, high = self._inputs(correction, ranges), np.asarray(states) == "High"
        return np.clip(np.where(high, x @ self.coef["High"], x @ self.coef["Low"]), -MAX_TIME_SHIFT, MAX_TIME_SHIFT)


def ensemble_inputs(u: np.ndarray, v: np.ndarray, pressure_pa: np.ndarray) -> np.ndarray:
    """Hourly INPUTS from 3-hourly GEFS (member, lead, site) arrays. Stress is averaged after squaring."""
    speed = np.hypot(u, v)
    three_hourly = np.stack([(speed * u).mean(axis=0), (speed * v).mean(axis=0), pressure_pa.mean(axis=0) / 100], axis=-1)
    three_hourly = three_hourly.reshape(len(three_hourly), -1)
    lead = np.arange(len(three_hourly)) * 3
    return np.column_stack([np.interp(np.arange(lead[-1] + 1), lead, c) for c in three_hourly.T])


def stitch(runs: dict[pd.Timestamp, np.ndarray], issue: pd.Timestamp) -> tuple[pd.DatetimeIndex, np.ndarray]:
    """Weather from HISTORY hours before the issue time to the end of its run, using only runs issued by then."""
    times = pd.date_range(issue - pd.Timedelta(hours=HISTORY), periods=HISTORY + len(runs[issue]), freq="1h")
    out = np.full((len(times), len(INPUTS)), np.nan)
    for start in sorted(r for r in runs if r <= issue):
        values = runs[start] if start == issue else runs[start][:STEP]
        at = int((start - times[0]) / pd.Timedelta(hours=1))
        first, last = max(at, 0), min(at + len(values), len(times))
        if last > first:
            out[first:last] = values[first - at:last - at]
    return times, out


# --- fitting and scoring -------------------------------------------------------------------------

def load_era5() -> pd.DataFrame:
    table = pd.read_csv(DATA / "era5_inputs.csv.gz", index_col=0, parse_dates=True)[INPUTS]
    return table.tz_localize("UTC") if table.index.tz is None else table


def load_equator() -> pd.DataFrame:
    return pd.read_csv(DATA / "equator_daily.csv", index_col=0, parse_dates=True)[REMOTE].tz_localize("UTC")


def load_archive() -> dict[pd.Timestamp, np.ndarray]:
    """Archived GEFS runs as hourly inputs, by issue time."""
    with np.load(DATA / "gefs_inputs.npz") as saved:
        return {pd.Timestamp(str(t), tz="UTC"): x.astype(float) for t, x in zip(saved["issued"], saved["inputs"])}


def offsets(runs: dict, era5: pd.DataFrame) -> pd.DataFrame:
    """GEFS minus ERA5 over the first 72 h of each run."""
    rows = {}
    for issue, values in runs.items():
        truth = era5.reindex(pd.date_range(issue, periods=STEP, freq="1h")).to_numpy()
        rows[issue] = (values[:STEP] - truth).mean(axis=0)
    return pd.DataFrame.from_dict(rows, orient="index", columns=INPUTS).sort_index()


def replay(residual: pd.Series, events: pd.DataFrame, era5: pd.DataFrame, runs: dict,
           daily: pd.DataFrame) -> pd.DataFrame:
    """Score archived runs as if live. Coefficients use the years before the issue date; the GEFS offset uses runs
    at least 9 days old, because ERA5 is published about 5 days late.

    events needs time_utc (predicted), state, range (m), and height_error and time_error (predicted minus
    observed, metres and minutes)."""
    years = np.asarray(ist_years(era5.index))
    known = residual.reindex(era5.index).to_numpy()
    offset = offsets(runs, era5)
    x = design(era5.index, era5.to_numpy(), daily)
    models, rows = {}, []
    # What the height correction would have been at each past tide, learning only from the years before it.
    past_tides = pastcast(events, era5, x, known, models)
    timings = {}
    for issue in sorted(runs):
        earlier = offset[offset.index <= issue - pd.Timedelta(days=9)]
        if len(earlier) < 38:                                  # about four months to estimate the offset
            continue
        times, inputs = stitch(runs, issue)
        local = design(times, inputs - earlier.mean().to_numpy(), daily)
        ahead = slice(HISTORY, HISTORY + MAX_HOURS)
        target = np.asarray(ist_years(times[ahead]))
        # Coefficients are fixed at issue, so a late-December run never learns from the days it forecasts.
        cutoff = int(ist_years(pd.DatetimeIndex([issue]))[0])
        if cutoff not in models:
            past = years < cutoff
            models[cutoff] = WeatherModel.fit(era5.index[past], x[past], known[past])
        if cutoff not in timings:
            timings[cutoff] = _timing(events[past_tides["year"].to_numpy() < cutoff], past_tides[past_tides["year"] < cutoff])
        scored = target <= years.max()
        rows.append(pd.DataFrame({"issued": issue, "time": times[ahead][scored],
                                  "day": np.arange(MAX_HOURS)[scored] // 24 + 1, "year": target[scored], "cutoff": cutoff,
                                  "correction": models[cutoff].predict(times, local)[ahead][scored]}))
    return _outcome_table(rows, era5.index, known, events, timings)


def replay_slow(residual: pd.Series, events: pd.DataFrame, hours: pd.DatetimeIndex, daily: pd.DataFrame) -> pd.DataFrame:
    """Score the equatorial winds alone in weeks 2-4, with every day as an issue date. No wind forecast is involved.

    `day` is 1, 2 or 3 for weeks 2, 3 and 4. Coefficients use the years before the earliest run that could have
    forecast each hour. Tide times are left alone: shifting them gained nothing reliable this far ahead."""
    years, known, rows = np.asarray(ist_years(hours)), residual.reindex(hours).to_numpy(), []
    for step, lag in enumerate(SLOW_LAGS, 1):
        x = remote_features(daily, hours, lag)
        cutoffs = np.asarray(ist_years(hours - pd.Timedelta(days=lag)))
        for cutoff in np.unique(cutoffs[years >= SLOW_FIRST_YEAR]):
            now, past = (cutoffs == cutoff) & (years >= SLOW_FIRST_YEAR), years < cutoff
            model = WeatherModel.fit(hours[past], x[past], known[past], SLOW_RIDGE)
            rows.append(pd.DataFrame({"time": hours[now], "day": step, "year": years[now], "cutoff": cutoff,
                                      "correction": model.predict(hours[now], x[now])}))
    return _outcome_table(rows, hours, known, events, {})


def _outcome_table(rows: list, hours: pd.DatetimeIndex, known: np.ndarray, events: pd.DataFrame, timings: dict) -> pd.DataFrame:
    """Corrections joined to the hourly levels and tides they apply to, with errors before and after."""
    hourly = pd.DataFrame({"time": hours, "output": "level", "error": -known, "time_error": np.nan})
    tides = pd.DataFrame({"time": pd.DatetimeIndex(events["time_utc"]).floor("1h"),
                          "output": np.where(events["state"] == "High", "high_height", "low_height"),
                          "error": events["height_error"].to_numpy(), "time_error": events["time_error"].to_numpy(),
                          "range": events["range"].to_numpy()})
    truth = pd.concat([hourly, tides], ignore_index=True).dropna(subset=["error"])
    table = pd.concat(rows, ignore_index=True).dropna().merge(truth, on="time")
    table["corrected"] = table["error"] + table["correction"]
    table["time_shift"] = 0.0
    for cutoff, timing in timings.items():
        at = ((table["cutoff"] == cutoff) & (table["output"] != "level")).to_numpy()
        part = table[at]
        table.loc[at, "time_shift"] = timing.predict(np.where(part["output"] == "high_height", "High", "Low"),
                                                     part["correction"].to_numpy(), part["range"].to_numpy())
    table["time_corrected"] = table["time_error"] + table["time_shift"]
    return table


def pastcast(events: pd.DataFrame, era5: pd.DataFrame, x: np.ndarray, known: np.ndarray, models: dict) -> pd.DataFrame:
    """Out-of-sample height corrections from past weather at each tide, with the tide's year."""
    years = np.asarray(ist_years(era5.index))
    correction = np.full(len(years), np.nan)
    for year in np.unique(years):
        past, now = years < year, years == year
        if year < TIMING_FIRST_YEAR or not np.isfinite(x[past]).all(axis=1).any():
            continue
        if year not in models:
            models[year] = WeatherModel.fit(era5.index[past], x[past], known[past])
        correction[now] = models[year].predict(era5.index[now], x[now])
    when = pd.DatetimeIndex(events["time_utc"])
    return pd.DataFrame({"year": np.asarray(ist_years(when)),
                         "correction": pd.Series(correction, era5.index).reindex(when.floor("1h")).to_numpy()})


def _timing(events: pd.DataFrame, past: pd.DataFrame) -> TideTiming:
    return TideTiming.fit(events["state"], past["correction"].to_numpy(), events["range"].to_numpy(),
                          -events["time_error"].to_numpy())


def _radius(errors: np.ndarray, years: np.ndarray, level: float = 0.9) -> float:
    """Absolute-error quantile plus a leave-one-year-out standard error, as in tide.ranges."""
    size = np.abs(errors)
    blocks = np.unique(years)
    if len(blocks) < 2:
        return float(np.quantile(size, level))
    left_out = [np.quantile(size[years != y], level) for y in blocks]
    return float(np.quantile(size, level) + np.sqrt(len(blocks) - 1) * np.std(left_out))


def _outcomes(table: pd.DataFrame) -> pd.DataFrame:
    """Corrected errors of every output: levels and heights in metres, tide times in minutes."""
    columns = ["day", "year", "output", "corrected"]
    times = table[table["output"] != "level"]
    times = times.assign(output=times["output"].map(TIME_OUTPUTS), corrected=times["time_corrected"])
    return pd.concat([table[columns], times[columns]], ignore_index=True)


def calibrate(table: pd.DataFrame) -> dict[str, list[float]]:
    """90% half-widths by day ahead, in metres for levels and heights and minutes for times."""
    return {o: [_radius(p["corrected"].to_numpy(), p["year"].to_numpy()) for _, p in part.groupby("day")]
            for o, part in _outcomes(table).groupby("output")}


def coverage(table: pd.DataFrame, first_year: int = 0) -> pd.DataFrame:
    """Share inside the 90% range when each year (from first_year) is scored with ranges from earlier years only."""
    rows = []
    for year in sorted(table["year"].unique())[1:]:
        if year < first_year:
            continue
        now, radii = _outcomes(table[table["year"] == year]), calibrate(table[table["year"] < year])
        for output, part in now.groupby("output"):
            width = np.asarray(radii[output])[part["day"].to_numpy() - 1]
            rows.append({"year": int(year), "output": output, "covered": int((part["corrected"].abs() <= width).sum()),
                         "n": len(part)})
    out = pd.DataFrame(rows)
    pooled = out.groupby("output", as_index=False)[["covered", "n"]].sum().assign(year="all")
    return pd.concat([pooled, out], ignore_index=True).assign(covered_pct=lambda t: 100 * t["covered"] / t["n"])


def scores(table: pd.DataFrame, gate: float = HEIGHT_GATE_M) -> pd.DataFrame:
    """Joint hits, height and time errors by day ahead, without and with the correction, on the same tides."""
    tides = table[table["output"] != "level"]
    def row(part):
        ok, ok_weather = (part[c].abs() <= TIME_GATE_MINUTES for c in ("time_error", "time_corrected"))
        return pd.Series({"tides": len(part), "joint_pct": 100 * (ok & (part["error"].abs() <= gate)).mean(),
                          "joint_weather_pct": 100 * (ok_weather & (part["corrected"].abs() <= gate)).mean(),
                          "height_mae_cm": 100 * part["error"].abs().mean(),
                          "height_mae_weather_cm": 100 * part["corrected"].abs().mean(),
                          "time_mae_min": part["time_error"].abs().mean(),
                          "time_mae_weather_min": part["time_corrected"].abs().mean()})
    return tides.groupby("day")[["error", "corrected", "time_error", "time_corrected"]].apply(row)


def past_tides(events: pd.DataFrame) -> pd.DataFrame:
    """The events `replay` needs, from one-year-ahead backtest rows."""
    seen = events[(events["horizon"] == 1) & (events["kind"] == "observed") & events["predicted_time_utc"].notna()]
    seen = seen.sort_values("predicted_time_utc")
    return pd.DataFrame({"time_utc": pd.DatetimeIndex(seen["predicted_time_utc"]), "state": seen["state"].to_numpy(),
                         "range": tide_ranges(seen["predicted_time_utc"], seen["predicted_height_m"]),
                         "height": seen["predicted_height_m"].to_numpy(dtype=float),
                         "height_error": seen["height_error_m"].to_numpy(dtype=float),
                         "time_error": seen["time_error_minutes"].to_numpy(dtype=float)})


def path(slug: str) -> Path:
    return registry.MODELS_DIR / slug / "weather.json"


def hindcast(slug: str, n_jobs: int = 1) -> tuple[str, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """The current model's one-year-ahead forecasts of past years, so every error is out of sample.

    Returns the model version, hourly observed_m and predicted_m, the tides for `replay`, and past weather."""
    from tide import backtest, forward

    version, fitted, metadata, _ = registry.load_current(slug)
    if "recipe" not in metadata:
        raise ValueError("the weather correction needs a walk-forward model")
    recipe = metadata["recipe"]
    weights = [np.float64(recipe[k]) for k in ("level", "time", "height")]
    candidate = forward.ForwardCandidate(forward.Recipe(fitted.model.config, *weights, recipe["device"], recipe["implementation"]))
    era5 = load_era5()
    events, hours = backtest.run(slug, candidate, backtest.folds(slug, {int(y) for y in ist_years(era5.index)}), n_jobs=n_jobs)
    hours = hours[hours["horizon"] == 1]
    hours = hours.set_index(pd.DatetimeIndex(hours["time_utc"]).floor("1h"))[["observed_m", "predicted_m"]]
    return version, hours[~hours.index.duplicated()], past_tides(events), era5


def build(slug: str, n_jobs: int = 1) -> list[pd.DataFrame]:
    """Replay the archive, calibrate ranges, fit on every year and save.

    Returns scores and coverage for days 1-7, then for weeks 2-4."""
    version, hours, tides, era5 = hindcast(slug, n_jobs)
    residual = hours["observed_m"] - hours["predicted_m"]
    runs, daily = load_archive(), load_equator()
    table = replay(residual, tides, era5, runs, daily)
    x, known = design(era5.index, era5.to_numpy(), daily), residual.reindex(era5.index).to_numpy()
    model = WeatherModel.fit(era5.index, x, known)
    timing = _timing(tides, pastcast(tides, era5, x, known, {}))
    result, covered, radius = scores(table), coverage(table), calibrate(table)
    slow = replay_slow(residual, tides, era5.index, daily)
    recent, slow_radius = slow[slow["year"] >= SLOW_REPORT_YEAR], calibrate(slow)
    slow_result = scores(recent).rename(index=lambda d: d + 1).rename_axis("week")
    slow_covered = coverage(slow, SLOW_REPORT_YEAR)
    slow_covered = slow_covered[slow_covered["output"].isin(OUTPUTS)]
    slow_models = [WeatherModel.fit(era5.index, remote_features(daily, era5.index, lag), known, SLOW_RIDGE) for lag in SLOW_LAGS]
    saved = {"base_version": version, "inputs": INPUTS, "windows": WINDOWS, "remote": REMOTE,
             "remote_windows": REMOTE_WINDOWS, "remote_lag_days": REMOTE_LAG, "ridge": RIDGE,
             "climatology": model.climatology.tolist(), "scale": model.scale.tolist(), "coef": model.coef.tolist(),
             "gefs_offset": offsets(runs, era5).mean().tolist(), "radius_m": {o: radius[o] for o in OUTPUTS},
             "radius_min": {o: radius[o] for o in TIME_OUTPUTS.values()},
             "timing": {"typical_range_m": timing.typical_range, **{s: c.tolist() for s, c in timing.coef.items()}},
             "scores": result.reset_index().to_dict("records"), "coverage": covered.to_dict("records"),
             "slow": {"lags_days": SLOW_LAGS, "ridge": SLOW_RIDGE,
                      "models": [{k: getattr(m, k).tolist() for k in ("climatology", "scale", "coef")} for m in slow_models],
                      "radius_m": {o: slow_radius[o] for o in OUTPUTS},
                      "scores": slow_result.reset_index().to_dict("records"),
                      "coverage": slow_covered.to_dict("records")},
             "attribution": "Contains modified Copernicus Climate Change Service information (ERA5). "
                            "NOAA GEFS data processed by dynamical.org (CC BY 4.0)."}
    path(slug).write_text(json.dumps(saved, indent=1) + "\n")
    return [result, covered, slow_result, slow_covered]


# --- live use --------------------------------------------------------------------------------------

def open_gefs():
    """The public GEFS archive and the points to read from it."""
    import xarray as xr

    data = xr.open_zarr(GEFS_URL, chunks=None)[["wind_u_10m", "wind_v_10m", "pressure_reduced_to_mean_sea_level"]]
    return data, {"latitude": xr.DataArray([s[0] for s in SITES.values()], dims="site"),
                  "longitude": xr.DataArray([s[1] for s in SITES.values()], dims="site")}


def read_run(data, point, issue: pd.Timestamp) -> np.ndarray:
    """Hourly inputs for the first 190 hours of one GEFS run."""
    naive = issue.tz_localize(None)
    if naive not in pd.DatetimeIndex(data["init_time"].values):
        raise LookupError(f"GEFS run {naive} is missing")
    part = data.sel(init_time=naive).sel(point, method="nearest").isel(lead_time=slice(0, 64)).load()
    values = ensemble_inputs(*(part[k].transpose("ensemble_member", "lead_time", "site").values for k in data.data_vars))
    if not np.isfinite(values).all():
        raise LookupError(f"GEFS run {naive} is incomplete")
    return values


def fetch_runs(before: pd.Timestamp) -> dict[pd.Timestamp, np.ndarray]:
    """The newest GEFS run issued by `before` and the four, 3 days apart, that supply its history."""
    data, point = open_gefs()
    issued = pd.DatetimeIndex(data["init_time"].values).tz_localize("UTC")
    issued = issued[issued <= before]
    if len(issued) == 0:
        raise LookupError("no archived GEFS run that early")

    def cached(issue):
        path = CACHE / f"gefs_{issue:%Y%m%d%H}.npy"
        if path.exists():
            return np.load(path)
        values = read_run(data, point, issue)
        CACHE.mkdir(parents=True, exist_ok=True)
        np.save(path, values)
        return values

    # The newest run may still be publishing, so step back a day if it is incomplete.
    for latest in issued[::-1][:3]:
        wanted = [latest - pd.Timedelta(hours=STEP) * k for k in range(5)]
        try:
            with ThreadPoolExecutor(5) as pool:
                return dict(zip(wanted, pool.map(cached, wanted)))
        except LookupError:
            continue
    raise LookupError("recent GEFS runs are incomplete")


def equator_daily(start, end) -> pd.DataFrame:
    """Daily mean equatorial wind stress from NOAA's GEFS analysis; days without all 8 values are left out."""
    import xarray as xr

    data = xr.open_zarr(ANALYSIS_URL, chunks=None)[["wind_u_10m", "wind_v_10m"]]

    def one(site):
        lat, lon = EQUATOR[site]
        part = data.sel(latitude=lat, longitude=lon, method="nearest").sel(time=slice(start, end)).load()
        u, v = part["wind_u_10m"].to_series(), part["wind_v_10m"].to_series()
        return pd.DataFrame({f"{site}_tx": np.hypot(u, v) * u, f"{site}_ty": np.hypot(u, v) * v})

    with ThreadPoolExecutor(len(EQUATOR)) as pool:
        table = pd.concat(pool.map(one, EQUATOR), axis=1)[REMOTE].dropna().tz_localize("UTC")
    by_day = table.resample("1D")
    return by_day.mean()[by_day.size() == 8].rename_axis("date_utc")


def fetch_live(now: pd.Timestamp) -> tuple[dict[pd.Timestamp, np.ndarray], pd.DataFrame]:
    """GEFS runs, and the equatorial winds the newest run's 7 days need."""
    runs = fetch_runs(now)
    issue = max(runs)
    path = CACHE / f"equator_{issue:%Y%m%d}.csv"
    if path.exists():
        return runs, pd.read_csv(path, index_col=0, parse_dates=True)
    first = issue - pd.Timedelta(days=max(REMOTE_WINDOWS) + REMOTE_LAG + 2)
    daily = equator_daily(f"{first:%Y-%m-%d}", f"{issue - pd.Timedelta(days=1):%Y-%m-%d}")
    CACHE.mkdir(parents=True, exist_ok=True)
    daily.to_csv(path)
    return runs, daily


def _flagged(flags: pd.Series, where, name: str = NO_WEATHER) -> pd.Series:
    added = flags.where(flags == "", flags + "|") + name
    return flags.where(~np.asarray(where, dtype=bool), added)


def predict(port_slug: str, start, end=None, hours: float | None = None, step_minutes: int = 60, *,
            version: str | None = None, fetch=fetch_live, now: pd.Timestamp | None = None):
    """tide.forecast.predict with the weather correction, and a note when it could not be applied.

    Tides just outside the window are corrected too, and the window is applied to the corrected times."""
    from tide import forecast
    from tide.ports import to_utc

    plain = forecast.predict(port_slug, start, end, hours, step_minutes, version=version)
    first = to_utc(start)
    last = to_utc(end) if end is not None else first + pd.Timedelta(hours=hours)
    around = forecast.predict(port_slug, first - PAD, last + PAD, version=version)
    result, note = apply(replace(plain, events=around.events), fetch=fetch, now=now)
    inside = (result.events["time_utc"] >= first) & (result.events["time_utc"] < last)
    events = result.events[inside].reset_index(drop=True)
    return replace(result, events=events, frequency=forecast.frequency(events)), note


def apply(forecast, *, fetch=fetch_live, now: pd.Timestamp | None = None):
    """The forecast with weather-corrected heights for 28 days and tide times for 7, from the newest GEFS run.

    Days 8-28 use equatorial winds alone and carry the flag `equatorial_winds_only`. Other times keep their original values and carry the flag `no_weather_correction`. So does the
    whole forecast when the correction, its base model or the weather is unavailable."""
    from tide.forecast import frequency

    levels, events = forecast.levels.copy(), forecast.events.copy()
    levels["weather_correction_m"], events["weather_correction_m"], events["weather_time_shift_minutes"] = 0.0, 0.0, 0.0
    note = None
    try:
        saved = json.loads(path(forecast.port).read_text())
        if saved["base_version"] != forecast.version:
            raise LookupError(f"the weather correction was built for {saved['base_version']}")
        runs, daily = fetch(now if now is not None else pd.Timestamp.now(tz="UTC"))
        issue = max(runs)
        times, inputs = stitch(runs, issue)
        model = WeatherModel(*(np.asarray(saved[k]) for k in ("climatology", "scale", "coef")))
        values = model.predict(times, design(times, inputs - np.asarray(saved["gefs_offset"]), daily))[HISTORY:HISTORY + MAX_HOURS]
        later = pd.date_range(issue + pd.Timedelta(hours=MAX_HOURS), periods=168, freq="1h")
        for week, (lag, part) in enumerate(zip(saved["slow"]["lags_days"], saved["slow"]["models"], strict=True)):
            hours = later + pd.Timedelta(days=7 * week)
            slow = WeatherModel(*(np.asarray(part[k]) for k in ("climatology", "scale", "coef")))
            values = np.append(values, slow.predict(hours, remote_features(daily, hours, lag)))
        # Height half-widths for each of days 1-7, then weeks 2-4.
        radius = {o: np.array(saved["radius_m"][o] + saved["slow"]["radius_m"][o]) for o in OUTPUTS}
        minutes_90 = {o: np.array(saved["radius_min"][o]) for o in TIME_OUTPUTS.values()}
        if not np.isfinite(values).all() or len(values) != TOTAL_HOURS:
            raise LookupError("the weather history has gaps")
    except Exception as error:  # an optional input must never stop a tide forecast
        note = f"{type(error).__name__}: {error}"
        for table in (levels, events):
            table["flags"] = _flagged(table["flags"], np.ones(len(table), dtype=bool))
        return replace(forecast, levels=levels, events=events), note

    def reach(table):
        lead = ((table["time_utc"] - issue) / pd.Timedelta(hours=1)).to_numpy(dtype=float)
        return lead, (lead >= 0) & (lead < TOTAL_HOURS)

    def widths(lead, radii):
        step = np.where(lead < MAX_HOURS, lead // 24, 6 + lead // 168)
        return radii[np.arange(len(lead)), np.clip(step, 0, radii.shape[1] - 1).astype(int)] if len(lead) else lead

    def correct(table, height, lower, upper, radii):
        lead, inside = reach(table)
        shift = np.where(inside, np.interp(lead, np.arange(TOTAL_HOURS), values), 0.0)
        width = widths(lead, radii)
        table["weather_correction_m"] = shift
        table[height] = table[height] + shift
        table[lower] = np.where(inside, table[height] - width, table[lower])
        table[upper] = np.where(inside, table[height] + width, table[upper])
        table["flags"] = _flagged(_flagged(table["flags"], ~inside), inside & (lead >= MAX_HOURS), SLOW_ONLY)

    correct(levels, "height_m", "lower_90", "upper_90", np.tile(radius["level"], (len(levels), 1)))
    if len(events):
        high = (events["state"] == "High").to_numpy()[:, None]
        ranges = tide_ranges(events["time_utc"], events["height_m"])
        lead, _ = reach(events)
        soon = (lead >= 0) & (lead < MAX_HOURS)                # later tides keep their standard times and time ranges
        correct(events, "height_m", "height_lower_m", "height_upper_m", np.where(high, radius["high_height"], radius["low_height"]))
        timing = TideTiming(saved["timing"]["typical_range_m"], {s: np.asarray(saved["timing"][s]) for s in ("High", "Low")})
        minutes = np.where(soon, timing.predict(events["state"], events["weather_correction_m"].to_numpy(), ranges), 0.0)
        spread = pd.to_timedelta(widths(lead, np.where(high, minutes_90["high_time"], minutes_90["low_time"])), unit="min")
        events["weather_time_shift_minutes"] = minutes
        events["time_utc"] = events["time_utc"] + pd.to_timedelta(minutes, unit="min")
        events["time_ist"] = events["time_utc"].dt.tz_convert(IST)
        events["time_lower_utc"] = events["time_lower_utc"].where(~soon, events["time_utc"] - spread)
        events["time_upper_utc"] = events["time_upper_utc"].where(~soon, events["time_utc"] + spread)
    return replace(forecast, levels=levels, events=events, frequency=frequency(events)), note
