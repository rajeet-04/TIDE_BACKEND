# Tide Backend

## Haldia walk-forward training

Run the gauge-only forecasting pipeline with a required NVIDIA GPU and two workers.

```bash
uv sync --locked --no-group cpu --group cuda
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 TIDE_DEVICE=cuda \
  uv run --no-sync tide train --port haldia --walk-forward --jobs 2
```

1. Clean the first four years together. Freeze each subsequent year's QC decisions
   using a forecast from earlier accepted gauges and filters through that year.
   The per-year audit is for review only.
2. From 2004 onward, build correction targets from the errors of annual harmonic
   forecasts fitted to earlier years. The inputs describe cycles and forecast
   shape. The year and observation identifiers are excluded.
3. Choose the trend and correction weights on 2008–2013 rolling forecasts.
   The GPU trains two-layer neural networks. The harmonic solver and regularized
   regression run on the CPU.
4. Start collecting calibration errors in 2014. At each forecast origin, use only
   errors from completed years to construct the 90% intervals. Evaluate 2020–2024
   gauge events at horizons of one to three years. These are historical backtests.
   Timing additionally uses forecasts from 2009–2013, with model selection replayed
   at each origin. Use the larger timing error quantile from the two target periods.
   For levels and heights the allowance for variation between years comes from
   leaving one year out at a time. For timing, resample complete target years
   within each period and recompute the larger quantile on each draw. Average
   the resulting timing radii including their allowances across the three leads
   for each tide state and season. Check coverage separately at every lead.
5. Save the final model fitted to all accepted gauges. Only passing models become
   current. Compare the saved version with the independent April–June 2026
   predictions after fitting. This comparison measures agreement between forecasts.

Results are in `output/backtest/haldia/forward/`. See `folds.csv` for each forecast,
`selection.csv` for the development scores and `report.md` for the promotion checks.
Use the version printed by training for an explicit preview. An `unapproved` flag
indicates failed promotion checks.

To recalibrate a saved version while preserving its gauge record, point model and
current pointer, set `VERSION` to its directory name and run

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 TIDE_DEVICE=cuda \
  uv run --no-sync tide train --port haldia --recalibrate "$VERSION" --jobs 2
