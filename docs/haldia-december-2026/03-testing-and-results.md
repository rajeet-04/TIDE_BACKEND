# Testing and results

## Rules

- **Only the past is used.** A forecast for a given year uses a tide model fitted to earlier years. The weather correction
  learns only from years before the one in which each forecast was issued. For the 87 forecasts that cross a New Year, the
  tide model has seen up to a week of readings from after the issue date. This applies to every version compared.
- **Separate tuning and final years.** Settings were chosen on years up to 2019. The scores reported here are for
  2020–2024. [Limits](05-limits-and-next-steps.md) explains why these years are no longer fully independent.
- **Same tides for every version.** All versions in a table are scored on the same high and low tides.
- **Real weather forecasts.** The weather correction was replayed on 518 archived NOAA forecasts, issued every third day
  from October 2020 to December 2024. The first four months were used only to measure the difference between GEFS and
  ERA5, so scoring starts in late January 2021.

The test covers 5,533 tides. Most are predicted more than once, at different days ahead, which gives 12,879 scored
forecasts. The tide models themselves are forecasting up to a year ahead throughout.

### Why the test years are 2021–2024

All the gauge readings, from 2000 to 2024, are used. The test years are the ones being predicted, and each is predicted by a model
trained on the years before it. The test starts in 2021 because it needs archived NOAA forecasts, which begin in October 2020. The
model in use now is trained on every year.

[Validation graphs](07-validation-graphs.md) shows the same results as pictures.

## Accuracy by tide

| Average error | September forecast | September saved model | Current model | Current with weather |
|---|---:|---:|---:|---:|
| High tide height | 14.0 cm | 14.1 cm | 13.7 cm | **9.7 cm** |
| Low tide height | 14.7 cm | 15.3 cm | 13.7 cm | **10.1 cm** |
| High tide time | 8.6 min | **8.1 min** | 8.3 min | 8.2 min |
| Low tide time | 10.4 min | 9.2 min | 9.2 min | **8.8 min** |
| High tide hit rate | 89.2% | 91.4% | 90.5% | **96.6%** |
| Low tide hit rate | 86.9% | 87.0% | 89.9% | **95.9%** |

## Hit rate by year

| Year | September forecast | September saved model | Current model | Current with weather |
|---|---:|---:|---:|---:|
| 2021 | 88.9% | 82.3% | 89.4% | **95.3%** |
| 2022 | 94.6% | 89.3% | 94.9% | **97.0%** |
| 2023 | 81.1% | 94.6% | 84.3% | **95.6%** |
| 2024 | 87.7% | 90.0% | 92.1% | **97.1%** |

The corrected forecast is the best in every year, and it varies least from year to year.

## Accuracy by days ahead

| Days ahead | Hit rate, current | Hit rate, with weather | Height error, current | Height error, with weather |
|---:|---:|---:|---:|---:|
| 1 | 90.9% | 96.8% | 13.7 cm | 9.5 cm |
| 2 | 89.5% | 96.6% | 13.5 cm | 9.5 cm |
| 3 | 89.8% | 96.3% | 14.0 cm | 9.9 cm |
| 4 | 90.9% | 96.3% | 13.7 cm | 9.9 cm |
| 5 | 89.5% | 96.0% | 13.5 cm | 9.9 cm |
| 6 | 89.7% | 95.9% | 14.0 cm | 10.4 cm |
| 7 | 90.9% | 96.0% | 13.7 cm | 10.3 cm |

## Days 8 to 28

These days use equatorial winds alone. No weather forecast is involved, so every day can serve as an issue date. The test
covers 7,052 tides from 2020–2024, a year more than the tables above.

| Week | Hit rate, current | Hit rate, with winds | Gain, with likely range | Height error, current | Height error, with winds |
|---|---:|---:|---:|---:|---:|
| 2 (days 8–14) | 90.5% | 93.4% | 1.1 to 6.1 points | 13.5 cm | 11.7 cm |
| 3 (days 15–21) | 90.5% | 92.9% | 0.7 to 5.5 points | 13.5 cm | 12.2 cm |
| 4 (days 22–28) | 90.5% | 92.4% | 0.4 to 4.6 points | 13.5 cm | 12.5 cm |

These likely ranges resample whole quarters, because errors this slow last for weeks.

- The tuning years, 2013–2019, also gained: 1.9, 1.5 and 1.0 points.
- 2023 gained most. Without it, the gains are 1.8, 1.3 and 0.9 points.
- The average height error got worse in 2017 and 2022, by about half a centimetre in week 3.
- Winds from a year earlier gave no reliable gain, so it is the recent winds that matter.
- The 90% ranges held 89.7% of high tide heights, 91.6% of low tide heights and 88.8% of hourly levels. In 2023 they
  held only 85.5%, 90.8% and 85.3%.

## How certain is the gain?

| Current model with weather, compared with | Gain in hit rate | Likely range |
|---|---:|---:|
| September forecast | +8.2 points | 5.3 to 11.5 |
| September saved model | +7.1 points | 4.6 to 9.7 |
| Current model | +6.1 points | 4.0 to 8.5 |

## What correcting tide times adds

| | Without | With | Likely range of change |
|---|---:|---:|---:|
| Average time error | 8.8 min | 8.5 min | 0.1 to 0.5 min better |
| Hit rate | 96.1% | 96.3% | 0.0 to 0.4 points better |

The gain is small. Time error also fell in the tuning years, from 7.9 to 7.6 minutes, so the effect is real, but the rise in
hit rate could be chance. Low tides gain most. For high tides the hit rate is 0.1 points lower.

## 90% ranges

Each year was checked with ranges built from earlier years only, for 2022–2024.

| Output | 2022 | 2023 | 2024 | All |
|---|---:|---:|---:|---:|
| High tide height | 86.1% | 88.0% | 92.1% | 88.7% |
| Low tide height | 93.7% | 94.5% | 90.1% | 92.8% |
| Hourly level | 89.7% | 89.5% | 91.9% | 90.4% |
| High tide time | 95.5% | 95.0% | 94.1% | 94.9% |
| Low tide time | 91.0% | 92.8% | 94.2% | 92.7% |

The target is 90%. High-tide height ranges were slightly too narrow in 2022 and 2023, and the time ranges
are wider than needed. With local weather alone they had held
only 83.2% in 2023.

## The standard forecast, up to three years ahead

Without weather, over all of 2020–2024 and one to three years ahead, the current model scored 90.7% against 87.3% for the
September forecast. The gain was 3.4 points, with a likely range of 2.3 to 4.6. In 2024 it scored 91.9%, against 79.3%
for the official Survey of India tables.

## Software checks

The full test suite passes (152 tests). It includes checks that the correction never uses later weather or readings, stops
after 28 days, and falls back to the standard forecast when data is missing or out of date.
