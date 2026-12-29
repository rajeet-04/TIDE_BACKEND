# Running and reproducing

## Make a forecast

Install the weather extra once:

```bash
uv sync --extra weather
```

Then run a forecast with the weather correction:

```bash
uv run --extra weather tide predict --port haldia --start 2026-12-29 --hours 72 --weather
```

Leave out `--weather` for the standard forecast. The first weather forecast of the day takes about 30 seconds. Later ones
reuse the files in `.cache/weather/`.

Heights are above chart datum. The column `weather_correction_m` shows how much the weather changed each height, and
`weather_time_shift_minutes` how far it moved each tide (negative means earlier).
Rows for days 8 to 28 carry the flag `equatorial_winds_only`, and later rows `no_weather_correction`.

## Reproduce the results

| Command | What it does |
|---|---|
| `uv run tide weather-build --port haldia` | Replays the archived forecasts, prints accuracy and range checks, and saves the correction |
| `uv run python src/compare_haldia_versions.py` | Scores the September and current versions on the same tides |
| `uv run python src/plot_haldia_validation.py` | Draws the validation graphs again |
| `uv run pytest` | Runs the software tests |

Scores can differ in the last digit between PyTorch versions, or between a CPU and a graphics card. They are cached
separately for each.

Run `weather-build` again whenever the current model changes. A correction built for another model is refused.

`src/fetch_weather_inputs.py` downloads the weather inputs again. ERA5 needs a free Copernicus key. The NOAA data needs none.

The experiments on rejected inputs, and the checks behind the 2023 finding, were run with temporary scripts that are not in
the repository. Their results are recorded in this report and in `bmad-output/decision-log.md`.

These commands use the CPU build of PyTorch, which is the default. The main [README](../../README.md) explains how to install
the optional build for training on an NVIDIA card.

## Files

| File | Contents |
|---|---|
| `src/tide/weather.py` | The weather correction: training, testing and live use |
| `models/haldia/current` | The name of the model in use |
| `models/haldia/weather.json` | The fitted weather correction, its 90% ranges and its scores |
| `output/backtest/haldia/weather/` | The comparison of versions used in this report |
| `output/backtest/haldia/forward/recalibration/report.md` | The full test report for the current model |
| `docs/haldia-december-2026/figures/` | The validation graphs |
| `data/weather/` | The weather inputs |

## Data sources

| Data | Source | Used for |
|---|---|---|
| Haldia gauge readings, 2000–2024 | Project data | Training and testing |
| ERA5 hourly wind and pressure | Copernicus Climate Change Service | Training on local weather |
| GEFS forecasts | NOAA, through dynamical.org (CC BY 4.0) | Testing and live local weather |
| GEFS analysis | NOAA, through dynamical.org (CC BY 4.0) | Equatorial winds |
| GloFAS river flow | Copernicus Emergency Management Service | Tested, not used |
| Climate indices | NOAA Physical Sciences Laboratory | Tested, not used |
| Visakhapatnam gauge | University of Hawaii Sea Level Center | Tested, not used |
| Official tide tables | Survey of India | Comparison only, never training |

`data/weather/` contains modified Copernicus Climate Change Service information.
