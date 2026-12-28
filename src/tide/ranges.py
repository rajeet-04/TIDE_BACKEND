"""90% forecast error ranges (spec 4.7) and their coverage (spec 1.2 criterion 4).

Ranges come from a candidate's own backtest errors, per output, horizon (1-3) and season:
- in the standard backtest, calibrated on the selection folds and checked on the final folds;
- in walk-forward mode, estimated from earlier target years with a year-block allowance;
- in production, recalibrated on all folds.
A range bounds "observed minus predicted": the outcome lies in [prediction + lower, prediction + upper].
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from tide.ports import SEASONS, season_of

ALPHA = 0.10
HORIZONS = (1, 2, 3)
OUTPUTS = ("level", "high_time", "high_height", "low_time", "low_height")
MIN_CELL = 100
BOOTSTRAP_DRAWS = 2000

def differences(events: pd.DataFrame, hours: pd.DataFrame) -> pd.DataFrame:
    """Observed minus predicted for every outcome in backtest rows, as output, horizon, season,
    difference (minutes for times, metres for heights and levels). Missed events are NaN."""
    frames = []
    observed = events[events["kind"] == "observed"]
    for state, prefix in (("High", "high"), ("Low", "low")):
        part = observed[observed["state"] == state]
        # The serving path knows only the forecast date at a season boundary.
        # Unmatched events retain their gauge season and count as misses.
        when = part.get("predicted_time_utc", part["time_utc"]).fillna(part["time_utc"])
        tags = {"horizon": part["horizon"].to_numpy(dtype=int), "season": season_of(when)}
        if "origin" in part:
            tags["origin"] = part["origin"].to_numpy()
        frames.append(pd.DataFrame({"output": f"{prefix}_time", **tags,
                                    "difference": -part["time_error_minutes"].to_numpy(dtype=float)}))
        frames.append(pd.DataFrame({"output": f"{prefix}_height", **tags,
                                    "difference": -part["height_error_m"].to_numpy(dtype=float)}))
    if len(hours):
        frames.append(pd.DataFrame({"output": "level", "horizon": hours["horizon"].to_numpy(dtype=int),
                                    "season": season_of(hours["time_utc"]),
                                    "difference": (hours["observed_m"] - hours["predicted_m"]).to_numpy(dtype=float)}))
        if "origin" in hours:
            frames[-1]["origin"] = hours["origin"].to_numpy()
    return pd.concat(frames, ignore_index=True)

def _radius(scores, alpha):
    k = min(len(scores), int(np.ceil((len(scores) + 1) * (1 - alpha))))
    return np.partition(scores, k - 1)[k - 1]


def _year_quantiles(scores, years, alpha, rng):
    """Bootstrap a timing quantile by resampling whole years with replacement.

    Weight each sorted error by the number of times its year was drawn.
    Recompute the conformal rank for each draw because years differ in size.
    """
    order = np.argsort(scores)
    blocks, index, sizes = np.unique(years[order], return_inverse=True, return_counts=True)
    n = len(blocks)
    weights = rng.multinomial(n, np.full(n, 1 / n), size=BOOTSTRAP_DRAWS)
    total = weights @ sizes
    rank = np.minimum(total, np.ceil((total + 1) * (1 - alpha))).astype(int)

    # Binary search the weighted order statistics without materializing
    # thousands of resampled time series.
    cumulative = (index[:, None] == np.arange(n)).cumsum(axis=0)
    lo, hi = np.zeros_like(rank), np.full_like(rank, len(scores) - 1)
    while (lo < hi).any():
        mid = (lo + hi) // 2
        reached = (weights * cumulative[mid]).sum(axis=1) >= rank
        hi = np.where(reached, mid, hi)
        lo = np.where(reached, lo, mid + 1)
    return scores[order[lo]]


def _block_radius(errors: np.ndarray, years: np.ndarray, alpha: float, split_year=None) -> tuple[float, float]:
    """Absolute-error conformal rank and a year-block standard error.

    Rows within a year share weather and model errors. Drop a whole target year,
    including all its horizons in pooled cells. The added SE is a stability
    allowance, with coverage measured empirically under temporal dependence.
    """
    scores = np.abs(errors)
    if split_year is not None:
        # Timing uses the larger of two quantiles. Recompute that maximum
        # on each stratified draw, keeping both periods represented.
        rng = np.random.default_rng(0)
        panels = [mask for mask in (years < split_year, years >= split_year) if mask.any()]
        radius = max(_radius(scores[mask], alpha) for mask in panels)
        draws = [_year_quantiles(scores[mask], years[mask], alpha, rng) for mask in panels]
        return float(radius), float(np.max(draws, axis=0).std(ddof=1))

    blocks = np.unique(years)
    radius = _radius(scores, alpha)
    if len(blocks) < 2:
        return float(radius), 0.0
    deleted = [_radius(scores[years != year], alpha) for year in blocks]
    se = np.sqrt(len(blocks) - 1) * np.std(deleted)
    return float(radius), float(se)


def calibrate(events: pd.DataFrame, hours: pd.DataFrame, alpha: float = ALPHA, *,
              year_blocks: bool = False, timing_history: pd.DataFrame | None = None) -> pd.DataFrame:
    """Range bounds for every output, horizon and season: output, horizon, season, lower,
    upper, n, source. A cell with fewer than MIN_CELL errors borrows its output's errors at
    that horizon (source 'horizon'), then at every horizon (source 'output')."""
    if not 0 < alpha < 1:
        raise ValueError("alpha must be between zero and one")
    diffs = differences(events, hours).dropna(subset=["difference"])
    if timing_history is not None and len(timing_history):
        if timing_history.origin.max() >= events.origin.min():
            raise ValueError("overlapping calibration forecast origins")
        if not year_blocks:
            raise ValueError("timing history requires year-block calibration")
        early = differences(timing_history, pd.DataFrame()).dropna(subset=["difference"])
        diffs = pd.concat([early[early.output.str.endswith("_time")], diffs], ignore_index=True)
    if year_blocks:
        if "origin" not in diffs or diffs["origin"].isna().any():
            raise ValueError("year-block calibration requires forecast origins")
        diffs["year"] = diffs["origin"] + diffs["horizon"] - 1
    rows = []
    for output in OUTPUTS:
        mine = diffs[diffs["output"] == output]
        if mine.empty:
            continue
        for horizon in HORIZONS:
            at_horizon = mine[mine["horizon"] == horizon]
            if year_blocks:
                # The first two target years cannot yet have all three leads.
                # Keep one forecast cohort per year, using the nearest shorter
                # lead only when the requested one was not issued that year.
                available = mine[mine["horizon"] <= horizon]
                nearest = available.groupby("year")["horizon"].transform("max")
                at_horizon = available[available["horizon"] == nearest]
            for season in SEASONS:
                choices = (("cell", at_horizon[at_horizon["season"] == season]),
                           ("horizon", at_horizon), ("output", mine))
                source, cell = next((s, c) for s, c in choices if len(c) >= MIN_CELL or s == "output")
                errors = cell["difference"].to_numpy()
                details = {}
                if year_blocks:
                    split = events.origin.min() if timing_history is not None and output.endswith("_time") else None
                    radius, se = _block_radius(errors, cell["year"].to_numpy(), alpha, split)
                    upper = radius + se
                    lower = -upper
                    details = dict(radius=radius, year_se=se, years=cell["year"].nunique(),
                                   borrowed=int((cell["horizon"] != horizon).sum()))
                else:
                    lower, upper = _conformal(errors, alpha)
                rows.append({"output": output, "horizon": horizon, "season": season, "lower": lower,
                             "upper": upper, "n": len(cell), "source": source, **details})
    table = pd.DataFrame(rows)
    if timing_history is not None and len(timing_history) and not table.empty:
        # Timing errors at different leads often describe the very same tide.
        # Average the three radius estimates within each state and season,
        # rather than treating repeated gauge events as independent samples.
        timing = table.output.str.endswith("_time")
        pooled = table[timing].groupby(["output", "season"]).upper.transform("mean")
        table.loc[timing, "upper"] = pooled
        table.loc[timing, "lower"] = -pooled
    return table

def _conformal(values: np.ndarray, alpha: float) -> tuple[float, float]:
    """Split-conformal bounds holding 1 - alpha of new outcomes (alpha/2 on each side)."""
    n = len(values)
    low = min(max(np.floor((n + 1) * alpha / 2) / n, 0.0), 1.0)
    high = min(np.ceil((n + 1) * (1 - alpha / 2)) / n, 1.0)
    return float(np.quantile(values, low, method="lower")), float(np.quantile(values, high, method="higher"))

def scored(events, hours, table):
    """Associate each outcome with the interval available at forecast time."""
    keys = ["output", "horizon", "season"]
    if "origin" in table:
        keys.append("origin")
    diffs = differences(events, hours).merge(table[[*keys, "lower", "upper"]], on=keys, how="left",
                                             validate="many_to_one")
    if "origin" in table and (not np.isfinite(diffs[["lower", "upper"]]).all().all()
                              or (diffs["lower"] > diffs["upper"]).any()):
        raise ValueError("incomplete or invalid rolling forecast intervals")
    diffs["inside"] = (diffs["difference"] >= diffs["lower"]) & (diffs["difference"] <= diffs["upper"])
    return diffs


def interval_scores(events, hours, table):
    """Mean width and 90% interval score on matched outcomes. Lower scores are better."""
    rows = scored(events, hours, table).dropna(subset=["difference"]).copy()
    rows["width"] = rows.upper - rows.lower
    rows["score"] = rows.width + (2 / ALPHA) * ((rows.lower - rows.difference).clip(lower=0)
                                                  + (rows.difference - rows.upper).clip(lower=0))
    return rows.groupby("output")[["width", "score"]].mean().reset_index()


def coverage(events: pd.DataFrame, hours: pd.DataFrame, table: pd.DataFrame, by: str = "horizon") -> pd.DataFrame:
    """Share (%) of outcomes inside their range: output, <by> ('all', then each horizon or
    season), covered_pct, n. A missed event counts as outside."""
    diffs = scored(events, hours, table)
    pooled = diffs.groupby("output")["inside"].agg(["mean", "size"]).reset_index().assign(**{by: "all"})
    per = diffs.groupby(["output", by])["inside"].agg(["mean", "size"]).reset_index()
    both = pd.concat([pooled, per], ignore_index=True).astype({by: object})
    return pd.DataFrame({"output": both["output"], by: both[by], "covered_pct": 100.0 * both["mean"],
                         "n": both["size"]})

def bounds(table: pd.DataFrame, output: str, horizon, season) -> tuple[np.ndarray, np.ndarray]:
    """Lower and upper bounds for each (horizon, season) pair; horizons are clipped to 1-3."""
    keys = pd.DataFrame({"horizon": np.clip(np.asarray(horizon, dtype=int), 1, 3), "season": np.asarray(season)})
    found = keys.merge(table[table["output"] == output], on=["horizon", "season"], how="left")
    return found["lower"].to_numpy(dtype=float), found["upper"].to_numpy(dtype=float)
