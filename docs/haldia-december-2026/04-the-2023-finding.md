# What 2023 taught us

## The question

The September saved model did better in 2023 than the current model: 94.6% of tides against 84.3%. In 2021 and 2022 it did
much worse. Finding out why led to the largest single improvement in this work.

## What happened

**The water was unusually low in 2023.** The average level at the gauge was about 324 cm, compared with 332 to 342 cm in
the other years from 2020 to 2024. The current model predicted hourly levels 13 cm too high on average, and tides up to
26 cm too high in November.

**The September model did not foresee this.** It predicts lower water every year, by about 4 to 8 cm. That was a
disadvantage in 2021 and 2022, and an advantage in 2023.

Two checks confirm it:

| Current model lowered by | 2021 | 2022 | 2023 | All five years |
|---:|---:|---:|---:|---:|
| 0 cm | 89.2% | 94.9% | 84.1% | **90.5%** |
| 4 cm | 84.0% | 92.8% | 89.6% | 89.3% |
| 8 cm | 77.7% | 89.6% | 93.8% | 87.3% |

- Lowering the current model by 8 cm gives nearly the same 2023 score, but makes the other years worse.
- With each model's average yearly error removed, the two score almost the same in 2023: 95.2% and 95.0%.

Copying the September model would therefore have fixed 2023 by chance and harmed other years.

## The useful clue

The other low years in the record were 2015 and 2019. In all three, conditions in the tropical Indian and Pacific Oceans
were unusual: the Indian Ocean Dipole was positive, and 2015 and 2023 were also El Niño years. These conditions change the
winds along the equator, which change sea level in the Bay of Bengal over the following weeks.

This suggested testing signals that are known before the forecast is made. Hit rates below assume the local weather is
known exactly.

| Added to local weather | 2013–2019 (tuning) | 2020–2024 (final) | 2023 only |
|---|---:|---:|---:|
| Nothing | 95.96% | 94.68% | 90.9% |
| 30–90 days of local weather | 96.22% | 95.11% | 92.2% |
| Climate indices, one month old | 96.20% | 96.23% | 96.5% |
| **Equatorial winds, a week old** | **96.98%** | **96.45%** | **95.7%** |

Equatorial winds were chosen because they gave the clearest gain in the tuning years. The climate indices also did well in
2020–2024, but their gain in the tuning years could be chance, and the dipole index is published months late.

## The result

With real archived forecasts, adding these winds raised the 2023 hit rate from 84.3% to 95.3%, above the September model's
94.6%. Correcting tide times later brought it to 95.6%. The
other years improved too.