```

The new version has its own intervals. Its report is in
`output/backtest/haldia/forward/recalibration/`. Check `coverage_by_year.csv` and
`interval_scores.csv` alongside the pooled results. The score adds a penalty of
20 times the distance outside the interval to its full width. Lower is better.
Times are in minutes and heights in metres. Published horizons are measured from
the final gauge year, regardless of the version's creation date.

Preview any saved version with

```bash
uv run tide predict --port haldia --version "$VERSION" --start 2026-04-01 --hours 72
```

## Legacy LSM and LSTM experiments

Predicts tides at Diamond Harbour and Haldia (Hooghly Estuary, India) using a
two-stage hybrid model:

1. **Least Squares Method (LSM)** — deterministic harmonic model from
   *Rusdin et al. (2024), "Analysis and Prediction of Tidal Measurement Data
   from Temporary Stations using the Least Squares Method"* (Civil Engineering
   Journal). Captures astronomical tides via 19 constituents.

2. **LSTM residual model** — recurrent neural network trained on
   `(observed − LSM_prediction)` to learn non-astronomical patterns: storm
   surge, monsoon discharge, atmospheric pressure variation.

Source data: hourly tidal heights from Survey of India PDFs (2000-2023 for
Diamond Harbour, 2000-2024 for Haldia).

### Legacy results

Test set is the most recent 10% of the observed series (chronological split,
no leakage). Metrics computed against held-out observations.

| Port            | Method      | Test RMSE | Test R | Δ vs LSM |
|-----------------|-------------|----------:|-------:|---------:|
| Haldia          | LSM only    |  0.268 m  | 0.9795 |        — |
| Haldia          | LSM + LSTM  |  0.073 m  | 0.9985 |   −72.9% |
| Diamond Harbour | LSM only    |  0.359 m  | 0.9679 |        — |
| Diamond Harbour | LSM + LSTM  |  0.117 m  | 0.9966 |   −67.3% |

For reference, the paper reports 0.05-0.06 m RMSE on Palu Bay (Indonesia,
deep open bay). Our LSM+LSTM at 0.07 m on the Hooghly estuary — which has
much larger non-astronomical variability — is in the same range.

19-year predicted tidal datums (m, relative to mean sea level):

| Datum | Diamond Harbour | Haldia |
|-------|-----------------|--------|
| HAT   |           +7.00 |  +6.64 |
| MHWS  |           +6.57 |  +6.30 |
| MHW   |           +5.42 |  +5.26 |
| MSL   |           +3.41 |  +3.29 |
| MLW   |           +1.54 |  +1.47 |
| MLWS  |           +0.61 |  +0.52 |
| LAT   |           +0.14 |  +0.06 |
| RA    |            6.85 |   6.58 |

### Legacy pipeline

```
PDFs                        data/                 output/
─────                       ─────                 ───────
DIAMOND HARBOUR/*.pdf  ──►  diamond_harbour.csv  ──►  harmonic_constants_*.csv
HALDIA/*.pdf           ──►  haldia.csv           ──►  validation_*.csv
                                                      lstm_models/*.pt
                                                      lstm_test_*.csv
                                                      summary.json
                                                      lstm_summary.json
                                                      plots/*.png
```

## How to run

Install dependencies (one time, uses uv):
```
uv sync
```

This installs the CPU build of PyTorch, which is enough for forecasts and for servers
without a GPU. To train on an NVIDIA GPU, install the CUDA 13.0 build instead:
```
uv sync --no-group cpu --group cuda
```

Then use `uv run --no-sync`, as below: a plain `uv run` puts the CPU build back. The active
`tide train` workflow first runs gauge QC, then selects and fits the model. PyTorch
and XGBoost candidates can use CUDA; LightGBM, ExtraTrees and harmonic fits use CPU.

Check GPU access and run the Haldia training workflow:
```
uv run --no-sync python -c "import torch; print(torch.__version__, 'CUDA:', torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU mode')"
uv run --no-sync tide train --port haldia --walk-forward --jobs 2
```

Set `TIDE_DEVICE=cuda` to require a working NVIDIA CUDA runtime, or `TIDE_DEVICE=cpu`
to force CPU execution. With the default `auto` setting, training uses the CPU when
the CPU build is installed or no supported GPU or driver is available. Install a current NVIDIA driver on the host.
After fitting, `tide train` also compares the saved model against the independent
April–June 2026 Survey of India event tables. Those predicted events are benchmark data;
they are not added to gauge training or gauge QC. Results go to `output/reference_validation/`.

Phase 1 — Extract hourly heights from PDFs:
```
uv run python src/extract_pdfs.py
```

Phase 2-5 — Fit LSM (90/10 chronological split), compute datums:
```
uv run python src/train_predict.py
```

Phase 6 — Train LSTM on residuals (uses GPU automatically):
```
uv run python src/residual_lstm.py
```

Plots:
```
uv run python src/plot_results.py    # LSM diagnostic plots
uv run python src/plot_lstm.py       # LSM vs LSM+LSTM comparison
```

Forecast any future window using LSM only (fast, deterministic, far-future capable):
```
uv run python src/forecast.py --port haldia --start 2026-01-01 --days 30 \
    --out output/jan_2026_haldia.csv
```

Combined LSM+LSTM forecast for the next few days, or hindcast over a historical
range:
```
# Hindcast (using observed history as LSTM context — most accurate)
uv run python src/forecast_combined.py --port haldia \
    --start 2024-12-01 --days 7 --mode hindcast --out output/hindcast.csv

# Forecast (autoregressive into the future — useful for ~24-72 hour horizons)
uv run python src/forecast_combined.py --port haldia \
    --start 2025-01-01 --hours 72 --mode forecast --out output/forecast.csv
```

## Method

### LSM (paper eqs. 1-22)

The harmonic model

    h(t) = h_o + Σ H_i cos(ω_i t − g_i)

is rewritten as a linear fit in `A_i = H_i cos(g_i)`, `B_i = H_i sin(g_i)`:

    h(t) = h_o + Σ A_i cos(ω_i t) + Σ B_i sin(ω_i t)

With observations at times `t_m`, this is an over-determined linear system
solved by `numpy.linalg.lstsq`. Amplitudes and phases are recovered as
`H_i = √(A_i² + B_i²)` and `g_i = arctan2(B_i, A_i)`.

We fit 19 constituents:
- Paper's 11: M2, S2, N2, K2, K1, O1, P1, Q1, Mf, Msf, Mm
- Shallow-water: M4, MS4, MN4, M6, S4, 2N2 (estuarine nonlinearity)
- Seasonal: Sa, Ssa (annual / semi-annual cycles)

### LSTM residual model

After LSM is fitted, residuals = `observed − LSM_predicted` are computed for
the entire series. These are fed to a 2-layer LSTM (hidden=96) with a 168-hour
(1 week) lookback window. Per-timestep features:

```
[ residual_t,
  hour_sin, hour_cos,           # hour of day
  day_sin,  day_cos,            # day of year
  month_sin, month_cos ]        # month
```

Training: chronological 80/10/10 train/val/test split, Adam optimizer,
gradient clipping, early stopping on validation MSE. Residuals are
standardized using train-segment statistics.

At inference time, the LSTM is run autoregressively in forecast mode
(its own predicted residuals feed back in), or with real residuals as
context in hindcast mode.

## File layout

```
TIDE BACKEND/
├── TIDAL_DATA/                 # source PDFs (input)
│   ├── DIAMOND HARBOUR/*.pdf
│   └── HALDIA/*.pdf
├── data/                       # extracted hourly CSVs (Phase 1 output)
├── output/                     # models, predictions, plots
│   ├── harmonic_constants_*.csv
│   ├── validation_*.csv
│   ├── lstm_test_*.csv
│   ├── lstm_models/*.pt
│   ├── summary.json
│   ├── lstm_summary.json
│   └── plots/
└── src/
    ├── extract_pdfs.py         # Phase 1: PDF -> CSV
    ├── constituents.py         # tidal constituent definitions
    ├── lsm.py                  # LSM solver
    ├── evaluate.py             # bias / RMSE / R / SR metrics
    ├── datums.py               # HAT / MHWS / MHW / MSL / MLW / MLWS / LAT
    ├── train_predict.py        # LSM pipeline driver (Phase 2-5)
    ├── plot_results.py         # LSM diagnostic plots
    ├── residual_lstm.py        # Phase 6: LSTM training
    ├── plot_lstm.py            # LSM vs LSM+LSTM comparison plots
    ├── forecast.py             # LSM-only CLI (deterministic, far future)
    └── forecast_combined.py    # LSM+LSTM CLI (hindcast or short-term forecast)
```

## Notes & caveats

- Times are in IST (Survey of India publication standard).
- Diamond Harbour 2021-2023 source PDFs are sparse; both LSM and LSTM are
  trained on whatever is available. LSM tolerates gaps natively, LSTM is
  trained over the union of dense intervals.
- LSM-only forecasts are valid for arbitrary future horizons (years, the full
  19-year nodal cycle). LSTM contributions decay quickly when run
  autoregressively beyond ~24-72 hours, since we don't have future weather
  data; for far-future predictions, use `forecast.py` (LSM only).
- For real-time operational use, the LSTM should be re-fed with fresh
  observations and re-evaluated frequently. Data assimilation would be a
  natural next step.
- All harmonic constants and LSTM weights are persisted, so forecasts don't
  need re-training.

## Tide model core (`tide` command)

The new model lives in `src/tide/` and runs with `uv run tide <command> --help`.

| Command | What it does |
| --- | --- |
| `tide qc --port haldia` | Flags suspect gauge readings; writes `data/qc/` and `output/qc/`. |
| `tide audit --port haldia` | Fits each year separately and reports years that depart from their neighbours; writes `output/audit/`. |
| `tide tables-api --port haldia --year 2024` | Stores the official table events for a year (benchmark only). |
| `tide backtest --port haldia --candidate current_pipeline` | Scores one candidate on the rolling yearly folds. |
| `tide select --port haldia` | Chooses model A's settings and model B's corrections on the selection years, then scores the final years with 90% ranges and the full promotion rule; writes `output/backtest/<port>/report.md`. |
| `tide fit --port haldia` | Fits the selected model on all QC-passed readings and saves a new version under `models/`. Add `--promote` to make it current; it re-runs the final backtest and refuses unless the promotion checks pass. |
| `tide train --port haldia` | Runs QC, the audit, both selections and the final report, saves a version, and makes it current only if it passes the promotion rule. |
| `tide predict --port haldia --start 2026-10-01 --hours 48` | Writes `hourly_water_levels.csv`, `predicted_tide_events.csv`, `tide_frequency.csv` and the chart. |
| `tide predict ... --weather` | Optional. Corrects Haldia heights for up to 28 days, and tide times for 7, using the latest NOAA data. |
| `tide weather-build --port haldia` | Scores, calibrates and saves that correction in `models/haldia/weather.json`. |

Times without a zone are read as IST. Heights are above chart datum (Survey of India).
The design is in `docs/superpowers/specs/2026-09-27-tide-model-design.md`.
Forecast files carry 90% ranges (`lower_90_m`, `upper_90_m`; `time_lower_ist` … `height_upper_m`) and flags such as `beyond_publishable_horizon`.

### Optional weather correction

The full report is in [docs/haldia-december-2026](docs/haldia-december-2026/README.md).

Install it with `uv sync --extra weather`, then add `--weather` to `tide predict`. The first run of the day
downloads about 30 MB; later runs use `.cache/weather/`.

- **What it does:** wind and pressure over the northern Bay of Bengal, and the past three months of winds along the
  equator, shift the predicted heights. Tide times move by a few minutes too: raised water brings tides earlier.
  The 90% ranges are recalculated for both.
- **When it applies:** the 28 days from the newest NOAA GEFS run. Days 8-28 use the equatorial winds alone, correct heights
  only, and carry the flag `equatorial_winds_only`. Other times keep the standard forecast and carry
  the flag `no_weather_correction`, as does the whole forecast if the weather can't be read.
- **How it was tested:** on 518 archived GEFS runs (2020-10 to 2024-12), with coefficients from earlier years only,
  96% of tides were within ±30 min and ±0.30 m, against 90% without it. 2020-2024 had been used in earlier
  experiments, so new gauge readings are still needed to confirm this. On days 8-28 the share was 92-93%, against 90%.
- **After changing the current model**, run `tide weather-build` again. A correction built for another model is refused.

River flow (GloFAS) and rainfall were tested too and added nothing, so they are not used.
`src/fetch_weather_inputs.py` rebuilds `data/weather/`.

`data/weather/` contains modified Copernicus Climate Change Service information (ERA5) and NOAA GEFS data
processed by dynamical.org (CC BY 4.0).
