# merida

Goal: improve long-term recall for agents with a spatially structured memory representation that stays inspectable.

## Current Objective

Beat the text-only baseline on the fixed synthetic benchmark.

## Files That Matter

- `merida/memory.py` — the main file to iterate on. Adjust prompt construction, retrieval tokens, weights, and the strategy description here.
- `merida/world.py` — fixed synthetic benchmark generator. Do not change casually.
- `merida/evaluate.py` — fixed comparison and logging harness.

## Guardrails

- Keep the benchmark stable and comparable.
- Preserve deterministic room/locus assignment.
- Treat images as an auxiliary memory index, not sole source of truth.
- Prefer cached renders over duplicate API calls.

## Near-Term Research Loop

1. Change `merida/memory.py`.
2. Run the benchmark.
3. Compare baseline vs strategy accuracy, delta, and wins/losses.
4. Keep only changes that improve recall or make the system simpler and more inspectable.
