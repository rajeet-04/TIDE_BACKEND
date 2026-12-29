"""Walk-forward training. Each correction target comes from an earlier gauge fit."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Memory
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler

from tide.crossfit import CrossFit, EVENT_PAD
from tide.events import HEIGHT_GATE_M, TIME_GATE_MINUTES, model_events
from tide.features import EVENT_FEATURES, LEVEL_FEATURES, ist_hour_grid
from tide.harmonic import HarmonicConfig, HarmonicModel
from tide.learners import MLP
from tide.ports import ROOT, ist_year_start, ist_years, port
from tide.stack import FittedStack

CACHE = Memory(ROOT / ".cache" / "forward", verbose=0)
WARMUP = 4
# Freeze the recipe before the calibration period. The earliest final forecast
# (2020 at horizon 3) is issued at the beginning of 2018.
SELECT_END = 2013
CORES = (HarmonicConfig(constituents="auto+shallow", side_terms=True, trend=False),
         HarmonicConfig(constituents="auto+shallow", side_terms=True, trend=True))


def fingerprint() -> str:
    digest = hashlib.sha256()
    for module in ("harmonic", "events", "ports", "features", "crossfit"):
        digest.update(Path(__file__).with_name(module + ".py").read_bytes())
    for package in ("numpy", "pandas", "scipy", "utide"):
        digest.update(version(package).encode())
    return digest.hexdigest()


@CACHE.cache
def annual(history, observed, slug, core, year, code):
    """One year of residuals. Only history is passed to the harmonic solver."""
    start, end = ist_year_start(year), ist_year_start(year + 1)
    if history.time_utc.max() >= start or not observed.time_utc.between(start, end, inclusive="left").all():
        raise ValueError(f"overlapping history or invalid targets for {year}")
    model = HarmonicModel(port(slug).lat, core).fit(history.time_utc, history.height_m)
    grid = ist_hour_grid(start, end)
    curve = pd.DataFrame({"year": year, "time_utc": grid, "level_m": model.predict(grid)})
    events = model_events(model.predict, start - EVENT_PAD, end + EVENT_PAD).assign(year=year)
    material = CrossFit(model, observed, curve, events)
    return material.level_table(), material.event_table()


def year_tables(gauge, slug, core):
    years = ist_years(gauge.time_utc)
    code = fingerprint()
    for year in sorted(set(years))[WARMUP:]:
        yield annual(gauge[years < year].reset_index(drop=True), gauge[years == year].reset_index(drop=True),
                     slug, core, int(year), code)


def join_tables(gauge, slug, core):
    blocks = list(year_tables(gauge, slug, core))
    if not blocks:
        raise ValueError("insufficient years for forward correction training")
    return tuple(pd.concat(group, ignore_index=True) for group in zip(*blocks))


TARGETS = ("target", "time_error_minutes", "height_error_m")


class Correction:
    """Small neural and regularized quadratic models of predictable tidal errors."""

    def __init__(self, weight):
        self.weight = weight

    @staticmethod
    def features(frame):
        if "is_high" in frame:
            # Quadratic interpolation of hourly gauge peaks depends on where
            # the peak falls between samples. Encode that repeating phase.
            phase = 24 * np.arctan2(frame["hour_sin"], frame["hour_cos"])
            frame = frame.assign(sample_sin=np.sin(phase), sample_cos=np.cos(phase))
        return frame.to_numpy(dtype=float)

    def fit(self, frame, y):
        x = self.features(frame)
        if self.weight < 1:
            self.linear = make_pipeline(StandardScaler(), PolynomialFeatures(2, include_bias=False),
                                        Ridge(alpha=0.02 * len(x))).fit(x, y)
        if self.weight > 0:
            self.neural = MLP(hidden=32, epochs=24, batch=512 if "is_high" in frame else 2048).fit(x, y)
        return self

    def predict(self, frame):
        x = self.features(frame)
        if self.weight == 0:
            return self.linear.predict(x)
        prediction = self.neural.predict(x)
        if self.weight == 1:
            return prediction
        return self.weight * prediction + (1 - self.weight) * self.linear.predict(x)


def inputs(levels, events):
    for table, columns, target in zip((levels, events, events), (LEVEL_FEATURES, EVENT_FEATURES, EVENT_FEATURES), TARGETS):
        yield table[columns], table[target].to_numpy()


@dataclass(frozen=True)
class Recipe:
    core: HarmonicConfig
    level: float
    time: float
    height: float
    device: str
    implementation: str


@dataclass(frozen=True)
class ForwardCandidate:
    config: Recipe

    @property
    def name(self):
        c = self.config
        return f"forward-{c.core.name}-mlp-level{c.level:g}-time{c.time:g}-height{c.height:g}"

    def fit(self, train, port_slug):
        c = self.config
        model = HarmonicModel(port(port_slug).lat, c.core).fit(train.time_utc, train.height_m)
        data = join_tables(train, port_slug, c.core)
        level, timing, height = (Correction(w).fit(x, y)
                                 for w, (x, y) in zip((c.level, c.time, c.height), inputs(*data)))
        return FittedStack(model, level, (timing, height))


def select(gauge, slug, device):
    """Choose by rolling one-year forecasts, never by the eventual test scores."""
    if ist_years(gauge.time_utc).max() > SELECT_END:
        raise ValueError("selection must exclude calibration and final years")
    rows = []
    for core in CORES:
        tables = join_tables(gauge, slug, core)
        residuals = []
        for year in sorted(set(tables[0].year))[4:]:
            past = [t[t.year < year] for t in tables]
            future = [t[t.year == year] for t in tables]
            errors = []
            for (x, y), (features, actual) in zip(inputs(*past), inputs(*future)):
                ridge = Correction(0).fit(x, y).predict(features)
                mlp = Correction(1).fit(x, y).predict(features)
                errors.append(np.stack([actual - ridge, actual - mlp]))
            residuals.append(errors)
        if not residuals:
            raise ValueError("insufficient forecast origins for selection")
        level, time, height = [np.concatenate(group, axis=1) for group in zip(*residuals)]
        weights = (0., 0.5, 1.)
        def blend(pair, w):
            return (1 - w) * pair[0] + w * pair[1]
        rmse = {w: np.sqrt(np.mean(blend(level, w) ** 2)) for w in weights}
        best = min(weights, key=rmse.get)
        for wt in weights:
            for wh in weights:
                dt, dh = np.abs(blend(time, wt)), np.abs(blend(height, wh))
                hits = (dt <= TIME_GATE_MINUTES) & (dh <= HEIGHT_GATE_M)
                rows.append(dict(core=core.name, level=best, time=wt, height=wh, joint_pct=100 * hits.mean(),
                                 time_mae_min=dt.mean(), height_mae_m=dh.mean(), hourly_rmse_m=rmse[best]))
    ranking = pd.DataFrame(rows).sort_values(["joint_pct", "hourly_rmse_m", "time_mae_min"],
                                             ascending=[False, True, True])
    pick = ranking.iloc[0]
    implementation = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    recipe = Recipe(HarmonicConfig.from_name(pick.core), pick.level, pick.time, pick.height, device, implementation)
    return ForwardCandidate(recipe), ranking
