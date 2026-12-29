"""Score September's Haldia models, the current model and the weather correction on the same tides.

Writes output/backtest/haldia/weather/. The first run refits the September models (several minutes).
Usage: uv run python src/compare_haldia_versions.py
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from tide import backtest, forward, registry, weather
from tide.candidates import candidate
from tide.events import HEIGHT_GATE_M, TIME_GATE_MINUTES
from tide.ports import OUTPUT_DIR, ist_years

SAVED = ("A-wall-auto+shallow-side-notrend/lv:blend(mlp=0.75,lgbm-l31-m100-huber=0.25)"
         "/ev:blend(mlp=0.75,et=0.25)")
VERSIONS = ["september_pipeline", "september_saved", "current", "current_weather"]


def main() -> None:
    era5 = weather.load_era5()
    every = backtest.folds("haldia", {int(y) for y in set(ist_years(era5.index))})
    final = [f for f in every if f.final and f.horizon == 1]
    _, fitted, metadata, _ = registry.load_current("haldia")
    r = metadata["recipe"]
    current = forward.ForwardCandidate(forward.Recipe(
        fitted.model.config, *(np.float64(r[k]) for k in ("level", "time", "height")), r["device"], r["implementation"]))
    events, hours = {}, None
    for name, model, folds in (("september_pipeline", candidate("current_pipeline"), final),
                               ("september_saved", candidate(SAVED), final), ("current", current, every)):
        e, h = backtest.run("haldia", model, folds)
        e = e[(e["horizon"] == 1) & (e["kind"] == "observed") & e["predicted_time_utc"].notna()]
        events[name] = e.set_index(pd.to_datetime(e["observed_time_utc"], utc=True))
        hours = h[h["horizon"] == 1]

    residual = pd.Series((hours["observed_m"] - hours["predicted_m"]).to_numpy(),
                         pd.DatetimeIndex(hours["time_utc"]).floor("1h"))
    residual = residual[~residual.index.duplicated()]
    now = events["current"]
    tides = pd.DataFrame({"time_utc": now["predicted_time_utc"].to_numpy(), "state": now["state"].to_numpy(),
                          "height_error": now["height_error_m"].to_numpy(dtype=float),
                          "time_ok": (now["time_error_minutes"].abs() <= TIME_GATE_MINUTES).to_numpy()})
    table = weather.replay(residual, tides, era5, weather.load_archive(), weather.load_equator())
    table = table[table["output"] != "level"]
    # A predicted tide is identified by its hour and whether it is a high or a low water.
    key = pd.DataFrame({"time": pd.DatetimeIndex(now["predicted_time_utc"]).floor("1h"),
                        "output": np.where(now["state"] == "High", "high_height", "low_height"), "observed": now.index})
    table = table.merge(key, on=["time", "output"], validate="many_to_one")

    rows = []
    for name in VERSIONS:
        e = events["current" if name == "current_weather" else name].reindex(pd.DatetimeIndex(table["observed"]))
        height = table["corrected"].to_numpy() if name == "current_weather" else e["height_error_m"].to_numpy(dtype=float)
        minutes = e["time_error_minutes"].abs().to_numpy(dtype=float)
        rows.append(pd.DataFrame({"version": name, "observed": table["observed"], "day": table["day"], "year": table["year"],
                                  "tide": np.where(table["output"] == "high_height", "high", "low"),
                                  "height_error_cm": 100 * np.abs(height), "time_error_min": minutes,
                                  "hit_pct": 100.0 * ((minutes <= TIME_GATE_MINUTES) & (np.abs(height) <= HEIGHT_GATE_M))}))
    scored = pd.concat(rows, ignore_index=True)
    values = ["height_error_cm", "time_error_min", "hit_pct"]
    parts = [scored.groupby("version")[values].mean().assign(group="all", value="all")]
    parts += [scored.groupby(["version", by])[values].mean().reset_index(by).rename(columns={by: "value"}).assign(group=by)
              for by in ("tide", "year", "day")]
    out = OUTPUT_DIR / "backtest" / "haldia" / "weather"
    out.mkdir(parents=True, exist_ok=True)
    result = pd.concat(parts).reset_index()[["group", "value", "version", *values]].round(2)
    result.to_csv(out / "version_comparison.csv", index=False)

    month = pd.factorize(pd.DatetimeIndex(table["observed"]).strftime("%Y-%m"))[0]
    size = np.bincount(month)
    draws = np.random.default_rng(0).integers(0, len(size), (4000, len(size)))
    hits = {v: scored.loc[scored["version"] == v, "hit_pct"].to_numpy() for v in VERSIONS}
    gains = []
    for base in VERSIONS[:-1]:
        difference = hits["current_weather"] - hits[base]
        by_month = np.bincount(month, difference)
        low, high = np.percentile(by_month[draws].sum(1) / size[draws].sum(1), [2.5, 97.5])
        gains.append({"baseline": base, "hit_gain_points": difference.mean(), "low_95": low, "high_95": high})
    pd.DataFrame(gains).round(2).to_csv(out / "weather_gain.csv", index=False)
    print(result.to_string(index=False))
    print(pd.DataFrame(gains).round(2).to_string(index=False))
    print(f"{table['observed'].nunique()} tides, {len(table)} forecasts, "
          f"{table['observed'].min():%Y-%m-%d} to {table['observed'].max():%Y-%m-%d}")


if __name__ == "__main__":
    main()
