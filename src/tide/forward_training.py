"""Chronological training, uncertainty calibration and evaluation for tide forecasts."""
from __future__ import annotations

import os
import sys
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd

from tide import audit, backtest, forward, learners, ports, qc, ranges, registry, report, store, training
from tide.candidates import CurrentPipeline, HarmonicCandidate, UTideOnly


def progress(message):
    print(message, file=sys.stderr, flush=True)


def timing_history(gauge, slug, device, folds):
    """Re-select inside each early origin so no timing error is in-sample."""
    years = ports.ist_years(gauge.time_utc)
    first = sorted(set(years))[forward.WARMUP + 4]
    history = []
    for origin in sorted({f.origin for f in folds if first < f.origin <= forward.SELECT_END}):
        candidate, _ = forward.select(gauge[years < origin], slug, device)
        fs = [f for f in folds if f.origin == origin]
        events, _ = backtest.run(slug, candidate, fs, n_jobs=1)
        history.append(events.assign(candidate=candidate.name))
    return pd.concat(history, ignore_index=True) if history else None


def rolling_ranges(events, hours, timing_history=None, *, year_blocks=True):
    """At each forecast date use only errors whose observation years have finished."""
    tables = []
    for origin in sorted(events.loc[events["final"], "origin"].unique()):
        earlier = [data[data.test_year < origin] for data in (events, hours)]
        if any(data.empty for data in earlier):
            raise ValueError(f"no calibration history before {origin}")
        prior = timing_history[timing_history.test_year < origin] if timing_history is not None else None
        table = ranges.calibrate(*earlier, year_blocks=year_blocks, timing_history=prior)
        tables.append(table.assign(origin=origin, calibration_through=int(max(t.test_year.max() for t in earlier))))
    return pd.concat(tables, ignore_index=True)


def interval_audit(events, hours, intervals, out):
    """Compare width and miss penalties on identical rows and expose variation across years."""
    original = rolling_ranges(events, hours, year_blocks=False)
    final = (events[events.final], hours[hours.final])
    frames = []
    for method, table in (("original", original), ("recalibrated", intervals)):
        coverage = ranges.coverage(*final, table)
        pooled = coverage[coverage.horizon == "all"].drop(columns="horizon")
        frames.append(pooled.merge(ranges.interval_scores(*final, table), on="output").assign(method=method))
    pd.concat(frames, ignore_index=True).to_csv(out / "interval_scores.csv", index=False)
    scored = ranges.scored(*final, intervals)
    scored["target_year"] = scored.origin + scored.horizon - 1
    annual = scored.groupby(["target_year", "output"]).inside.agg(inside="sum", outcomes="size")
    annual["coverage_pct"] = annual.inside * 100 / annual.outcomes
    annual.to_csv(out / "coverage_by_year.csv")


