# Tide backend: project notes

Forecasts of high and low tides and hourly water levels for Haldia and Diamond Harbour. The code is in `src/tide/` and runs
as `uv run tide <command>`. Commands are listed in `README.md`; other scripts directly under `src/` are mostly from the
older LSM/LSTM pipeline.

## Status (29 December 2026)

- **Haldia:** the model in `models/haldia/current` is live. `--weather` adds an optional correction for 28 days.
- **Diamond Harbour:** no current model and no weather correction.
- **Haldia gauge readings:** 2000 to December 2024. Nothing later, so accuracy in 2025-26 has not been measured.

Results on 5,533 tides, January 2021 to December 2024, 1 to 7 days ahead. A hit is within 30 minutes and 30 cm.

| | September 2026 | Current model | Current model with `--weather` |
|---|---:|---:|---:|
| Hit rate | 88.0% | 90.2% | 96.3% |
| Average height error | 14.3 cm | 13.7 cm | 9.9 cm |
| Average time error | 9.5 min | 8.8 min | 8.5 min |

On days 8-28, `--weather` raises the hit rate from 90.5% to 92.4-93.4% (7,052 tides, 2020-2024).

## Done in December 2026

1. Walk-forward training, sea-level trend and recalibrated ranges; new current Haldia model.
2. Weather correction from local wind and pressure, then equatorial winds, then tide times (days 1-7).
3. Equatorial winds alone for days 8-28, heights only.
4. Fixes to the replay cutoff, device-specific backtest caches and CUDA setup.
5. Security updates: PyTorch 2.14.1 and Pillow 13.0.0. No critical alerts were open on 29 December.
6. Report in `docs/haldia-december-2026/`. Decisions and rejected ideas are in `bmad-output/decision-log.md`.
   `src/plot_haldia_validation.py` draws its graphs.

Tested and rejected: river flow, rainfall, the Visakhapatnam gauge, climate indices.

## Next

1. Get Haldia readings for 2025-26 from Survey of India or the port, every 5 to 15 minutes if possible. Ask about the datum
   and any gauge moves. This is the only independent test of the gains above.
2. Update pypdf (11 high alerts on 29 December) and filelock. LightGBM has one high alert with no fix yet.
3. Test recent local weather for days 8-28 with NOAA data. It added about 0.5 points with ERA5.
4. Try the weather correction at Diamond Harbour.
5. Save each live forecast so it can be scored when readings arrive.

## Rules for model work

- Choose settings on test years up to 2019. Report final scores on 2020-2024.
- A new input must help in both periods, or it stays out.
- Never use data from after the issue time. Coefficients come only from years before the year of issue.
- Survey of India tables are for comparison only, never training.
- After changing the current model, run `uv run tide weather-build --port haldia`. A correction built for another model is refused.
- Edits to the learners, backtest or stack code, a new PyTorch version or another device refit the cached backtests, which
  takes several minutes.

## Working on the project

- Setup: `uv sync --extra weather`. For an NVIDIA card: `uv sync --no-group cpu --group cuda --extra weather`, then use
  `uv run --no-sync` so that the CUDA build is kept.
- Tests: `uv run pytest` (152 tests, under a minute once caches exist).
- Use a branch and a pull request for code changes. Merge only when asked.
- This repository is public. Keep API keys out of it: the Copernicus key belongs in `~/.cdsapirc`.
- No AI attribution in commits, pull requests or reports. The one exception is the "Use of AI" section in
  `docs/haldia-december-2026/08-references-and-ai-use.md`, which must stay.
