# Limits and next steps

## Limits

- **The final years were used more than once.** Several ideas were scored on 2020–2024, and the 2023 result prompted the
  search that led to equatorial winds. The choice was made on 2013–2019, but the reported gain could still be somewhat
  optimistic. Only new readings can settle this.
- **No readings after December 2024.** The accuracy of forecasts for 2026 has not been measured at Haldia. For April to
  June 2026, the current model agrees with 90.3% of the official predicted tides. That compares two forecasts, so it does
  not show which is right.
- **Less help after 7 days.** Days 8 to 28 gain 2 to 3 points of hit rate, against 6 in the first week. Later dates use the
  standard forecast.
- **A step between day 7 and day 8.** The two corrections differ by 5.6 cm on average where they meet, and by more than
  15 cm one time in twenty.
- **Timing gained little.** The average time error is still 8.5 minutes. Most of it changes from one tide to the next, so
  weather and season explain only a small part.
- **Hourly levels are not shifted in time.** Only the listed high and low tides are, so the hourly curve can peak a few
  minutes away from the listed time.
- **Haldia only.** Diamond Harbour has no weather correction yet.
- **Not tested on cyclones separately.** The averages do not show how well it handles a storm surge. It must not be used
  for storm warnings.
- **High-tide ranges are slightly narrow.** They held 88.7% of outcomes, against a target of 90%.
- **Live forecasts depend on an outside service.** If NOAA data is unavailable, the standard forecast is used and flagged.

## Next steps

1. **Ask Survey of India for Haldia readings from 2025–26.** This is the most important step. It would test everything
   here on data that played no part in the work.
2. **Add recent local weather to days 8 to 28.** Wind and pressure over the past 1 to 3 months added about half a point in a
   trial with ERA5 data. It still has to be tested with the NOAA data used live.
3. **Try the same correction at Diamond Harbour.**
4. **Get live readings, every 5 to 15 minutes if possible.** One tide's timing error says a lot about the same tide the next
   day, but little a week later. Hourly readings also blur the exact time of each peak.
5. **Save each live forecast,** so it can be scored when new readings arrive.
