"""Independent validation against the Survey of India 2026 prediction tables.

These are predicted high/low events, not observed gauge readings. They are kept out of
training and gauge QC, and are used only to compare an already-fitted forecast.
"""
from __future__ import annotations

import json

import pandas as pd

from tide.events import match_events
from tide.ports import DATA_DIR, IST, OUTPUT_DIR

REFERENCE_PATH = DATA_DIR / "reference_tides_2026.csv"
OUT_DIR = OUTPUT_DIR / "reference_validation"


def validate(port_slug: str, fitted, version: str | None = None) -> dict:
    """Compare a fitted model to the 2026 PDF events and write month and pooled scores."""
    reference = pd.read_csv(REFERENCE_PATH, parse_dates=["datetime_ist"])
    reference = reference[reference["port"].str.lower().str.replace(" ", "_") == port_slug].copy()
    if reference.empty:
        raise ValueError(f"no 2026 reference events found for {port_slug} in {REFERENCE_PATH}")
    reference["time_utc"] = pd.DatetimeIndex(reference["datetime_ist"]).tz_localize(IST).tz_convert("UTC")

    detail: list[pd.DataFrame] = []
    monthly: list[dict] = []
    forecasts = []
    for month, observed in reference.groupby(reference["datetime_ist"].dt.to_period("M"), sort=True):
        start = pd.Timestamp(month.start_time).tz_localize(IST).tz_convert("UTC")
        end = pd.Timestamp((month + 1).start_time).tz_localize(IST).tz_convert("UTC")
        expected = observed[["state", "time_utc", "height_m"]].reset_index(drop=True)
        predicted = fitted.events(start, end)
        forecasts.append(predicted)
        matches = match_events(expected, predicted)
        matched = matches[matches["predicted_index"].notna()]
        tag = str(month)
        matches.insert(0, "month", tag)
        detail.append(matches)
        monthly.append(_scores(tag, expected, predicted, matches, matched))

    all_detail = pd.concat(detail, ignore_index=True)
    all_matched = all_detail[all_detail["predicted_index"].notna()]
    pooled = _scores("all", reference[["state", "time_utc", "height_m"]],
                     pd.concat(forecasts, ignore_index=True), all_detail, all_matched)
    result = {"port": port_slug, "source": "Survey of India 2026 monthly prediction PDFs",
              "version": version, "training_data_used": False, "months": monthly, "pooled": pooled}
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    all_detail.to_csv(OUT_DIR / f"{port_slug}_2026_matches.csv", index=False)
    (OUT_DIR / f"{port_slug}_2026_summary.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def _scores(month: str, expected: pd.DataFrame, predicted: pd.DataFrame,
            matches: pd.DataFrame, matched: pd.DataFrame) -> dict:
    return {
        "month": month,
        "reference_events": int(len(expected)),
        "forecast_events": int(len(predicted)),
        "matched_events": int(len(matched)),
        "unmatched_reference_events": int(len(expected) - len(matched)),
        "extra_forecast_events": int(max(0, len(predicted) - len(matched))),
        "joint_hit_pct": round(float(matches["hit"].mean() * 100), 2) if len(matches) else None,
        "time_mae_minutes": round(float(matched["time_error_minutes"].abs().mean()), 2) if len(matched) else None,
        "height_mae_m": round(float(matched["height_error_m"].abs().mean()), 4) if len(matched) else None,
        "time_bias_minutes": round(float(matched["time_error_minutes"].mean()), 2) if len(matched) else None,
        "height_bias_m": round(float(matched["height_error_m"].mean()), 4) if len(matched) else None,
    }
