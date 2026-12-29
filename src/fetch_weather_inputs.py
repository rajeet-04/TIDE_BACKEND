"""Rebuild data/weather/: ERA5 point weather, archived NOAA GEFS runs and equatorial winds for `tide weather-build`.

ERA5 needs a Copernicus key in ~/.cdsapirc and is requested one site at a time, as the service asks.
The GEFS archive is public but large: about 6 MB per run, 3 GB for the default span.

Usage:
  uv run --extra weather --with cdsapi python src/fetch_weather_inputs.py era5 --end 2024-12-31
  uv run --extra weather python src/fetch_weather_inputs.py gefs --end 2024-12-31
  uv run --extra weather python src/fetch_weather_inputs.py equator --end 2024-12-31
"""
from __future__ import annotations

import argparse
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from tide import weather

VARIABLES = ["10m_u_component_of_wind", "10m_v_component_of_wind", "mean_sea_level_pressure"]


def era5_inputs(raw: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Hourly weather.INPUTS from each site's u10, v10 (m/s) and msl (Pa)."""
    columns = {}
    for site, table in raw.items():
        speed = np.hypot(table["u10"], table["v10"])
        columns |= {f"{site}_tx": speed * table["u10"], f"{site}_ty": speed * table["v10"], f"{site}_p": table["msl"] / 100}
    return pd.DataFrame(columns)[weather.INPUTS].round(3).rename_axis("time_utc")


def fetch_era5(start: str, end: str) -> pd.DataFrame:
    import cdsapi

    client, raw = cdsapi.Client(), {}
    for site, (lat, lon) in weather.SITES.items():
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "era5.zip"
            client.retrieve("reanalysis-era5-single-levels-timeseries",
                            {"variable": VARIABLES, "date": [f"{start}/{end}"], "data_format": "csv",
                             "area": [lat + 0.05, lon - 0.05, lat - 0.05, lon + 0.05]}, str(target))
            with zipfile.ZipFile(target) as archive, archive.open(archive.namelist()[0]) as file:
                table = pd.read_csv(file, index_col=0, parse_dates=True)
        raw[site] = table[~table.index.duplicated()]
    return era5_inputs(raw)


def fetch_gefs(start: str, end: str, every: int = 3, workers: int = 6) -> dict[pd.Timestamp, np.ndarray]:
    """Every third daily run; runs that are missing or incomplete are left out."""
    data, point = weather.open_gefs()
    issued = pd.DatetimeIndex(data["init_time"].values).tz_localize("UTC")
    wanted = issued[::every]
    wanted = wanted[(wanted >= pd.Timestamp(start, tz="UTC")) & (wanted <= pd.Timestamp(end, tz="UTC"))]

    def one(issue):
        try:
            return weather.read_run(data, point, issue)
        except LookupError as error:
            print(f"skipped: {error}")

    with ThreadPoolExecutor(workers) as pool:
        return {t: v for t, v in zip(wanted, pool.map(one, wanted)) if v is not None}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", choices=["era5", "gefs", "equator"])
    parser.add_argument("--start", help="default 2007-12-01 for era5, 2020-10-01 for gefs, 2007-01-01 for equator")
    parser.add_argument("--end", required=True)
    parser.add_argument("--out", type=Path, default=weather.DATA)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.source == "era5":
        table = fetch_era5(args.start or "2007-12-01", args.end)
        table.to_csv(args.out / "era5_inputs.csv.gz", compression={"method": "gzip", "mtime": 0})
        print(f"{len(table)} hours")
    elif args.source == "equator":
        table = weather.equator_daily(args.start or "2007-01-01", args.end).round(3)
        table.index = table.index.tz_localize(None)
        table.to_csv(args.out / "equator_daily.csv")
        print(f"{len(table)} days")
    else:
        runs = fetch_gefs(args.start or "2020-10-01", args.end)
        np.savez_compressed(args.out / "gefs_inputs.npz", issued=np.array([f"{t:%Y-%m-%d}" for t in runs]),
                            inputs=np.round(np.array(list(runs.values()), dtype=np.float32), 3))
        print(f"{len(runs)} runs")


if __name__ == "__main__":
    main()
