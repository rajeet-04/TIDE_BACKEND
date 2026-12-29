# Haldia tide forecast: improvements, September to December 2026

This report explains what changed in the Haldia tide forecast since the version pushed on 29 September 2026,
how each change was made and tested, and what the results do and don't show.

## Summary

- **More forecasts are close enough.** With the new weather correction, 96.1% of high and low tides were predicted
  within 30 minutes and 30 cm. The September forecast managed 88.0% on the same tides.
- **Heights improved most.** The average height error fell from 14.3 cm to 9.9 cm, about 31% less.
- **Timing improved a little.** The average time error fell from 9.5 to 8.8 minutes. The weather correction does not
  change tide times.
- **The best figures apply to the next 7 days only.** Beyond that, the standard forecast is used. It scores about 90%.
- **New gauge readings are still needed.** The Haldia readings end in December 2024, and 2020–2024 was used in several
  experiments. Readings from 2025–26 would give an independent check.

| Same 5,533 tides, January 2021 to December 2024 | September forecast | Current model | Current model with weather |
|---|---:|---:|---:|
| Tides within 30 minutes and 30 cm | 88.0% | 90.2% | **96.1%** |
| High tide: average height error | 14.0 cm | 13.7 cm | **9.7 cm** |
| Low tide: average height error | 14.7 cm | 13.7 cm | **10.1 cm** |
| High tide: average time error | 8.6 min | 8.3 min | 8.3 min |
| Low tide: average time error | 10.4 min | 9.2 min | 9.2 min |

## Contents

1. [What changed](01-what-changed.md): each change since September, and what it added
2. [How the forecast works](02-how-it-works.md): the tide model and the weather correction, step by step
3. [Testing and results](03-testing-and-results.md): the test method and full results
4. [What 2023 taught us](04-the-2023-finding.md): why one year went wrong, and how that led to the largest gain
5. [Limits and next steps](05-limits-and-next-steps.md): what is not proven, and what to do next
6. [Running and reproducing](06-running-and-reproducing.md): commands, files and data sources

## Terms used

| Term | Meaning |
|---|---|
| Hit | A high or low tide predicted within 30 minutes **and** 30 cm of the gauge reading |
| Hit rate | The share of tides that were hits |
| Average error | The mean size of the error, ignoring its direction |
| 90% range | A range around each forecast meant to contain the real value 90% of the time |
| Points | Percentage points: a rise from 88% to 90% is 2 points |
| Likely range | The 95% interval of a gain, found by resampling whole months |
