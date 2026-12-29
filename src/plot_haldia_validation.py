"""Draw the validation graphs in docs/haldia-december-2026/figures/ and print the phase-shift numbers.

Every forecast shown comes from a model that had learned only from earlier years, replayed on archived NOAA GEFS runs.
Usage: uv run python src/plot_haldia_validation.py   (after src/compare_haldia_versions.py and `tide weather-build`)
"""
from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from tide import weather
from tide.ports import IST, OUTPUT_DIR, ROOT, ist_years

FIGURES = ROOT / "docs" / "haldia-december-2026" / "figures"
BLUE, ORANGE, AQUA, INK, MUTED, GRID = "#257de0", "#f47230", "#00b894", "#0b0b0b", "#5c5c5c", "#e7e7e7"
VERSIONS = {"september_pipeline": ("September forecast", AQUA, "s"), "current": ("Current model", ORANGE, "D"),
            "current_weather": ("Current model with weather", BLUE, "o")}
STATES = {"high_height": ("High tide", BLUE, "o"), "low_height": ("Low tide", ORANGE, "D")}


def style(ax) -> None:
    ax.grid(color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color("#bdbdbd")
    ax.tick_params(colors=MUTED, length=0)
    ax.xaxis.label.set_color(MUTED)
    ax.yaxis.label.set_color(MUTED)


def finish(fig, name: str, title: str, note: str, top: float, handles=None, bottom: float = 0.09) -> None:
    height = fig.get_figheight()
    fig.suptitle(title, x=0.03, y=1 - 0.12 / height, ha="left", va="top", fontsize=14, weight="bold", color=INK)
    if handles:
        fig.legend(*handles, loc="upper left", bbox_to_anchor=(0.022, 1 - 0.42 / height), ncol=4, frameon=False, fontsize=10)
    fig.text(0.03, 0.1 / height, note, fontsize=8.5, color=MUTED, ha="left", va="bottom")
    fig.tight_layout(rect=(0.02, bottom, 0.99, top), h_pad=2, w_pad=2.5)
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / name, dpi=120, metadata={"Software": None})
    plt.close(fig)


def levels(table: pd.DataFrame, hours: pd.DataFrame) -> None:
    part = table[(table["output"] == "level") & (table["day"] <= 3)].copy()
    part["observed"] = hours["observed_m"].reindex(pd.DatetimeIndex(part["time"])).to_numpy()
    part["predicted"] = part["observed"] + part["corrected"]
    size = part.groupby("issued")["corrected"].agg(["size", lambda e: e.abs().mean()])
    error = size.iloc[:, 1][size["size"] >= 70]                   # nearly complete gauge records only
    chosen = [(name, error.index[np.argmin(np.abs(error.index - pd.Timestamp(f"2024-{month:02d}-15", tz="UTC")))])
              for name, month in (("Winter", 1), ("Pre-monsoon", 4), ("Monsoon", 7), ("Post-monsoon", 10))]
    chosen += [("Typical forecast", (error - error.median()).abs().idxmin()), ("Worst forecast", error.idxmax())]
    fig, axes = plt.subplots(3, 2, figsize=(12, 10.5), sharey=True)
    for ax, (name, issue) in zip(axes.flat, chosen, strict=True):
        run = part[part["issued"] == issue].sort_values("time")
        when = pd.DatetimeIndex(run["time"]).tz_convert(IST).tz_localize(None)
        line = pd.Series(run["predicted"].to_numpy(), when).asfreq("1h")
        ax.plot(line.index, line, color=BLUE, lw=2, label="Predicted, with weather correction")
        ax.plot(when, run["observed"], "o", ms=4.5, color=INK, mec="white", mew=0.6, label="Observed at the Haldia gauge")
        ax.set_title(f"{name}: {when[0]:%d %b} to {when[-1]:%d %b %Y}", loc="left", fontsize=10.5, color=INK, weight="bold")
        ax.text(1, 1.02, f"average error {100 * error[issue]:.0f} cm", transform=ax.transAxes, ha="right", fontsize=9, color=MUTED)
        ax.xaxis.set_major_locator(mdates.DayLocator())
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
        style(ax)
        print(f"{name}: issued {issue:%Y-%m-%d}, average error {100 * error[issue]:.1f} cm, largest {100 * run['corrected'].abs().max():.0f} cm")
    for ax in axes[:, 0]:
        ax.set_ylabel("Metres above chart datum")
    finish(fig, "levels.png", "Observed and predicted water level, first 3 days of each forecast",
           "Hourly values, IST. Top four: the 2024 forecast issued nearest the 15th of January, April, July and October. Bottom two: the median and largest\n"
           f"average error among {len(error)} forecasts from January 2021 to December 2024. The worst one covers Cyclone Dana.",
           0.94, axes[0, 0].get_legend_handles_labels(), 0.045)


