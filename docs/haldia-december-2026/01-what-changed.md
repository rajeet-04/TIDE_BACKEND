# What changed

## Starting point: 29 September 2026

The September push contained two versions for Haldia:

- **The September forecast**, the older pipeline that was in use. It combines a harmonic tide model (UTide) with a
  learned adjustment to each high and low tide. The code calls it `current_pipeline`.
- **A newer saved model** (`20260929T180034Z-…`), which had not passed its checks and was never switched on.

## Changes since then

| Change | What it does | Commit |
|---|---|---|
| New training method | Each correction learns only from forecasts made with earlier years, as in real use | `67f396d2` |
| Sea-level trend | The tide model now includes a gradual change in average water level | `67f396d2` |
| Recalibrated 90% ranges | Ranges allow for differences between years | `67f396d2` |
| Graphics card support | Neural networks can train on an NVIDIA card. This is optional: the CPU build of PyTorch is the default | `67f396d2` |
| New current model | `20261228T143822Z-forward-…` passed all six promotion checks | `67f396d2` |
| Local weather correction | Adjusts heights for wind and air pressure over the northern Bay of Bengal, up to 7 days ahead | `07285c1a` |
| Equatorial winds | Adds past winds along the equator to that correction, which captures slow changes in sea level | `5aa5a0ca` |
| Tide times | Moves tide times by a few minutes when the weather raises or lowers the water | `f9db4ddd` |
| Days 8 to 28 | Corrects heights for three more weeks, using equatorial winds alone | Added after `a4a1dc0a` |

The weather correction is optional. Forecasts change only when `--weather` is added to the command.

## What each step added

All rows are scored on the same 5,533 tides.

| Version | Hit rate | Average height error | Average time error |
|---|---:|---:|---:|
| September forecast | 88.0% | 14.3 cm | 9.5 min |
| September saved model, never switched on | 89.2% | 14.7 cm | 8.7 min |
| Current model | 90.2% | 13.7 cm | 8.8 min |
| Current model with local weather | 93.5% | 12.2 cm | 8.8 min |
| Current model with local weather and equatorial winds | 96.1% | 9.9 cm | 8.8 min |
| **The same, with tide times also corrected** | **96.3%** | **9.9 cm** | **8.5 min** |

The September saved model has very slightly better timing than the current model without weather (8.7 against 8.8 minutes). Its low-tide
heights are worse.

## Tested and left out

A new input had to help in the tuning years (2013–2019) **and** in the final years (2020–2024).

| Input | Result | Decision |
|---|---|---|
| River flow (GloFAS, three points) | −0.04 points in tuning, +0.10 in the final years, both within chance | Left out |
| Rainfall | No gain when added to weather and river flow | Left out |
| Visakhapatnam tide gauge | +0.9 points with day-old readings, none at 14 days; long gaps and level jumps | Left out |
| 30–90 days of local weather | +0.25 and +0.43 points, both within chance | Left out |
| El Niño and Indian Ocean Dipole indices | +0.23 points in tuning, within chance; +1.55 in the final years | Left out |
| **Equatorial winds** | **+1.01 points in tuning, +1.77 in the final years** | **Used** |

These gains are measured against the local weather correction, except for the gauge, which is measured against the
current model. They assume the local weather is known exactly.
