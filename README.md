# merida

`merida` is a research scaffold for testing whether a spatially structured memory representation can improve long-term recall for agents.

The current version is intentionally small:
- deterministic synthetic world generator
- text-only baseline
- spatial memory compiler with room, locus, and render prompt
- single experiment file for strategy changes
- renderer abstraction with `mock` and `bfl`
- local cache for rendered scenes
- fixed benchmark + `results.tsv`

## Why this shape

The image model is not the memory. The memory remains a canonical symbolic record. The spatial layer adds:
- stable room/locus structure
- a visual prompt and seed
- a rendered artifact cached on disk
- extra retrieval features for later multimodal work

That keeps the system inspectable and makes it possible to compare against a plain text baseline.

## How It Works

The loop is deliberately narrow:
- `merida/memory.py` is the main experiment surface. Change prompt construction, retrieval tokens, scoring weights, and strategy description there.
- `merida/world.py`, `merida/evaluate.py`, and the renderer/cache code stay fixed so runs remain comparable.
- every run compares the current strategy against the fixed text baseline
- `results.tsv` logs a single keep/discard style row for the strategy run

## Quick Start

1. Install `uv` if needed:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

2. Install the pinned Python line and sync the environment:

```bash
uv python install 3.10
uv sync
```

3. Run the scaffold without spending credits:

```bash
uv run merida --renderer mock
```

4. If you have a BFL key, export it and run:

```bash
export BFL_API_KEY="..."
uv run merida --renderer bfl
```

`auto` mode will use BFL when `BFL_API_KEY` is set and otherwise fall back to `mock`.
The repo pins Python `3.10` via `.python-version` and `pyproject.toml`.

## What gets written

Generated artifacts stay under `.merida/`:
- `.merida/renders/`: cached mock or downloaded BFL assets
- `.merida/runs/`: JSON reports for each benchmark run

Comparable run summaries append to `results.tsv`.
Each row includes baseline accuracy, strategy accuracy, delta, per-query wins/losses, and a suggested status.

## Environment

Supported environment variables:
- `BFL_API_KEY`
- `MERIDA_RENDERER`
- `MERIDA_BFL_MODEL`
- `MERIDA_IMAGE_WIDTH`
- `MERIDA_IMAGE_HEIGHT`
- `MERIDA_BFL_POLL_TIMEOUT_SEC`
- `MERIDA_BFL_POLL_INTERVAL_SEC`
- `MERIDA_DATA_DIR`

## BFL Notes

- BFL image generation is asynchronous: submit, poll `polling_url`, then download the signed delivery URL immediately.
- The scaffold caches assets by prompt, seed, model, and dimensions to avoid duplicate spend.
- The Playground is useful for prompt exploration, but API and Playground are priced on the same credit model for hosted Klein usage.

## Current Layout

```text
merida/
  config.py
  models.py
  world.py
  cache.py
  renderers.py
  memory.py
  evaluate.py
  cli.py
program.md
results.tsv
```

## Environment Policy

This repo follows a minimal fixed-harness style on purpose:
- `uv` manages the virtualenv
- Python is pinned to the `3.10` line
- the repo should be run through `uv run ...`, not the system interpreter

## Current Gaps

This is only the first scaffold. It does not yet include:
- autonomous mutation loop
- image embeddings
- graph memory consolidation
- real delayed-time evaluation from agent traces

Those are the next layers once the benchmark loop is stable.