def heights(tides: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12, 6))
    for ax, (output, (name, color, _)) in zip(axes, STATES.items(), strict=True):
        part = tides[(tides["output"] == output) & (tides["day"] <= 3)]
        observed, predicted = part["height"] - part["error"], part["height"] + part["correction"]
        ax.plot(observed, predicted, "o", ms=3, alpha=0.35, color=color, mec="none")
        ends = [min(observed.min(), predicted.min()) - 0.1, max(observed.max(), predicted.max()) + 0.1]
        ax.plot(ends, ends, color=INK, lw=1.2)
        ax.set(xlim=ends, ylim=ends, aspect="equal", xlabel="Observed height (m above chart datum)", ylabel="Predicted height (m)")
        miss = predicted - observed
        ax.set_title(f"{name}, {len(part):,} forecasts", loc="left", fontsize=11, color=INK, weight="bold")
        ax.text(0.03, 0.97, f"correlation {np.corrcoef(observed, predicted)[0, 1]:.3f}\naverage error {100 * miss.abs().mean():.1f} cm\n"
                f"mean difference {100 * miss.mean():+.1f} cm", transform=ax.transAxes, va="top", fontsize=9.5, color=INK)
        style(ax)
    finish(fig, "heights.png", "Predicted against observed tide heights, 1 to 3 days ahead",
           "Current model with weather, January 2021 to December 2024. The black line marks a perfect forecast.", 0.93, bottom=0.07)


def distributions(tides: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.4))
    panels = ((axes[0], 100, ("error", "corrected"), np.arange(-60, 61, 5), 30, "Height error (cm): below 0, predicted too low"),
              (axes[1], 1, ("time_error", "time_corrected"), np.arange(-50, 51, 4), 30, "Time error (minutes): below 0, predicted too early"))
    for ax, scale, columns, bins, gate, label in panels:
        for column, version in zip(columns, ("current", "current_weather"), strict=True):
            name, color, _ = VERSIONS[version]
            values = scale * tides[column]
            share = 100 * np.histogram(values, bins)[0] / len(values)
            ax.stairs(share, bins, color=color, lw=2.2, label=name)
            print(f"{column}: {100 * (values.abs() <= gate).mean():.1f}% within {gate}, mean {values.mean():+.2f}, outside the plot {100 * ((values < bins[0]) | (values > bins[-1])).mean():.2f}%")
        for side in (-gate, gate):
            ax.axvline(side, color=INK, lw=1, ls=(0, (4, 3)))
        ax.set(xlabel=label, ylabel="Share of forecasts (%)", ylim=(0, None))
        style(ax)
    finish(fig, "errors.png", "How large the errors are, 1 to 7 days ahead",
           f"{len(tides):,} forecasts of high and low tides, January 2021 to December 2024. Dashed lines mark the 30 cm and 30 minute limits.",
           0.86, axes[0].get_legend_handles_labels())


def accuracy() -> None:
    scores = pd.read_csv(OUTPUT_DIR / "backtest" / "haldia" / "weather" / "version_comparison.csv", dtype={"value": str})
    slow = pd.DataFrame(json.loads(weather.path("haldia").read_text())["slow"]["scores"])
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.4), sharey=True)
    for offset, (version, (name, color, marker)) in zip((-0.12, 0, 0.12), VERSIONS.items(), strict=True):
        rows = scores[(scores["version"] == version) & (scores["group"] == "year")]
        axes[0].plot(np.arange(len(rows)) + offset, rows["hit_pct"], marker, color=color, ms=9, mec="white", mew=1, label=name)
        if version == "current_weather":
            for x, y in enumerate(rows["hit_pct"]):
                axes[0].annotate(f"{y:.1f}%", (x + offset, y), (0, 8), textcoords="offset points", ha="center", fontsize=9, color=INK)
    years = scores[(scores["version"] == "current") & (scores["group"] == "year")]["value"]
    axes[0].set_xticks(range(len(years)), years)
    axes[0].set(xlim=(-0.5, len(years) - 0.5), ylim=(78, 100), ylabel="Hit rate (%)")
    axes[0].set_title("By year, 1 to 7 days ahead", loc="left", fontsize=11, color=INK, weight="bold")
    for version, column in (("current", "joint_pct"), ("current_weather", "joint_weather_pct")):
        _, color, marker = VERSIONS[version]
        days = scores[(scores["version"] == version) & (scores["group"] == "day")]
        axes[1].plot(days["value"].astype(int), days["hit_pct"], "-" + marker, color=color, lw=2, ms=7, mec="white")
        axes[1].plot(7 * slow["week"] - 3, slow[column], "-" + marker, color=color, lw=2, ms=7, mec="white")
    axes[1].axvline(7.5, color=INK, lw=1, ls=(0, (4, 3)))
    axes[1].text(7.9, 79, "days 8 to 28: one point for each week", fontsize=9, color=MUTED)
    axes[1].set_xticks([1, 3, 5, 7, 11, 18, 25], ["1", "3", "5", "7", "8–14", "15–21", "22–28"])
    axes[1].set_xlabel("Days ahead")
    axes[1].set_title("By days ahead", loc="left", fontsize=11, color=INK, weight="bold")
    for ax in axes:
        style(ax)
    finish(fig, "accuracy.png", "Hit rate by year and by days ahead",
           "A hit is within 30 minutes and 30 cm. The axis starts at 78%, not zero. Days 1 to 7 use 2021–2024; days 8 to 28 use 2020–2024.", 0.86,
           axes[0].get_legend_handles_labels())