def train_forward(slug: str, n_jobs: int = 2, recalibrate: str | None = None) -> dict:
    os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    import torch

    if n_jobs < 1:
        raise ValueError("use a positive number of workers")
    device = learners._device(torch)
    hardware = torch.cuda.get_device_name(0) if device == "cuda" else "CPU"
    progress(f"1/6  Checking gauge history for {slug}. Training device {hardware}")
    path = ports.DATA_DIR / f"{slug}.csv"
    if recalibrate:
        _, fitted, original, _ = registry.load_version(slug, recalibrate)
        if (original.get("gauge_csv_sha256") != registry.file_sha256(path)
                or original.get("qc_flags_sha256") != registry.file_sha256(store.flags_path(slug))
                or original.get("recipe", {}).get("implementation") != registry.file_sha256(Path(forward.__file__))):
            raise ValueError("recalibration requires unchanged forward model code, gauges and QC flags")
    else:
        checked = qc.forward_qc(store.read_gauge_csv(path), slug, forward.WARMUP)
        qc.write_qc(slug, checked)
        audit.write_audit(slug, audit.audit(audit.year_constants(checked, slug)))
    gauge = store.load_gauge(slug, passed_only=True)
    years = ports.ist_years(gauge.time_utc)
    end = forward.SELECT_END
    progress(f"2/6  {len(gauge)} accepted readings. Model selection cutoff {end}")
    out = ports.OUTPUT_DIR / "backtest" / slug / "forward"
    if recalibrate:
        out = out / "recalibration"
        recipe = original["recipe"]
        if device != recipe["device"]:
            raise ValueError(f"rerun with TIDE_DEVICE={recipe['device']} to reproduce the point forecasts")
        weights = [np.float64(recipe[k]) for k in ("level", "time", "height")]
        chosen = forward.ForwardCandidate(forward.Recipe(fitted.model.config, *weights, device, recipe["implementation"]))
    else:
        chosen, ranking = forward.select(gauge[years <= end], slug, device)
    out.mkdir(parents=True, exist_ok=True)
    if not recalibrate:
        ranking.to_csv(out / "selection.csv", index=False)
    every = backtest.folds(slug, set(years))
    folds = [f for f in every if f.origin > end]
    final = [f for f in folds if f.final]
    if not final:
        raise ValueError("no final folds available")
    progress(f"3/6  Checking {chosen.name} on {len(folds)} rolling forecasts")
    events, hours = backtest.run(slug, chosen, folds, n_jobs=n_jobs)
    calibration = tuple(t[~t.final] for t in (events, hours))
    results = {chosen.name: tuple(t[t.final] for t in (events, hours))}
    progress("     Replaying early forecast origins for timing calibration")
    prior = timing_history(gauge, slug, device, every)
    if prior is not None:
        prior.groupby(["origin", "test_year", "candidate"]).size().rename("rows").to_csv(out / "timing_history.csv")
    intervals = rolling_ranges(events, hours, prior)
    interval_audit(events, hours, intervals, out)
    backtest.summary(events, hours, by=("final", "origin", "test_year", "horizon")).to_csv(
        out / "folds.csv", index=False)
    progress(f"4/6  Comparing identical gauge years across {len(final)} final forecasts")
    for rival in (CurrentPipeline(), UTideOnly(), HarmonicCandidate(chosen.config.core)):
        progress(f"     {rival.name}")
        results[rival.name] = backtest.run(slug, rival, final, n_jobs=n_jobs)

    progress("5/6  Checking forecast errors, uncertainty coverage and promotion criteria")
    protocol = (
        f"Settings were selected using one-year forecasts through {end}. Selection scores use matched "
        "harmonic events. Final scoring includes missed and extra events. Each annual forecast uses "
        "only earlier gauge years, including for QC of the training record and calibration of error ranges. "
        f"Level and height calibration uses forecasts issued from {end + 1}. For timing, earlier model "
        "choices were replayed using only the observations available at each origin. The timing radius "
        f"is the larger absolute-error quantile for target years through {end} and later years. "
        "All intervals use a 90% absolute-error rank plus one standard error. Heights and levels "
        "use a year-block jackknife. Timing uses a stratified bootstrap of complete target years "
        f"with {ranges.BOOTSTRAP_DRAWS} draws. Within each season and tide state the three timing "
        "radii including their allowances are averaged. Each horizon is scored separately. "
        "If an early year lacks a full lead, the closest shorter lead is used. "
        "Coverage is empirical. Interval methods were revised after reviewing historical coverage. "
        "Final target years span "
        f"{min(f.test_year for f in final)}–{max(f.test_year for f in final)}. Later fits can use earlier "
        "completed years. The same tide may be forecast at multiple horizons. These years have been "
        "evaluated in earlier experiments. A fresh prospective check requires new gauge measurements."
    )
    production = ranges.calibrate(events, hours, year_blocks=True, timing_history=prior)
    result = report.write_report(slug, chosen, results, calibration, intervals, out, protocol,
                                 production=production)
    passed = result["promotion"]["passed"] is True
    progress(f"6/6  Saving model. Promotion checks passed = {passed}")
    if recalibrate:
        if result["pooled"][0] != original["pooled"]:
            raise ValueError("point forecast results changed during recalibration")
    else:
        fitted = chosen.fit(gauge, slug)
    promote = passed and not recalibrate
    version = training.save_fit(slug, chosen.name, gauge, fitted, result, promote,
                                recalibrated_from=recalibrate,
                                protocol=protocol, recipe=asdict(chosen.config), hardware=hardware,
                                qc_warmup_years=forward.WARMUP, gauge_only=True,
                                selection_through=end, pooled=result["pooled"][0])
    return {"port": slug, "candidate": chosen.name, "passed": passed, "version": version,
            "promoted": promote, "checks": result["promotion"]["checks"], "report": str(out / "report.md")}
