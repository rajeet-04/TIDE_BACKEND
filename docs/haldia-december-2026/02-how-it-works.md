# How the forecast works

The forecast is built in three layers. The first two make the standard forecast. The third is optional.

```text
1. Harmonic tide model        sun and moon, seasons, sea-level trend      any date
2. Learned corrections        repeating errors of layer 1                 any date
3. Weather correction         wind, air pressure and equatorial winds     next 28 days, with --weather
```

## Layer 1: harmonic tide model

Tides follow the sun and moon, so they can be written as a sum of regular waves. The model fits the size and timing of
each wave to the Haldia gauge readings. It includes shallow-water waves, which matter in the Hooghly, the seasonal cycle
and a gradual trend in average level.

## Layer 2: learned corrections

The harmonic model makes some errors that repeat, for example at certain phases of the moon. Two small models learn them:
one for the hourly water level and one for the time and height of each tide. The hourly and height corrections average a
neural network and a simpler regression. The timing correction uses the regression alone.

The training copies real use. For each past year, the tide model is fitted to earlier years only, and the corrections
learn from the errors it then makes.

## Layer 3: weather correction

Two weather effects move the water level at Haldia:

- **Local wind and air pressure, over hours to days.** Onshore wind piles water up at the head of the Bay of Bengal, and
  low air pressure lets the sea rise.
- **Winds along the equator, over weeks to months.** These winds raise or lower the sea surface, and the change travels
  as slow waves along the equator and around the edge of the bay. This is an established process in the Indian Ocean.
  Our tests show that the winds help predict the level at Haldia. They do not trace the waves themselves.

### Inputs

| Group | Places | Measures | Averaged over |
|---|---|---|---|
| Local | River mouth (21.5°N 88.25°E), bay (20°N 88.5°E), Odisha coast (19.5°N 87°E) | Wind stress east and north, air pressure | 6, 24, 72 and 240 hours |
| Equatorial | 0°N at 70°E, 80°E and 90°E, and the Andaman Sea (15°N 94°E) | Wind stress east and north | 10, 30 and 90 days |

That gives 60 inputs. Each one is compared with its normal value for the time of year, so the correction responds only to
unusual weather.

### Why a week-old wind is enough

The equatorial averages stop at least 7 days before the hour being corrected. The effect is slow, so older winds still
carry the signal. Even for the seventh day ahead, the winds needed have already happened and no wind forecast is used.
Local weather does need a forecast, which comes from NOAA.

### Days 8 to 28

Local weather can't be forecast well this far ahead, so these days use the equatorial winds alone. There is one model for
each week, using winds that end at least 14, 21 and 28 days before the hour being corrected. All of those winds have been
measured by the issue date. Only heights are corrected: shifting tide times gave no reliable gain after the first week.

### Training

A ridge regression links the 60 inputs to the errors of the one-year-ahead tide forecasts from 2008 to 2024. Ridge
regression is a linear method that limits the influence of any single input. It scored better than boosted trees
(XGBoost) on the local weather inputs, and it is easy to inspect.

### Tide times

Tides travel faster in deeper water. When weather raises the level by 10 cm, high tide comes about 2 minutes earlier and low
tide about 3 minutes earlier. When the level is lowered, they come later. The size of the shift also depends on the tide's
range. A second small regression learns this from past timing errors, separately for high and low tides. It uses the height
correction described above, so it needs no extra data. Shifts are limited to 30 minutes, and most are about 2 minutes.

### Making a live forecast

1. Make the standard forecast.
2. Read the latest NOAA GEFS run, using the average of its 31 members, and four earlier runs for the past 10 days.
3. Remove the known average difference between GEFS and the ERA5 data used in training.
4. Read the past equatorial winds from NOAA's GEFS analysis.
5. Calculate the height correction for each hour: days 1 to 7 from all inputs, days 8 to 28 from equatorial winds alone.
6. Add it to the hourly levels and to each high and low tide.
7. Shift the tide times of the first 7 days to match, and apply the matching 90% ranges.

If any input is missing or out of date, the standard forecast is returned with the flag `no_weather_correction`. A tide
forecast is never blocked by missing weather.