def phase(tides: pd.DataFrame, hours: pd.DataFrame) -> None:
    predicted, observed = (hours[c].asfreq("1h") for c in ("predicted_m", "observed_m"))
    slope = (predicted.shift(-1) - predicted.shift(1)) / 2
    miss, year = observed - predicted, np.asarray(ist_years(predicted.index))
    def lag(rows):
        rows = rows & miss.notna().to_numpy() & slope.notna().to_numpy()
        rate = slope[rows] - slope[rows].mean()
        return -60 * float((miss[rows] * rate).sum() / (rate**2).sum())
    span = range(2015, 2025)
    lags = [lag(year == y) for y in span]
    print("minutes the observed curve is later than predicted:", dict(zip(span, np.round(lags, 1))), f"2020-2024 {lag(year >= 2020):.1f}")
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.4))
    axes[0].axhline(0, color=INK, lw=1)
    axes[0].plot(list(span), lags, "-o", color=BLUE, lw=2, ms=8, mec="white")
    axes[0].set(ylim=(-10, 10), ylabel="Observed curve later by (minutes)")
    axes[0].set_title("Shift of the whole curve, without weather", loc="left", fontsize=11, color=INK, weight="bold")
    axes[0].set_xticks(list(span)[1::2])
    axes[1].axhline(0, color=INK, lw=1)
    for output, (name, color, marker) in STATES.items():
        part = tides[tides["output"] == output]
        groups = part.groupby(pd.qcut(part["correction"], 8))
        axes[1].plot(100 * groups["correction"].mean(), -groups["time_error"].mean(), marker, color=color, ms=8, mec="white", label=name)
        line = np.polyfit(100 * part["correction"], -part["time_error"], 1)
        x = 100 * groups["correction"].mean().to_numpy()
        axes[1].plot(x, np.polyval(line, x), color=color, lw=2)
        print(f"{name}: {10 * line[0]:+.1f} minutes for each +10 cm")
    axes[1].set(xlabel="Weather correction to the height (cm)", ylabel="Observed tide later by (minutes)")
    axes[1].set_title("Shift of each tide when weather moves the water", loc="left", fontsize=11, color=INK, weight="bold")
    axes[1].legend(frameon=False, fontsize=10)
    for ax in axes:
        style(ax)
    finish(fig, "phase.png", "Phase shift between observed and predicted tides",
           "Left: one-year-ahead forecasts. Right: replayed forecasts, 2021–2024, before the tide times are corrected. Each point is the mean of one eighth of the forecasts.",
           0.92)


def main() -> None:
    plt.rcParams.update({"font.size": 10, "font.family": "DejaVu Sans", "figure.facecolor": "white"})
    _, hours, tides, era5 = weather.hindcast("haldia")
    table = weather.replay(hours["observed_m"] - hours["predicted_m"], tides, era5, weather.load_archive(), weather.load_equator())
    levels(table, hours)
    heights_at = pd.DataFrame({"time": pd.DatetimeIndex(tides["time_utc"]).floor("1h"), "height": tides["height"],
                               "output": np.where(tides["state"] == "High", "high_height", "low_height")})
    scored = table[table["output"] != "level"].merge(heights_at, on=["time", "output"], validate="many_to_one")
    heights(scored)
    distributions(scored)
    accuracy()
    phase(scored, hours)
    print("saved", ", ".join(sorted(f.name for f in FIGURES.glob("*.png"))))


if __name__ == "__main__":
    main()
