# Validation graphs

These graphs compare the forecasts with real readings from the Haldia gauge. Every forecast shown was made by a model that
had learned only from earlier years, using archived NOAA forecasts, as it would have been in real use.

`uv run python src/plot_haldia_validation.py` draws them again.

## Observed and predicted water level

![Six graphs of observed and predicted hourly water level at Haldia](figures/levels.png)

The days were chosen by a fixed rule, not by how good they look: one forecast for each season of 2024, then the forecast with
the median error and the one with the largest error out of 476.

The largest error came during Cyclone Dana in October 2024. The forecast was up to 1.2 m too low. This is why the model must not
be used for storm surge warnings.

## Predicted against observed tide heights

![Scatter graphs of predicted against observed heights for high and low tides](figures/heights.png)

Points on the black line are perfect forecasts. The correlation is 0.98 for high tides and 0.97 for low tides. On average the
forecasts are 2.0 cm too high for high tides and 0.9 cm too high for low tides. The very highest tides tend to be predicted
too low.

## Size of the errors

![Histograms of height error and time error, with and without the weather correction](figures/errors.png)

The weather correction narrows the spread of height errors: 97.8% are within 30 cm, against 91.7% without it. The time errors
change little: 98.3% are within 30 minutes, against 98.1%.

## Hit rate by year and by days ahead

![Hit rate by year for three versions, and by days ahead with and without weather](figures/accuracy.png)

The numbers behind this graph are in the tables of [Testing and results](03-testing-and-results.md).

## Phase shift

![Shift of the whole tide curve by year, and shift of each tide against the weather correction](figures/phase.png)

A phase shift means that the observed tide comes earlier or later than predicted. It was checked in three ways.

**Phase of each tidal constituent.** The harmonic model fits a phase for each one. These are the five largest:

| Constituent | Amplitude | Greenwich phase |
|---|---:|---:|
| M2 | 1.64 m | 148.4° |
| S2 | 0.72 m | 189.1° |
| N2 | 0.31 m | 141.1° |
| K2 | 0.21 m | 186.9° |
| M4 | 0.18 m | 216.0° |

**Shift of the whole curve.** There is almost no constant shift. Over 2020–2024 the observed curve was 0.5 minutes later than
predicted. In single years since 2015 it was between 2.3 minutes earlier and 3.1 minutes later. Individual tides still vary
more: the average time error is 8.5 minutes.

**Shift caused by weather.** Raised water brings tides earlier. In these forecasts, a correction of +10 cm went with a high tide
1.8 minutes earlier and a low tide 3.3 minutes earlier. The forecast corrects for this on days 1 to 7.
