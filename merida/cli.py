from __future__ import annotations

import argparse

from merida.config import Settings
from merida.evaluate import run_benchmark


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the Merida spatial-memory benchmark scaffold.")
    parser.add_argument("--renderer", choices=["auto", "mock", "bfl"], default="auto")
    parser.add_argument("--world-seed", type=int, default=7)
    parser.add_argument("--fact-count", type=int, default=12)
    parser.add_argument("--queries-per-fact", type=int, choices=[1, 2, 3], default=2)
    parser.add_argument("--skip-log", action="store_true", help="Do not append rows to results.tsv")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    settings = Settings.from_env()
    report = run_benchmark(
        settings=settings,
        renderer_mode=args.renderer,
        world_seed=args.world_seed,
        fact_count=args.fact_count,
        queries_per_fact=args.queries_per_fact,
        log_results=not args.skip_log,
    )

    print(f"Run: {report.run_id}")
    print(f"Renderer: {report.renderer}")
    print(f"Facts: {report.fact_count}")
    print(f"Queries: {report.query_count}")
    print(f"Strategy: {report.comparison.strategy_name}")
    print(f"Description: {report.comparison.strategy_description}")
    print(f"Cache hits: {report.cache_hits}")
    print(f"Cache misses: {report.cache_misses}")
    print(f"Baseline accuracy: {report.baseline.accuracy:.3f}")
    print(f"Spatial accuracy:  {report.spatial.accuracy:.3f}")
    print(f"Delta accuracy:    {report.comparison.delta_accuracy:+.3f}")
    print(
        f"Outcome:           {report.comparison.status} "
        f"(wins={report.comparison.strategy_wins}, "
        f"losses={report.comparison.baseline_wins}, ties={report.comparison.ties})"
    )
    print(f"Report: {report.report_path}")

    misses = [trace for trace in report.spatial.traces if not trace.correct][:5]
    if misses:
        print("\nSpatial misses:")
        for trace in misses:
            print(
                f"- {trace.query_id}: expected={trace.expected_answer} "
                f"predicted={trace.predicted_answer} retrieved={trace.retrieved_fact_ids}"
            )


if __name__ == "__main__":
    main()
