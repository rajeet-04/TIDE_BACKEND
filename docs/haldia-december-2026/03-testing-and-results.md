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

## Accuracy by tide

| Average error | September forecast | September saved model | Current model | Current with weather |
|---|---:|---:|---:|---:|
| High tide height | 14.0 cm | 14.1 cm | 13.7 cm | **9.7 cm** |
| Low tide height | 14.7 cm | 15.3 cm | 13.7 cm | **10.1 cm** |
| High tide time | 8.6 min | **8.1 min** | 8.3 min | 8.3 min |
| Low tide time | 10.4 min | 9.2 min | 9.2 min | 9.2 min |
| High tide hit rate | 89.2% | 91.4% | 90.5% | **96.7%** |
| Low tide hit rate | 86.9% | 87.0% | 89.9% | **95.4%** |

## Hit rate by year

| Year | September forecast | September saved model | Current model | Current with weather |
|---|---:|---:|---:|---:|
| 2021 | 88.9% | 82.3% | 89.4% | **94.9%** |
| 2022 | 94.6% | 89.3% | 94.9% | **96.9%** |
| 2023 | 81.1% | 94.6% | 84.3% | **95.3%** |
| 2024 | 87.7% | 90.0% | 92.1% | **97.0%** |

The corrected forecast is the best in every year, and it varies least from year to year.

## Accuracy by days ahead

| Days ahead | Hit rate, current | Hit rate, with weather | Height error, current | Height error, with weather |
|---:|---:|---:|---:|---:|
| 1 | 90.9% | 96.6% | 13.7 cm | 9.5 cm |
| 2 | 89.5% | 96.3% | 13.5 cm | 9.5 cm |
| 3 | 89.8% | 96.1% | 14.0 cm | 9.9 cm |
| 4 | 90.9% | 96.1% | 13.7 cm | 9.9 cm |
| 5 | 89.5% | 95.8% | 13.5 cm | 9.9 cm |
| 6 | 89.7% | 95.6% | 14.0 cm | 10.4 cm |
| 7 | 90.9% | 95.8% | 13.7 cm | 10.3 cm |

## How certain is the gain?

| Current model with weather, compared with | Gain in hit rate | Likely range |
|---|---:|---:|
| September forecast | +8.0 points | 5.1 to 11.2 |
| September saved model | +6.9 points | 4.5 to 9.4 |
| Current model | +5.9 points | 3.8 to 8.2 |

## 90% ranges

Each year was checked with ranges built from earlier years only, for 2022–2024.

| Output | 2022 | 2023 | 2024 | All |
|---|---:|---:|---:|---:|
| High tide height | 86.1% | 88.0% | 92.1% | 88.7% |
| Low tide height | 93.7% | 94.5% | 90.1% | 92.8% |
| Hourly level | 89.7% | 89.5% | 91.9% | 90.4% |

The target is 90%. High-tide ranges were slightly too narrow in 2022 and 2023. With local weather alone they had held
only 83.2% in 2023.

## The standard forecast, up to three years ahead

Without weather, over all of 2020–2024 and one to three years ahead, the current model scored 90.7% against 87.3% for the
September forecast. The gain was 3.4 points, with a likely range of 2.3 to 4.6. In 2024 it scored 91.9%, against 79.3%
for the official Survey of India tables.

## Software checks

The full test suite passes (145 tests). It includes checks that the correction never uses later weather, never changes tide
times, stops after 7 days, and falls back to the standard forecast when data is missing or out of date.
