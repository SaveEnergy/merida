from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from merida.config import Settings
from merida.memory import (
    STRATEGY_DESCRIPTION,
    STRATEGY_NAME,
    SpatialMemory,
    TextBaselineMemory,
    compile_spatial_memory,
)
from merida.models import ComparisonSummary, RunReport, VariantResult
from merida.renderers import build_renderer
from merida.world import build_synthetic_world

RESULTS_HEADER = (
    "timestamp\trun_id\tworld_seed\tstrategy\tbaseline_accuracy\tstrategy_accuracy\t"
    "delta_accuracy\tstrategy_wins\tbaseline_wins\tties\tstatus\tqueries\trenderer\t"
    "cache_hits\tcache_misses\treport\tdescription\n"
)


def _json_safe(value: Any) -> Any:
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    if isinstance(value, tuple):
        return [_json_safe(item) for item in value]
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    return value


def _ensure_results_file(results_path: Path) -> None:
    if not results_path.exists():
        results_path.write_text(RESULTS_HEADER)
        return

    lines = results_path.read_text().splitlines()
    if not lines:
        results_path.write_text(RESULTS_HEADER)
        return
    if lines[0] == RESULTS_HEADER.rstrip("\n"):
        return
    if len(lines) == 1:
        results_path.write_text(RESULTS_HEADER)
        return
    raise ValueError(f"Unsupported results.tsv header in {results_path}; migrate it before logging new runs.")


def _comparison_status(delta_accuracy: float) -> str:
    if delta_accuracy > 0:
        return "keep"
    if delta_accuracy < 0:
        return "discard"
    return "review"


def _summarize_comparison(baseline: VariantResult, spatial: VariantResult) -> ComparisonSummary:
    strategy_wins = 0
    baseline_wins = 0
    for baseline_trace, spatial_trace in zip(baseline.traces, spatial.traces):
        if not baseline_trace.correct and spatial_trace.correct:
            strategy_wins += 1
        elif baseline_trace.correct and not spatial_trace.correct:
            baseline_wins += 1
    ties = len(spatial.traces) - strategy_wins - baseline_wins
    delta_accuracy = spatial.accuracy - baseline.accuracy
    return ComparisonSummary(
        strategy_name=STRATEGY_NAME,
        strategy_description=STRATEGY_DESCRIPTION,
        delta_accuracy=delta_accuracy,
        strategy_wins=strategy_wins,
        baseline_wins=baseline_wins,
        ties=ties,
        status=_comparison_status(delta_accuracy),
    )


def run_benchmark(
    settings: Settings,
    renderer_mode: str = "auto",
    world_seed: int = 7,
    fact_count: int = 12,
    queries_per_fact: int = 2,
    log_results: bool = True,
) -> RunReport:
    settings.ensure_directories()
    renderer = build_renderer(settings, renderer_mode)
    world = build_synthetic_world(
        seed=world_seed,
        fact_count=fact_count,
        queries_per_fact=queries_per_fact,
    )

    cards = compile_spatial_memory(world.facts, renderer, seed=world_seed * 1000)
    baseline = TextBaselineMemory(world.facts)
    spatial = SpatialMemory(cards)

    baseline_result = VariantResult(name="baseline")
    spatial_result = VariantResult(name="spatial")

    for query in world.queries:
        baseline_result.traces.append(baseline.answer(query))
        spatial_result.traces.append(spatial.answer(query))

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    report_path = settings.run_dir / f"{run_id}.json"
    report = RunReport(
        run_id=run_id,
        renderer=renderer.kind,
        world_seed=world_seed,
        fact_count=len(world.facts),
        query_count=len(world.queries),
        cache_hits=renderer.stats.cache_hits,
        cache_misses=renderer.stats.cache_misses,
        report_path=report_path,
        baseline=baseline_result,
        spatial=spatial_result,
        comparison=_summarize_comparison(baseline_result, spatial_result),
    )

    payload = {
        "run": _json_safe(asdict(report)),
        "renderer_stats": _json_safe(asdict(renderer.stats)),
        "facts": [_json_safe(asdict(fact)) for fact in world.facts],
        "queries": [_json_safe(asdict(query)) for query in world.queries],
        "memory_cards": [
            {
                "fact_id": card.fact.fact_id,
                "room": card.fact.room,
                "locus": card.fact.locus,
                "anchor": card.fact.anchor,
                "prompt": card.scene.prompt,
                "seed": card.scene.seed,
                "media_path": str(card.rendered_scene.media_path),
                "source": card.rendered_scene.source,
            }
            for card in cards
        ],
    }
    report_path.write_text(json.dumps(payload, indent=2, sort_keys=True))

    if log_results:
        results_path = settings.repo_root / "results.tsv"
        timestamp = datetime.now(timezone.utc).isoformat()
        _ensure_results_file(results_path)
        row = (
            f"{timestamp}\t{run_id}\t{world_seed}\t{report.comparison.strategy_name}\t"
            f"{baseline_result.accuracy:.4f}\t{spatial_result.accuracy:.4f}\t"
            f"{report.comparison.delta_accuracy:.4f}\t{report.comparison.strategy_wins}\t"
            f"{report.comparison.baseline_wins}\t{report.comparison.ties}\t"
            f"{report.comparison.status}\t{spatial_result.total_queries}\t{renderer.kind}\t"
            f"{renderer.stats.cache_hits}\t{renderer.stats.cache_misses}\t{report_path}\t"
            f"{report.comparison.strategy_description}\n"
        )
        with results_path.open("a", encoding="utf-8") as handle:
            handle.write(row)

    return report
