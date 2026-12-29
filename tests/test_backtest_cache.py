import pandas as pd

from tide import backtest


def test_cpu_and_cuda_results_are_cached_apart(monkeypatch):
    gauge = pd.DataFrame({"time_utc": pd.date_range("2020-01-01", periods=3, freq="1h", tz="UTC"), "height_m": [1.0, 2.0, 3.0]})
    keys = {}
    for device in ("cpu", "cuda"):
        monkeypatch.setattr(backtest, "_device", lambda torch=None, device=device: device)
        keys[device] = backtest._cache_key(gauge)
    assert keys["cpu"] != keys["cuda"]
